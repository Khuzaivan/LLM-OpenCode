import os
import json
from pypdf import PdfReader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer
import mysql.connector

# ==========================================
# 1. LOAD MODEL EMBEDDING LOKAL (HUGGING FACE)
# ==========================================
print("Loading model embedding lokal (paraphrase-multilingual-MiniLM-L12-v2)...")
model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')

# ==========================================
# 2. KONFIGURASI DATABASE MARIADB / MYSQL
# ==========================================
db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': '',  # Sesuaikan dengan password MariaDB/XAMPP Anda jika ada
    'database': 'mcp_demo_db',
    'port': 3306
}

def get_embedding(text):
    """Mengubah teks menjadi vector embedding berbasis model lokal."""
    text = text.replace("\n", " ")
    embedding = model.encode(text)
    return embedding.tolist()

def extract_text_from_pdf(pdf_path):
    """Mengekstrak teks dari setiap halaman PDF."""
    reader = PdfReader(pdf_path)
    full_text = ""
    for page_num, page in enumerate(reader.pages):
        text = page.extract_text()
        if text:
            full_text += f"\n--- Page {page_num + 1} ---\n" + text
    return full_text

# ==========================================
# 3. FUNGSI PEMROSESAN FILE PDF
# ==========================================
def process_pdf_to_mariadb(pdf_path, topic="General"):
    doc_name = os.path.basename(pdf_path)
    if not os.path.exists(pdf_path):
        print(f"\n[SKIP] File PDF '{pdf_path}' tidak ditemukan di folder!")
        return

    print(f"\n==========================================")
    print(f"Mengurai PDF: {doc_name} (Topik: {topic})...")
    
    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor()
    
    try:
        raw_text = extract_text_from_pdf(pdf_path)
        if not raw_text.strip():
            print(f"[WARN] File PDF '{doc_name}' tidak memiliki teks terbaca (kosong/gambar).")
            return

        text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
        chunks = text_splitter.split_text(raw_text)
        print(f"Total chunk: {len(chunks)}")
        
        doc_query = """
            INSERT INTO documents (document_name, topic, chunk_index, chunk_content, embedding)
            VALUES (%s, %s, %s, %s, %s)
        """
        
        for idx, chunk in enumerate(chunks):
            vector_data = get_embedding(chunk)
            vector_json = json.dumps(vector_data)
            cursor.execute(doc_query, (doc_name, topic, idx, chunk, vector_json))
            
        log_query = """
            INSERT INTO knowledge_logs (document_name, status, total_chunks)
            VALUES (%s, %s, %s)
        """
        cursor.execute(log_query, (doc_name, 'SUCCESS', len(chunks)))
        
        conn.commit()
        print(f"[SUKSES] Dokumen PDF '{doc_name}' berhasil diproses ({len(chunks)} chunks).")

    except Exception as e:
        conn.rollback()
        err_msg = str(e)
        print(f"[ERROR] Gagal memproses PDF '{doc_name}': {err_msg}")
        
        log_error_query = """
            INSERT INTO knowledge_logs (document_name, status, total_chunks, error_message)
            VALUES (%s, %s, %s, %s)
        """
        cursor.execute(log_error_query, (doc_name, 'FAILED', 0, err_msg))
        conn.commit()
        
    finally:
        cursor.close()
        conn.close()

# ==========================================
# 4. FUNGSI PEMROSESAN FILE JSON TAKSONOMI & KODE TEH
# ==========================================
def process_json_taxonomy(json_path, topic="Tea Tasting Wheel Taxonomy"):
    doc_name = os.path.basename(json_path)
    if not os.path.exists(json_path):
        print(f"\n[SKIP] File JSON '{json_path}' tidak ditemukan di folder!")
        return

    print(f"\n==========================================")
    print(f"Mengurai JSON Taksonomi: {doc_name} (Topik: {topic})...")
    
    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor()
    
    try:
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            
        chunks = []
        
        # A. Ringkasan Kategori
        for cat in data.get("categories", []):
            content = (
                f"Kategori Aroma: {cat['label']} ({cat['label_id']}). "
                f"Deskripsi: {cat['description']}. Sensor terkait: {', '.join(cat['typical_sensors'])}."
            )
            chunks.append(content)
            
        # B. Detail Descriptors / Aroma
        for desc in data.get("descriptors", []):
            sensors = ", ".join(desc.get("sensors", []))
            vocals = ", ".join(desc.get("vocals", []))
            content = (
                f"Aroma Descriptor: {desc['label']}. Kategori: {desc['category']}, Subkategori: {desc['subcategory']}. "
                f"Deteksi Sensor E-Nose: {sensors}. Senyawa Kimia VOCs: {vocals}."
            )
            chunks.append(content)

        # C. Detail Pemetaan Sampel/Kode Teh
        for sample in data.get("tea_samples", []):
            code = sample["sample_code"]
            name = sample["tea_name"]
            ttype = sample["tea_type"]
            origin = sample["origin"]
            
            p_profile = sample["aroma_profile"]
            s_profile = sample.get("secondary_aroma_profile", {})
            
            content = (
                f"Sampel Teh Kode {code}: Nama '{name}', Jenis '{ttype}', Asal '{origin}'. "
                f"Profil Aroma Utama dari Tea Aroma Wheel: Kategori {p_profile['primary_category']} "
                f"(Subkategori: {p_profile['subcategory']}) dengan deskriptor [{', '.join(p_profile['descriptors'])}]. "
                f"Catatan: {p_profile['notes']}."
            )
            if s_profile:
                content += (
                    f" Profil Sekunder: Kategori {s_profile['primary_category']} "
                    f"dengan deskriptor [{', '.join(s_profile['descriptors'])}]. Catatan: {s_profile['notes']}."
                )
            chunks.append(content)
            
        print(f"Total chunk taksonomi & sampel yang dihasilkan: {len(chunks)}")
        
        doc_query = """
            INSERT INTO documents (document_name, topic, chunk_index, chunk_content, embedding)
            VALUES (%s, %s, %s, %s, %s)
        """
        
        for idx, chunk in enumerate(chunks):
            vector_data = get_embedding(chunk)
            vector_json = json.dumps(vector_data)
            cursor.execute(doc_query, (doc_name, topic, idx, chunk, vector_json))
            
        log_query = """
            INSERT INTO knowledge_logs (document_name, status, total_chunks)
            VALUES (%s, %s, %s)
        """
        cursor.execute(log_query, (doc_name, 'SUCCESS', len(chunks)))
        
        conn.commit()
        print(f"[SUKSES] JSON '{doc_name}' berhasil diproses ({len(chunks)} chunks).")

    except Exception as e:
        conn.rollback()
        err_msg = str(e)
        print(f"[ERROR] Gagal memproses JSON '{doc_name}': {err_msg}")
        
        log_error_query = """
            INSERT INTO knowledge_logs (document_name, status, total_chunks, error_message)
            VALUES (%s, %s, %s, %s)
        """
        cursor.execute(log_error_query, (doc_name, 'FAILED', 0, err_msg))
        conn.commit()
        
    finally:
        cursor.close()
        conn.close()

# ==========================================
# 5. EKSEKUSI UTAMA
# ==========================================
if __name__ == "__main__":
    # 1. Daftar seluruh file PDF beserta topik masing-masing
    pdf_list = [
        {"file": "dataset_enose_3.pdf", "topic": "Klasifikasi Aroma E-Nose"},
        {"file": "dataset_enose_gambung2.pdf", "topic": "Identification of Gambung Green Tea"},
        {"file": "dataset_gambung.pdf", "topic": "E-Nose Green Tea Aroma"}
    ]
    
    # Memproses semua file PDF
    for item in pdf_list:
        process_pdf_to_mariadb(item["file"], topic=item["topic"])

    # 2. Memproses file JSON Taksonomi & Kode Teh
    json_path = os.path.join("services", "tnose-xai", "wheel_taxonomy.json")
    process_json_taxonomy(json_path, topic="Tea Tasting Wheel Taxonomy")

    print("\n==========================================")
    print("PROSES SELESAI! Seluruh knowledge base PDF & JSON telah berhasil disimpan ke mcp_demo_db.")