"""Audit mapping identitas teh vs kategori untuk rencana model aroma spesifik.
Read-only: tidak mengubah dataset maupun model.
"""
from pathlib import Path
import sys
import pandas as pd

DEFAULT_FILE = Path('services/tnose-xai/data/Dataset e-nose 10 gas sensors (1).xlsx')
SENSORS = ['MQ6','MQ4','TGS2620','MQ5','MQ2','TGS2602','MQ7','MQ3','MQ135','MQ138']


def load_sheet(path, name):
    required = {'Kode Teh', 'Kategori'}
    # Beberapa sheet punya judul kolom di baris 1 (training/testing),
    # sedangkan Main memakai baris 2 karena ada baris dekorasi 'Sensor'.
    df = None
    for header_row in range(5):
        candidate = pd.read_excel(path, sheet_name=name, header=header_row)
        candidate.columns = [str(c).strip() for c in candidate.columns]
        if required.issubset(candidate.columns):
            df = candidate
            print(f'[INFO] Sheet {name}: header ditemukan pada baris Excel {header_row + 1}')
            break
    if df is None:
        raise ValueError(f'Sheet {name}: kolom Kode Teh/Kategori tidak ditemukan dalam 5 baris pertama')
    df = df.dropna(subset=['Kode Teh','Kategori']).copy()
    df['kode_norm'] = df['Kode Teh'].astype(str).str.strip().str.upper().str.replace(r'\s+', ' ', regex=True)
    df['kategori_norm'] = df['Kategori'].astype(str).str.strip().str.upper()
    return df


def show_mapping(df, name):
    print(f'\n=== {name.upper()}: {len(df)} baris, {df.kode_norm.nunique()} kode teh ===')
    mapping = (df.groupby('kode_norm').agg(
        sampel=('kategori_norm', 'size'),
        jumlah_kategori=('kategori_norm', 'nunique'),
        kategori=('kategori_norm', lambda v: ', '.join(sorted(set(v))))
    ).sort_index())
    print(mapping.to_string())
    ambiguous = mapping[mapping['jumlah_kategori'] > 1]
    print(f'Kode teh dengan >1 kategori: {len(ambiguous)}')
    if 'Class' in df:
        print('\nKategori vs Class (mutu):')
        print(pd.crosstab(df['kategori_norm'], df['Class'].astype(str).str.strip()).to_string())
    if 'Score' in df:
        print('\nScore per kategori:')
        print(df.groupby('kategori_norm')['Score'].agg(['count','min','max']).to_string())
    return mapping


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_FILE
    if not path.exists():
        sys.exit(f'FILE TIDAK DITEMUKAN: {path.resolve()}')
    main_df = load_sheet(path, 'Main')
    train_df = load_sheet(path, 'training')
    test_df = load_sheet(path, 'testing')
    show_mapping(main_df, 'Main')
    train_codes = set(train_df['kode_norm'])
    test_codes = set(test_df['kode_norm'])
    overlap = sorted(train_codes & test_codes)
    print('\n=== PEMISAHAN TRAIN / TEST BERDASARKAN KODE TEH ===')
    print('Kode unik train:', len(train_codes))
    print('Kode unik test :', len(test_codes))
    print('Kode ada di KEDUANYA:', len(overlap), overlap)
    if overlap:
        print('PERHATIAN: kode produk sama muncul di train/test; cek risiko kebocoran sampel.')
    else:
        print('Bagus: tidak ada kode produk yang tumpang tindih pada dua sheet.')
    print('\n=== KESIMPULAN ===')
    print('Kategori A/C/D/E/F dan Class/Score BUKAN ground truth Jasmine/Grassy/Floral.')
    print('Untuk model aroma spesifik, perlu label aroma yang ditautkan ke Kode Teh atau batch sampel.')
    print('Langkah berikutnya: periksa apakah ada data panelis/GC-MS yang mempunyai ID sampel cocok.')


if __name__ == '__main__':
    main()
