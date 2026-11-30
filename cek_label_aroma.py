"""Audit label target untuk prediksi aroma spesifik teh.
Tidak melatih model atau mengubah dataset.
Run: python cek_label_aroma.py "Dataset e-nose 10 gas sensors (1).xlsx"
"""
import sys
from pathlib import Path
import pandas as pd

path = Path(sys.argv[1] if len(sys.argv) > 1 else 'Dataset e-nose 10 gas sensors (1).xlsx')
if not path.is_file():
    raise SystemExit(f'File tidak ditemukan: {path.resolve()}')

sheets = pd.read_excel(path, sheet_name=None, header=None)
terms = ('aroma', 'floral', 'fruity', 'grassy', 'jasmine', 'linalool', 'citrus', 'sensori', 'deskriptor', 'descriptor', 'kategori', 'class', 'kode teh')
for sheet_name, raw in sheets.items():
    print(f'\n=== SHEET: {sheet_name} | {len(raw)} baris ===')
    header_idx = None
    for i in range(min(8, len(raw))):
        row = [str(v).strip().lower() for v in raw.iloc[i] if pd.notna(v)]
        if 'kategori' in row and any(x in row for x in ('mq6', 'mq4', 'mq2')):
            header_idx = i
            break
    if header_idx is None:
        print('Tidak menemukan tabel sensor dengan kolom Kategori pada 8 baris pertama.')
        continue
    df = pd.read_excel(path, sheet_name=sheet_name, header=header_idx)
    print('Kolom:', ', '.join(map(str, df.columns)))
    print('Jumlah sampel:', len(df))
    if 'Kategori' in df.columns:
        print('Distribusi Kategori:', df['Kategori'].value_counts(dropna=False).to_dict())
    for col in df.columns:
        if any(t in str(col).lower() for t in terms) and str(col).lower() != 'kategori':
            print(f'  {col}: {df[col].nunique(dropna=True)} nilai unik')
            print('    Contoh:', df[col].dropna().astype(str).unique()[:12].tolist())
    desc_cols = [c for c in df.columns if any(t in str(c).lower() for t in ('aroma', 'sensori', 'deskriptor', 'descriptor', 'floral', 'fruity', 'grassy'))]
    if not desc_cols:
        print('  BELUM ADA kolom ground truth aroma/deskriptor yang jelas.')
print('\nCATATAN: Nama produk/teh dan kategori mutu tidak otomatis sama dengan label aroma spesifik.')
