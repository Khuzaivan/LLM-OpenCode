"""Analisis XAI tingkat sampel, konsisten dengan notebook Colab.

Sumber awal: sheet 'Main' pada dataset Excel, 60 pembacaan per kode teh.
Ini adalah dataset evaluasi berlabel, bukan layanan inferensi sampel baru.
"""
from pathlib import Path
import numpy as np
import pandas as pd

from xai_service import XAIService

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / 'data' / 'Dataset e-nose 10 gas sensors (1).xlsx'


class SampleService:
    def __init__(self, xai: XAIService):
        self.xai = xai
        if not DATA_PATH.is_file():
            raise FileNotFoundError(f'Dataset tidak ditemukan: {DATA_PATH}')

        # Persis seperti notebook terbaru: Main header=1, bukan sheet training.
        df = pd.read_excel(DATA_PATH, sheet_name='Main', header=1)
        df.columns = df.columns.astype(str).str.strip()
        needed = ['Kode Teh', 'Kategori', *xai.feature_names]
        missing = [c for c in needed if c not in df.columns]
        if missing:
            raise ValueError(f'Kolom dataset tidak ditemukan: {missing}')

        df['Kode Teh'] = df['Kode Teh'].astype('string').str.strip().str.upper()
        df['Kategori'] = df['Kategori'].astype('string').str.strip().str.upper()
        for sensor in xai.feature_names:
            df[sensor] = pd.to_numeric(df[sensor], errors='coerce')
        df = df.dropna(subset=needed).copy()
        if df.empty:
            raise ValueError('Tidak ada pembacaan valid dalam sheet Main.')
        if not np.isfinite(df[xai.feature_names].to_numpy(dtype=float)).all():
            raise ValueError('Nilai sensor memuat inf/-inf.')
        if (df.groupby('Kode Teh')['Kategori'].nunique() > 1).any():
            raise ValueError('Satu kode teh memiliki beberapa kategori aktual.')
        self.df = df

    def list_samples(self):
        return [
            {'sample_id': str(code), 'number_of_readings': int(len(group)),
             'actual_category': str(group['Kategori'].iloc[0])}
            for code, group in sorted(self.df.groupby('Kode Teh'), key=lambda pair: pair[0])
        ]

    def explain_sample(self, sample_id: str, top: int = 10):
        code = str(sample_id).strip().upper()
        sample = self.df[self.df['Kode Teh'] == code]
        if sample.empty:
            raise KeyError(f'Kode sampel {code} tidak ditemukan di sheet Main.')

        X = sample[self.xai.feature_names].copy()
        probabilities = self.xai.model.predict_proba(X)
        mean_probabilities = probabilities.mean(axis=0)
        prediction_idx = int(np.argmax(mean_probabilities))
        prediction = self.xai.classes[prediction_idx]
        probability = float(mean_probabilities[prediction_idx])

        explanation = self.xai.explainer(X)
        vals = np.asarray(explanation.values)[:, :, prediction_idx]
        bases = np.asarray(explanation.base_values)[:, prediction_idx]
        mean_shap = vals.mean(axis=0)
        base = float(bases.mean())
        reconstructed = float(base + mean_shap.sum())
        error = abs(reconstructed - probability)
        if error > 1e-4:
            raise RuntimeError(f'Validasi SHAP gagal: selisih {error}')

        sensor_data = []
        for i, sensor in enumerate(self.xai.feature_names):
            val = float(mean_shap[i])
            sensor_data.append({
                'sensor': sensor,
                'mean_sensor_value': float(X[sensor].mean()),
                'shap_value': val,
                'direction': 'mendukung' if val > 0 else ('mengurangi' if val < 0 else 'netral'),
            })
        sensor_data.sort(key=lambda s: abs(s['shap_value']), reverse=True)
        actual = str(sample['Kategori'].iloc[0])
        return {
            'sample_id': code,
            'prediction_scope': 'sample',
            'data_source': 'Excel / sheet Main (data testing berlabel)',
            'number_of_readings': len(X),
            'prediction': {
                'actual_category': actual,
                'predicted_category': prediction,
                'aggregated_probability': probability,
                'class_probabilities': {
                    cls: float(mean_probabilities[i]) for i, cls in enumerate(self.xai.classes)
                },
                'is_correct': actual == prediction,
            },
            'explainability': {
                'method': 'SHAP',
                'explained_class': prediction,
                'aggregation': 'mean_shap_across_readings',
                'base_value': base,
                'reconstructed_probability': reconstructed,
                'additivity_error': error,
                'additivity_valid': True,
                'sensors': sensor_data[:top],
            },
            'aroma_verification': {'status': 'not_verified'},
            'warning': 'Penjelasan ini adalah klasifikasi kategori, bukan identifikasi senyawa atau jenis aroma.',
        }
