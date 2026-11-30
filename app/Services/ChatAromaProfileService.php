<?php

namespace App\Services;

use Illuminate\Support\Facades\Http;
use Throwable;

class ChatAromaProfileService
{
    /**
     * Ambil profil hanya jika prompt meminta analisis sampel GM tertentu.
     * Hasilnya adalah hipotesis aroma berbasis aturan, bukan identifikasi kimia.
     */
    public function contextFor(string $prompt, int $perCode = 60): array
    {
        $empty = [
            'status' => 'not_requested',
            'code' => null,
            'profile' => null,
            'context' => '',
            'warning' => null,
        ];

        $requestsAnalysis = preg_match(
            '/\b(prediksi|prediksikan|analisis|analisa|profil|deteksi|identifikasi|sensor|shap|aroma|bau|wangi)\b/iu',
            $prompt
        );
        $hasCode = preg_match('/\bGM\s*[- ]?\s*(\d{3})\b/iu', $prompt, $match);

        if (!$requestsAnalysis || !$hasCode) {
            return $empty;
        }

        $code = 'GM ' . $match[1];
        $perCode = max(1, min(60, $perCode));
        $url = rtrim((string) config('services.tnose_xai.url', 'http://127.0.0.1:5007'), '/');

        try {
            $response = Http::connectTimeout(5)
                ->timeout(110)
                ->acceptJson()
                ->get($url . '/api/aroma/profile/' . rawurlencode($code), [
                    'per_code' => $perCode,
                ]);

            if (!$response->successful() || !is_array($response->json())) {
                throw new \RuntimeException('FastAPI mengembalikan HTTP ' . $response->status());
            }

            $profile = $response->json();
            if (strtoupper(trim((string) ($profile['kode_teh'] ?? ''))) !== strtoupper($code)) {
                throw new \RuntimeException('Kode teh dalam respons FastAPI tidak cocok.');
            }

            $allowed = [
                'kode_teh', 'jumlah_pembacaan', 'berhasil', 'gagal',
                'prediksi_rf_counts', 'kategori_utama_agregat',
                'frekuensi_top1', 'proporsi_kemunculan_top1',
                'distribusi_kandidat', 'deskriptor_utama_sekategori',
                'sensor_sering_dominan', 'aroma_verified', 'peringatan',
            ];
            $filtered = array_intersect_key($profile, array_flip($allowed));
            $json = json_encode($filtered, JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);

            return [
                'status' => 'ok',
                'code' => $code,
                'profile' => $filtered,
                'context' => "DATA HASIL ANALISIS SENSOR DARI FASTAPI (BUKAN REFERENSI RAG):\n"
                    . $json . "\n\nATURAN INTERPRETASI DATA SENSOR:\n"
                    . "- Gunakan HANYA angka dan label di atas untuk menjelaskan hasil sampel.\n"
                    . "- Frekuensi kandidat bukan probabilitas aroma atau akurasi prediksi.\n"
                    . "- SHAP menjelaskan prediksi kelas Random Forest A-F, bukan identifikasi VOC/aroma.\n"
                    . "- Kandidat deskriptor berasal dari aturan taxonomy eksploratif, belum tervalidasi.\n"
                    . "- Referensi RAG hanya untuk klaim umum; jangan menganggapnya bukti aroma sampel.\n",
                'warning' => null,
            ];
        } catch (Throwable $e) {
            \Log::warning('[T-Nose Chat Aroma] Profil tidak tersedia', [
                'code' => $code,
                'error' => $e->getMessage(),
            ]);
            return [
                'status' => 'unavailable',
                'code' => $code,
                'profile' => null,
                'context' => "DATA SENSOR SAMPEL {$code} TIDAK BERHASIL DIAMBIL DARI FASTAPI. "
                    . "Jangan mengarang angka RF, SHAP, kategori aroma, atau deskriptor. "
                    . "Jelaskan bahwa analisis otomatis sedang tidak tersedia.\n",
                'warning' => 'Hasil profil aroma tidak tersedia dari FastAPI.',
            ];
        }
    }
}
