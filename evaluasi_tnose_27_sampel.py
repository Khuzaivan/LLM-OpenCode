"""Evaluasi semua kode teh dari sheet Main: RF dan kestabilan kandidat aroma.

Jalankan dari root Project LLM menggunakan venv backend T-Nose.
Memanggil POST /explain dan infer_aroma dari kode proyek yang sudah ada.
Tidak melatih model, mengubah database, maupun memvalidasi aroma secara kimia.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from uji_konsistensi_aroma import read_data, predict  # noqa: E402


def rank_counts(counts: Counter) -> list[tuple[str, int]]:
    return sorted(counts.items(), key=lambda x: (-x[1], str(x[0])))


def winner(counts: Counter):
    ordered = rank_counts(counts)
    if not ordered:
        return None, 0, [], 'tidak_ada_hasil'
    n = ordered[0][1]
    tied = [key for key, amount in ordered if amount == n]
    return (tied[0] if len(tied) == 1 else None), n, tied, ('tunggal' if len(tied) == 1 else 'seri')


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    with path.open('w', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description='Evaluasi seluruh kode teh pada sheet Main')
    parser.add_argument('--excel', default=str(ROOT / 'services/tnose-xai/data/Dataset e-nose 10 gas sensors (1).xlsx'))
    parser.add_argument('--endpoint', default='http://127.0.0.1:5007/explain')
    parser.add_argument('--per-code', type=int, default=60, help='Maksimum pembacaan per kode; default 60')
    parser.add_argument('--timeout', type=int, default=120)
    parser.add_argument('--output-dir', default='hasil_evaluasi_tnose')
    parser.add_argument('--codes', nargs='+', help='Opsional: contoh --codes "GM 646" "GM 659"')
    args = parser.parse_args()
    if args.per_code < 1 or args.timeout < 1:
        parser.error('--per-code dan --timeout harus > 0')

    df = read_data(Path(args.excel))
    codes = sorted(df['kode_norm'].unique().tolist())
    if args.codes:
        requested = {x.strip().upper() for x in args.codes}
        missing = sorted(requested - set(codes))
        if missing:
            parser.error('Kode tidak ditemukan pada sheet Main: ' + ', '.join(missing))
        codes = [code for code in codes if code in requested]

    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    detail_path = out / 'detail_per_pembacaan.csv'
    summary_path = out / 'ringkasan_versi_csv.csv'
    json_path = out / 'ringkasan_versi_json.json'
    detail_fields = ['kode_teh', 'row_main_zero_based', 'label_kategori', 'prediksi_rf',
                     'rf_sesuai_label', 'kategori_kandidat_top1', 'deskriptor_sekategori_top1',
                     'skor_dukungan_heuristik', 'sensor_top3_shap_positif', 'error']
    summary_fields = ['kode_teh', 'jumlah_di_dataset', 'dicoba', 'berhasil', 'gagal',
                      'label_kategori_dataset', 'prediksi_rf_terbanyak', 'status_seri_rf',
                      'distribusi_rf', 'rf_sesuai_label', 'rf_dievaluasi', 'rasio_rf_sesuai_label',
                      'kategori_kandidat_tersering', 'status_seri_aroma', 'kategori_terikat_seri',
                      'frekuensi_kandidat_teratas', 'proporsi_kemunculan_kandidat',
                      'distribusi_kandidat', 'deskriptor_tersering_sekategori',
                      'frekuensi_deskriptor', 'sensor_sering_top3', 'aroma_verified']

    # File detail di-flush per baris sehingga progres tetap tersimpan jika proses dihentikan.
    summaries = []
    with detail_path.open('w', newline='', encoding='utf-8-sig') as handle:
        writer = csv.DictWriter(handle, fieldnames=detail_fields)
        writer.writeheader()
        for code_idx, code in enumerate(codes, 1):
            subset = df[df['kode_norm'] == code]
            # Tanpa sampling acak: untuk dataset 60 baris/kode, evaluasi seluruh 60.
            subset = subset.iloc[:args.per_code]
            rf_counts, aroma_counts, descriptor_counts, sensor_counts = (Counter() for _ in range(4))
            label_counts = Counter(str(x).strip() for x in subset['Kategori'])
            correct = evaluated = success = errors = 0
            for i, (_, item) in enumerate(subset.iterrows(), 1):
                label = str(item['Kategori']).strip()
                record = dict(kode_teh=code, row_main_zero_based=int(item.name),
                              label_kategori=label, prediksi_rf='', rf_sesuai_label='',
                              kategori_kandidat_top1='', deskriptor_sekategori_top1='',
                              skor_dukungan_heuristik='', sensor_top3_shap_positif='', error='')
                try:
                    xai, aroma = predict(item, args.endpoint, args.timeout)
                    rf = str(xai.get('predicted_category', '')).strip()
                    if not rf:
                        raise ValueError('FastAPI tidak mengembalikan predicted_category')
                    rf_counts[rf] += 1
                    record['prediksi_rf'] = rf
                    # Kategori hanya dievaluasi jika label dataset berupa huruf A-F.
                    if label.upper() in 'ABCDEF' and len(label) == 1:
                        evaluated += 1
                        match = rf.upper() == label.upper()
                        correct += int(match)
                        record['rf_sesuai_label'] = int(match)

                    categories = aroma.get('candidate_categories') or []
                    if not categories:
                        raise ValueError('Tidak ada kandidat kategori aroma pada output infer_aroma')
                    top_cat = str(categories[0].get('category', '')).strip()
                    if not top_cat:
                        raise ValueError('Nama kategori aroma kosong')
                    top_id = categories[0].get('id')
                    descriptors = aroma.get('primary_category_descriptors') or []
                    if not descriptors:
                        descriptors = [d for d in aroma.get('candidate_descriptors_not_identified', [])
                                       if d.get('category_id') == top_id]
                    descriptor = str(descriptors[0].get('descriptor', '')).strip() if descriptors else ''
                    sensors = [str(s.get('sensor')) for s in (aroma.get('dominant_sensors') or [])[:3]
                               if s.get('sensor')]
                    aroma_counts[top_cat] += 1
                    if descriptor:
                        descriptor_counts[(top_cat, descriptor)] += 1
                    sensor_counts.update(sensors)
                    record.update(kategori_kandidat_top1=top_cat,
                                  deskriptor_sekategori_top1=descriptor,
                                  skor_dukungan_heuristik=categories[0].get('heuristic_support', ''),
                                  sensor_top3_shap_positif='; '.join(sensors))
                    success += 1
                except Exception as exc:
                    errors += 1
                    record['error'] = f'{type(exc).__name__}: {exc}'[:500]
                    print(f'  [ERROR] {code} {i}/{len(subset)}: {record["error"]}', flush=True)
                writer.writerow(record)
                handle.flush()
                if i % 10 == 0 or i == len(subset):
                    print(f'[{code_idx}/{len(codes)}] {code}: {i}/{len(subset)} selesai; '
                          f'berhasil={success}, gagal={errors}', flush=True)

            rf_name, _, _, rf_tie = winner(rf_counts)
            aroma_name, aroma_n, aroma_tied, aroma_tie = winner(aroma_counts)
            # Jika seri: tidak ada kandidat pemenang tunggal; deskriptor tidak dipaksakan.
            chosen_cat = aroma_name
            descriptors_for_cat = Counter({name: n for (cat, name), n in descriptor_counts.items()
                                           if cat == chosen_cat})
            desc_name, desc_n, desc_tied, desc_tie = winner(descriptors_for_cat)
            row = {
                'kode_teh': code,
                'jumlah_di_dataset': len(df[df['kode_norm'] == code]),
                'dicoba': len(subset), 'berhasil': success, 'gagal': errors,
                'label_kategori_dataset': json.dumps(dict(rank_counts(label_counts)), ensure_ascii=False),
                'prediksi_rf_terbanyak': rf_name or ('SERI' if rf_counts else ''),
                'status_seri_rf': rf_tie,
                'distribusi_rf': json.dumps(dict(rank_counts(rf_counts)), ensure_ascii=False),
                'rf_sesuai_label': correct if evaluated else '',
                'rf_dievaluasi': evaluated,
                'rasio_rf_sesuai_label': round(correct / evaluated, 4) if evaluated else '',
                'kategori_kandidat_tersering': aroma_name or ('SERI' if aroma_counts else ''),
                'status_seri_aroma': aroma_tie,
                'kategori_terikat_seri': '; '.join(aroma_tied) if aroma_tie == 'seri' else '',
                'frekuensi_kandidat_teratas': aroma_n,
                'proporsi_kemunculan_kandidat': round(aroma_n / success, 4) if success else '',
                'distribusi_kandidat': json.dumps(dict(rank_counts(aroma_counts)), ensure_ascii=False),
                'deskriptor_tersering_sekategori': desc_name or ('SERI' if desc_tie == 'seri' else ''),
                'frekuensi_deskriptor': desc_n,
                'sensor_sering_top3': json.dumps(dict(rank_counts(sensor_counts)[:5]), ensure_ascii=False),
                'aroma_verified': False,
            }
            summaries.append(row)
            # Tulis ringkasan bertahap agar hasil tidak hilang bila evaluasi panjang dihentikan.
            write_csv(summary_path, summaries, summary_fields)
            json_path.write_text(json.dumps({
                'created_at_utc': datetime.now(timezone.utc).isoformat(),
                'method': 'RF via FastAPI /explain + SHAP-taxonomy heuristic eksploratif',
                'per_code_requested': args.per_code, 'codes_processed': len(summaries),
                'codes_total': len(codes), 'aroma_verified': False,
                'notes': [
                    'Frekuensi kandidat adalah voting aturan, bukan akurasi atau probabilitas aroma.',
                    'SHAP adalah atribusi prediksi kelas RF, bukan bukti aroma atau VOC.',
                    'Kecocokan RF dengan Kategori dataset bukan evaluasi aroma; bukan estimasi generalisasi bila data merupakan data training.',
                    'Status seri berarti tidak ada pemenang kategori tunggal.',
                    'Baris gagal tidak dihitung sebagai kemunculan kandidat aroma.',
                ],
                'summary': summaries,
            }, ensure_ascii=False, indent=2), encoding='utf-8')
            print(f'  => RF: {rf_name or rf_tie}; Aroma: {aroma_name or aroma_tie} '
                  f'({aroma_n}/{success} pembacaan valid)\n', flush=True)

    print(f'\nSELESAI. {len(summaries)} kode dievaluasi.')
    print(f'Detail: {detail_path}\nRingkasan: {summary_path}\nJSON: {json_path}')
    if len(summaries) != 27:
        print(f'CATATAN: Dataset yang terbaca memiliki {len(codes)} kode, bukan 27. '
              'Periksa dataset/--codes bila berbeda dari yang diharapkan.')


if __name__ == '__main__':
    main()
