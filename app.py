r"""Indexing referensi T-Nose ke MySQL (pengembangan dari app.py lama).

Default = PREVIEW / READ-ONLY. INSERT hanya jika menggunakan --apply.
Tidak menghapus, menimpa, atau menghitung ulang dokumen yang sudah diindeks.

Contoh (PowerShell, dari root Project LLM):
  .\services\tnose-xai\.venv\Scripts\python.exe app.py
  .\services\tnose-xai\.venv\Scripts\python.exe app.py --apply

Dependensi: pypdf, langchain-text-splitters, sentence-transformers,
mysql-connector-python (dan dependensinya).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
from typing import Any

import mysql.connector
from pypdf import PdfReader

EMBEDDING_MODEL = "paraphrase-multilingual-MiniLM-L12-v2"
DEFAULT_KNOWLEDGE_DIR = Path(r"D:\Telyu\Magang\Knowledge\RAG")
DEFAULT_TAXONOMY = Path("services") / "tnose-xai" / "wheel_taxonomy.json"
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200


def db_settings() -> dict[str, Any]:
    """Sama dengan DB lama, tetapi bisa dioverride lewat environment."""
    return {
        "host": os.environ.get("RAG_DB_HOST", "localhost"),
        "user": os.environ.get("RAG_DB_USER", "root"),
        "password": os.environ.get("RAG_DB_PASSWORD", ""),
        "database": os.environ.get("RAG_DB_NAME", "mcp_demo_db"),
        "port": int(os.environ.get("RAG_DB_PORT", "3306")),
        "connection_timeout": 10,
    }


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def topic_for_pdf(filename: str) -> str:
    name = filename.casefold()
    overrides = {
        "dataset_enose_3.pdf": "Klasifikasi Aroma E-Nose",
        "dataset_enose_gambung2.pdf": "Identification of Gambung Green Tea",
        "dataset_gambung.pdf": "E-Nose Green Tea Aroma",
    }
    if name in overrides:
        return overrides[name]
    if "cross sensitivity" in name or "cross-sensitivity" in name:
        return "Cross-Sensitivity Sensor MOS"
    if "gc-ms" in name or "volatile" in name:
        return "Senyawa Volatil Teh dan GC-MS"
    if "tea-tasting-wheel" in name or "tasting wheel" in name:
        return "Tea Tasting Wheel"
    if name.startswith("mq") or "mq_" in name:
        return "Referensi Sensor MQ"
    return "Referensi E-Nose dan Teh"


def extract_text_from_pdf(path: Path) -> tuple[str, int, int]:
    """Mempertahankan format penanda halaman dari app.py lama."""
    reader = PdfReader(str(path))
    sections: list[str] = []
    readable_pages = 0
    for i, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception as exc:
            print(f"    [WARN] Halaman {i} gagal dibaca: {exc}")
            continue
        if text.strip():
            sections.append(f"--- Page {i} ---\n{text}")
            readable_pages += 1
    return "\n\n".join(sections), len(reader.pages), readable_pages


def split_text(text: str) -> list[str]:
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
    )
    return [chunk for chunk in splitter.split_text(text) if chunk.strip()]



def taxonomy_chunks(path: Path) -> list[str]:
    """
    Membuat chunk RAG dari Tea Aroma Wheel versi bersih.

    Hanya memproses:
    - Kategori aroma
    - Subkategori aroma
    - Deskriptor aroma

    Tidak membuat hubungan sensor, VOC,
    atau profil aroma sampel.
    """

    data = json.loads(path.read_text(encoding="utf-8"))

    chunks = []

    categories = {
        item["id"]: item["label"]
        for item in data.get("categories", [])
    }

    subcategories = {
        item["id"]: item
        for item in data.get("subcategories", [])
    }

    # Kategori utama
    for category in data.get("categories", []):
        chunks.append(
            f"Tea Aroma Wheel | Kategori aroma: "
            f"{category['label']}."
        )

    # Subkategori
    for subcategory in data.get("subcategories", []):
        category_name = categories.get(
            subcategory.get("category"),
            "Tidak diketahui"
        )

        chunks.append(
            f"Tea Aroma Wheel | "
            f"Subkategori: {subcategory['label']}. "
            f"Kategori utama: {category_name}."
        )

    # Deskriptor
    for descriptor in data.get("descriptors", []):
        category_name = categories.get(
            descriptor.get("category"),
            "Tidak diketahui"
        )

        subcategory = subcategories.get(
            descriptor.get("subcategory"),
            {}
        )

        subcategory_name = subcategory.get(
            "label",
            "Tidak diketahui"
        )

        chunks.append(
            f"Tea Aroma Wheel | "
            f"Deskriptor aroma: {descriptor['label']}. "
            f"Subkategori: {subcategory_name}. "
            f"Kategori utama: {category_name}. "
            f"Informasi ini hanya taksonomi aroma, "
            f"bukan hasil deteksi sensor atau "
            f"identifikasi senyawa kimia."
        )

    return [chunk for chunk in chunks if chunk.strip()]



def indexed_names(conn: Any) -> set[str]:
    cur = conn.cursor()
    try:
        cur.execute("SELECT DISTINCT document_name FROM documents")
        return {str(name).casefold() for (name,) in cur.fetchall()}
    finally:
        cur.close()


def table_exists(conn: Any, name: str) -> bool:
    cur = conn.cursor()
    try:
        cur.execute("SHOW TABLES LIKE %s", (name,))
        return cur.fetchone() is not None
    finally:
        cur.close()


def write_document(
    conn: Any, name: str, topic: str, chunks: list[str], model: Any,
    write_log: bool,
) -> None:
    """Satu dokumen = satu transaksi. Jika gagal, chunk dokumen dibatalkan."""
    cur = conn.cursor()
    try:
        # Periksa lagi, agar file yang sama tidak langsung dimasukkan ulang.
        cur.execute("SELECT COUNT(*) FROM documents WHERE document_name = %s", (name,))
        if cur.fetchone()[0]:
            print(f"  [SKIP] '{name}' sudah ada di MySQL.")
            return
        sql = (
            "INSERT INTO documents "
            "(document_name, topic, chunk_index, chunk_content, embedding) "
            "VALUES (%s, %s, %s, %s, %s)"
        )
        for idx, chunk in enumerate(chunks):
            vector = model.encode(chunk.replace("\n", " ")).tolist()
            cur.execute(sql, (name, topic, idx, chunk, json.dumps(vector)))
        if write_log:
            cur.execute(
                "INSERT INTO knowledge_logs (document_name, status, total_chunks) "
                "VALUES (%s, %s, %s)",
                (name, "SUCCESS", len(chunks)),
            )
        conn.commit()
        print(f"  [SUKSES] {name}: {len(chunks)} chunk masuk MySQL.")
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Indexer RAG PDF/JSON T-Nose")
    parser.add_argument("--apply", action="store_true", help="Benar-benar INSERT ke MySQL")
    parser.add_argument(
        "--knowledge-dir", type=Path, default=DEFAULT_KNOWLEDGE_DIR,
        help="Folder PDF referensi",
    )
    parser.add_argument(
        "--taxonomy", type=Path, default=DEFAULT_TAXONOMY,
        help="Path JSON taksonomi; akan dilewati jika tidak ada",
    )
    args = parser.parse_args()

    mode = "APPLY (INSERT)" if args.apply else "PREVIEW (READ-ONLY)"
    print(f"\n=== RAG Knowledge Indexer | {mode} ===")
    print(f"Folder Knowledge: {args.knowledge_dir}")
    if not args.knowledge_dir.is_dir():
        raise SystemExit(f"[ERROR] Folder tidak ditemukan: {args.knowledge_dir}")

    conn = mysql.connector.connect(**db_settings())
    try:
        existing = indexed_names(conn)
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM documents")
        count_before = cur.fetchone()[0]
        cur.close()
        print(f"MySQL: {len(existing)} nama dokumen, {count_before} chunk existing.")
        write_log = table_exists(conn, "knowledge_logs")
        if not write_log:
            print("[WARN] knowledge_logs tidak ada: indexing tetap berjalan tanpa log.")

        pdf_files = sorted(args.knowledge_dir.glob("*.pdf"), key=lambda x: x.name.casefold())
        # Prioritaskan file yang sudah tersimpan untuk menentukan hash yang perlu dilewati.
        pdf_files.sort(key=lambda x: (x.name.casefold() not in existing, x.name.casefold()))
        if not pdf_files:
            print("[WARN] Tidak ada PDF di folder Knowledge.")

        seen_hash: dict[str, str] = {}
        candidates: list[tuple[str, str, list[str]]] = []
        pending_names: set[str] = set()
        total_chunks = 0
        skips = 0
        for path in pdf_files:
            try:
                digest = sha256_file(path)
                if digest in seen_hash:
                    print(f"[SKIP DUPLIKAT SHA256] {path.name} == {seen_hash[digest]}")
                    skips += 1
                    continue
                seen_hash[digest] = path.name
                if path.name.casefold() in existing:
                    print(f"[SKIP SUDAH DI MYSQL] {path.name}")
                    skips += 1
                    continue
                if path.name.casefold() in pending_names:
                    print(f"[SKIP NAMA GANDA] {path.name}")
                    skips += 1
                    continue
                text, page_count, readable = extract_text_from_pdf(path)
                if not text.strip():
                    print(f"[SKIP TANPA TEKS] {path.name} ({page_count} halaman)")
                    skips += 1
                    continue
                chunks = split_text(text)
                if not chunks:
                    print(f"[SKIP TANPA CHUNK] {path.name}")
                    skips += 1
                    continue
                topic = topic_for_pdf(path.name)
                candidates.append((path.name, topic, chunks))
                pending_names.add(path.name.casefold())
                total_chunks += len(chunks)
                print(f"[BARU] {path.name} | {readable}/{page_count} halaman terbaca | {len(chunks)} chunk | {topic}")
            except Exception as exc:
                print(f"[ERROR FILE] {path.name}: {exc}")

        taxonomy = args.taxonomy
        if taxonomy.is_file():
            if taxonomy.name.casefold() in existing or taxonomy.name.casefold() in pending_names:
                print(f"[SKIP JSON SUDAH DI MYSQL] {taxonomy.name}")
            else:
                try:
                    chunks = taxonomy_chunks(taxonomy)
                    if chunks:
                        candidates.append((taxonomy.name, "Tea Tasting Wheel Taxonomy", chunks))
                        total_chunks += len(chunks)
                        print(f"[BARU JSON] {taxonomy.name} | {len(chunks)} chunk")
                except Exception as exc:
                    print(f"[ERROR JSON] {taxonomy.name}: {exc}")
        else:
            print(f"[INFO] JSON taksonomi tidak ditemukan, dilewati: {taxonomy}")

        print(f"\nRINGKASAN: {len(candidates)} dokumen baru, {total_chunks} chunk baru, "
              f"{skips} PDF dilewati.")
        print("CATATAN: SHA256 mendeteksi PDF identik secara byte. Versi PDF berbeda "
              "dengan isi serupa masih mungkin terindeks dua kali.")
        if not args.apply:
            print("[PREVIEW SELESAI] Database BELUM berubah. Jalankan --apply hanya setelah hasil dicek.")
            return

        if not candidates:
            print("[SELESAI] Tidak ada dokumen baru untuk dimasukkan.")
            return
        print(f"\nMemuat embedding model: {EMBEDDING_MODEL}")
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer(EMBEDDING_MODEL)
        for name, topic, chunks in candidates:
            try:
                write_document(conn, name, topic, chunks, model, write_log)
            except Exception as exc:
                print(f"  [GAGAL] {name}: {exc} (transaksi dokumen dibatalkan)")
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM documents")
        count_after = cur.fetchone()[0]
        cur.close()
        print(f"\nTOTAL CHUNK: sebelum={count_before}, sesudah={count_after}, bertambah={count_after-count_before}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
