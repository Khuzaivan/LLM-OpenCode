<?php

namespace App\Services;

use Illuminate\Support\Facades\Http;
use Illuminate\Support\Facades\Log;

/**
 * Mengubah keluaran XAI menjadi deskripsi aroma bahasa Indonesia via Gemini.
 *
 * Prinsip anti-hallucination yang ditegakkan di sini:
 *
 * 1. LLM hanya boleh menyebut aroma yang punya dukungan sensor di leksikon.
 * 2. Prompt memaksa LLM menyertakan "sensor pendukung" per aroma.
 * 3. Setelah jawaban kembali, output divalidasi: aroma yang tidak punya
 *    sensor pendukung akan ditandai, bukan dibiarkan lolos diam-diam.
 * 4. Deskripsi aroma bersifat hipotesis, bukan penentuan panelis.
 */
class AromaNarrativeService
{
    private const ENDPOINT = 'https://generativelanguage.googleapis.com/v1beta/models';

    /**
     * @var array<string, string> mapping aroma -> sensor pendukung yang sah
     * (FALLBACK: digunakan jika GEMINI_API_KEY belum diisi atau wheel_lexicon kosong).
     */
    private const AROMA_SENSOR_MAP_FALLBACK = [
        'melati'          => ['MQ138', 'MQ135', 'TGS2602'],
        'saroteng'        => ['MQ4', 'TGS2620', 'MQ3'],
        'mawar'           => ['MQ138', 'MQ135', 'MQ6'],
        'apel'            => ['MQ6', 'MQ3', 'TGS2602'],
        'lumut'           => ['MQ4', 'MQ135', 'TGS2620'],
        'karamel'         => ['MQ2', 'MQ7', 'MQ5'],
        'asap'            => ['MQ2', 'MQ7', 'MQ5'],
        'rumput'          => ['MQ4', 'TGS2620'],
        'melon'           => ['MQ6', 'MQ3'],
        'vanila'          => ['MQ135', 'TGS2602', 'MQ6'],
    ];

    /**
     * @var array{term: string, sensors: array{string}}[] daftar term aroma yang
     * boleh muncul dalam output Gemini, dipopulasi dari endpoint /wheel.
     */
    private array $wheel_lexicon = [];

    private array $aroma_terms = [];

    private string $apiKey;

    private string $model;

    private int $timeout;

    public function __construct()
    {
        $this->apiKey  = (string) config('services.gemini.key', '');
        $this->model   = (string) config('services.gemini.model', 'gemini-2.0-flash');
        $this->timeout = (int) config('services.gemini.timeout', 90);
        $this->fetchWheelLexicon();
    }

    private function fetchWheelLexicon(): void
    {
        try {
            $resp = app(TnoseClient::class)->wheel();
            if (isset($resp['lexicon']) && is_array($resp['lexicon'])) {
                $this->wheel_lexicon = array_values($resp['lexicon']);
                $this->aroma_terms = array_map(function ($item) {
                    $term = (string) ($item['label'] ?? $item['term'] ?? '');
                    $category = (string) ($item['category'] ?? $item['category_label'] ?? '');

                    return [
                        'term' => $term,
                        'category' => $category,
                    ];
                }, $this->wheel_lexicon);
            }
        } catch (\Throwable) {
            // Biarkan kosong, fallback ke konstan di buildPrompt.
        }
    }

    public function isConfigured(): bool
    {
        return $this->apiKey !== '';
    }

    public function aromaTerms(): array
    {
        return $this->aroma_terms;
    }

    public function model(): string
    {
        return $this->model;
    }

    /**
     * Susun prompt yang menyertakan hasil XAI sebagai bukti wajib.
     */
    public function buildPrompt(array $explanation): string
    {
        $prediction = $explanation['prediction']['prediction'] ?? [];
        $cluster    = $explanation['prediction']['cluster'] ?? null;
        $methods    = $explanation['methods'] ?? [];

        $lime     = $this->featureLines($methods['lime']['features'] ?? [], 'rule', 'weight');
        $shap     = $this->featureLines($methods['shap']['features'] ?? [], null, 'contribution');
        $global   = $this->featureLines($methods['global_importance']['features'] ?? [], null, 'importance');
        $bands    = $this->bandLines($explanation['prediction']['sensor_description'] ?? []);

        $prob   = $prediction['value'] ?? null;
        $scale  = $prediction['scale'] ?? '';

        $lexiconLines = [];
        if ($this->wheel_lexicon !== []) {
            foreach ($this->wheel_lexicon as $item) {
                $term = trim((string) ($item['label'] ?? $item['term'] ?? ''));
                if ($term === '') {
                    continue;
                }

                $sensors = array_map('strval', (array) ($item['sensors'] ?? []));
                $lexiconLines[] = '- ' . $term . ' (sensors: ' . implode(', ', $sensors) . ')';
            }
        }

        if ($lexiconLines === []) {
            $lexiconLines = [
                '- melati (sensors: MQ138, MQ135, TGS2602)',
                '- saroteng (sensors: MQ4, TGS2620, MQ3)',
                '- mawar (sensors: MQ138, MQ135, MQ6)',
                '- apel (sensors: MQ6, MQ3, TGS2602)',
                '- lumut (sensors: MQ4, MQ135, TGS2620)',
                '- karamel (sensors: MQ2, MQ7, MQ5)',
                '- asap (sensors: MQ2, MQ7, MQ5)',
                '- rumput (sensors: MQ4, TGS2620)',
                '- melon (sensors: MQ6, MQ3)',
                '- vanila (sensors: MQ135, TGS2602, MQ6)',
            ];
        }

        $lexiconText = implode("\n", $lexiconLines);

        return <<<PROMPT
Kamu adalah ahli evaluasi aroma teh hijau yang bekerja dengan data sensor gas T-Nose.

DATA XAI (wajib dipakai sebagai dasar jawaban):
- Kode sampel        : {$explanation['prediction']['sample_id']}
- Kelompok aroma    : klaster {$cluster} (prediksi probabilitas {$prob}, {$scale})
- Zona sensor        : {$bands}
- LIME (lokal)       : {$lime}
- SHAP (lokal)       : {$shap}
- Penting global     : {$global}

Leksikon aroma yang diizinkan:
{$lexiconText}

ATURAN WAJIB:
1. Sebut maksimal 3 aroma utama, pilih dari leksikon di atas saja.
2. Setiap aroma WAJIB menyertakan kode sensor pendukungnya dari leksikon.
3. Jangan mengarang konsentrasi, ppm, atau senyawa spesifik yang tidak disebut di leksikon.
4. Sensor gas bersifat non-selektif: gunakan kata "indikasi", bukan "terdeteksi".
5. Tulis dalam bahasa Indonesia.

FORMAT JAWABAN: JSON dengan isi:
{"aroma_utama":[{"term":"melati","sensors":["MQ138","MQ135"]}],"catatan":"...","keyakinan":"rendah|sedang|tinggi","proper":"..."}
PROMPT;
    }

    /**
     * Panggil Gemini dan kembalikan array terstruktur + hasil validasi.
     */
    public function describe(array $explanation): array
    {
        if (! $this->isConfigured()) {
            return $this->fallback($explanation, 'GEMINI_API_KEY belum diisi di .env.');
        }

        $response = $this->callWithRetry($this->buildPrompt($explanation));

        if ($response === null) {
            return $this->fallback($explanation, 'Gemini tidak dapat dihubungi (503/429 berulang).');
        }

        if ($response->failed()) {
            $message = $response->json('error.message') ?? $response->body();
            Log::error('[Gemini] ' . $response->status() . ': ' . mb_substr((string) $message, 0, 500));
            return $this->fallback($explanation, 'Gemini menolak permintaan: ' . mb_substr((string) $message, 0, 200));
        }

        $text = $response->json('candidates.0.content.parts.0.text')
            ?? $response->json('candidates.0.content.1.text')
            ?? null;

        if (! $text) {
            return $this->fallback($explanation, 'Respons Gemini kosong.');
        }

        return $this->parse((string) $text, $explanation);
    }

    /**
     * Panggil Gemini dengan retry untuk error transien (429/503/500).
     */
    private function callWithRetry(string $prompt): ?\Illuminate\Http\Client\Response
    {
        $attempts = 5;
        $backoff = [2, 4, 8, 12, 20];

        for ($i = 1; $i <= $attempts; $i++) {
            try {
                $response = Http::timeout($this->timeout)
                    ->withQueryParameters(['key' => $this->apiKey])
                    ->post(self::ENDPOINT . "/{$this->model}:generateContent", [
                        'contents' => [
                            ['parts' => [['text' => $prompt]]],
                        ],
                        'generationConfig' => [
                            'temperature'     => 0.3,
                            'maxOutputTokens' => 700,
                            // Paksa JSON supaya parser tidak perlu menebak format.
                            'responseMimeType' => 'application/json',
                            'responseSchema'   => $this->responseSchema(),
                        ],
                    ]);
            } catch (\Throwable $e) {
                Log::error("[Gemini] percobaan {$i} gagal: " . $e->getMessage());
                $response = null;
            }

            if ($response === null) {
                sleep(2);
                continue;
            }

            if (! $response->failed()) {
                return $response;
            }

            // 429 = rate limit, 503 = overload, 500 = error server: semuanya sementara.
            $transient = in_array($response->status(), [429, 500, 502, 503, 504], true);
            if (! $transient || $i === $attempts) {
                return $response;
            }

            Log::warning("[Gemini] {$response->status()} transient, retry {$i}/{$attempts}");
            sleep($backoff[$i - 1] ?? 20);
        }

        return null;
    }

    /**
     * Skema output Gemini. responseSchema membuat model tidak mungkin
     * mengembalikan teks bebas, sehingga parsing selalu berhasil.
     */
    private function responseSchema(): array
    {
        return [
            'type'                 => 'object',
            'properties'           => [
                'aroma_utama' => [
                    'type'  => 'array',
                    'items' => [
                        'type'       => 'object',
                        'properties' => [
                            'term'    => ['type' => 'string', 'description' => 'Nama aroma dari leksikon'],
                            'sensors' => [
                                'type'  => 'array',
                                'items' => ['type' => 'string'],
                            ],
                        ],
                        'required'   => ['term', 'sensors'],
                    ],
                ],
                'catatan'    => ['type' => 'string', 'description' => 'Penjelasan singkat pola sensor'],
                'keyakinan'  => ['type' => 'string', 'enum' => ['rendah', 'sedang', 'tinggi']],
                'proper'     => ['type' => 'string', 'description' => 'Peringatan bahwa ini hipotesis'],
            ],
            'required'             => ['aroma_utama', 'catatan', 'keyakinan', 'proper'],
        ];
    }

    /**
     * Parse hasil Gemini. Jalur utama JSON (dipaksa lewat responseSchema),
     * jalur cadangan teks untuk model lama yang mengabaikan skema.
     */
    private function parse(string $text, array $explanation): array
    {
        $data = json_decode($text, true);

        if (is_array($data) && isset($data['aroma_utama'])) {
            $aromas = [];
            foreach ((array) $data['aroma_utama'] as $item) {
                $aromas[] = [
                    'term'    => trim((string) ($item['term'] ?? '')),
                    'sensors' => array_values(array_filter(array_map(
                        'trim',
                        array_map('strval', (array) ($item['sensors'] ?? []))
                    ))),
                ];
            }

            return [
                'aromas'     => array_values(array_filter($aromas, fn ($a) => $a['term'] !== '')),
                'catatan'    => trim((string) ($data['catatan'] ?? '')),
                'keyakinan'  => trim((string) ($data['keyakinan'] ?? '')) ?: 'sedang',
                'proper'     => trim((string) ($data['proper'] ?? '')),
                'wheel_terms' => array_map(
                    fn ($t) => [
                        'term' => (string) ($t['label'] ?? $t['term'] ?? ''),
                        'category' => (string) ($t['category'] ?? $t['category_label'] ?? ''),
                    ],
                    $this->wheel_lexicon
                ),
                'aroma_terms' => $this->aroma_terms,
                'raw'        => $text,
                'model'      => $this->model,
                'source'     => 'gemini',
                'validation' => $this->validate(
                    array_values(array_filter($aromas, fn ($a) => $a['term'] !== '')),
                    $explanation
                ),
            ];
        }

        // Jalur cadangan: model mengembalikan teks bebas.
        $sections = $this->extractSection($text);
        $aromas = $this->parseAromas($sections['AROMA_UTAMA'] ?? '');

        return [
            'aromas'     => $aromas,
            'catatan'    => trim($sections['CATATAN'] ?? ''),
            'keyakinan'  => trim($sections['KEYAKINAN'] ?? '') ?: 'sedang',
            'proper'     => trim($sections['PROPER'] ?? ''),
            'raw'        => $text,
            'model'      => $this->model,
            'source'     => 'gemini',
            'validation' => $this->validate($aromas, $explanation),
        ];
    }

    private function extractSection(string $text): array
    {
        $sections = [];
        foreach (preg_split('/\R/', $text) as $line) {
            $line = trim($line);
            if ($line === '' || ! str_contains($line, ':')) {
                continue;
            }
            [$key, $value] = explode(':', $line, 2);
            $key = strtoupper(trim(preg_replace('/[^A-Z_]/', '', strtoupper($key)) ?? ''));
            if ($key !== '') {
                $sections[$key] = trim($value);
            }
        }

        return $sections;
    }

    /**
     * Pisahkan tiap aroma beserta sensor pendukungnya.
     *
     * @return array<int, array{term: string, sensors: array<int, string>}>
     */
    private function parseAromas(string $line): array
    {
        $aromas = [];
        foreach (preg_split('/\s*[|;]\s*/', $line) as $chunk) {
            $chunk = trim($chunk);
            if ($chunk === '') {
                continue;
            }

            $sensors = [];
            // Kurung penutup tidak dijamin ada, jadi jangan bergantung pada ")".
            if (preg_match('/\(?\s*sensor\s*:?\s*([^)\]]*)/iu', $chunk, $m)) {
                $sensors = array_values(array_filter(array_map(
                    'trim',
                    preg_split('/[,\/]+/', $m[1]) ?: []
                )));
                $chunk = trim(preg_replace('/\(?\s*sensor\s*:?.*/iu', '', $chunk) ?? $chunk);
                $chunk = rtrim($chunk, '() ,');
            }

            $aromas[] = [
                'term'    => trim($chunk),
                'sensors' => $sensors,
            ];
        }

        return $aromas;
    }

    /**
     * Audit output LLM terhadap leksikon lokal.
     *
     * @return array{valid: bool, issues: array<int, string>, checked: int}
     */
    private function validate(array $aromas, array $explanation): array
    {
        $issues = [];
        $checked = 0;

        $dominant = array_map('strtoupper', $this->dominantSensors($explanation));
        $expected = [];

        foreach ($this->wheel_lexicon as $item) {
            $term = trim((string) ($item['label'] ?? $item['term'] ?? ''));
            if ($term === '') {
                continue;
            }

            $expected[mb_strtolower($term)] = array_values(array_unique(array_map(
                'strtoupper',
                array_map('strval', (array) ($item['sensors'] ?? []))
            )));
        }

        if ($expected === []) {
            foreach (self::AROMA_SENSOR_MAP_FALLBACK as $term => $sensors) {
                $expected[mb_strtolower((string) $term)] = array_values(array_unique(array_map('strtoupper', $sensors)));
            }
        }

        foreach ($aromas as $aroma) {
            $term = trim((string) ($aroma['term'] ?? ''));
            if ($term === '') {
                continue;
            }

            $checked++;
            $normalized = mb_strtolower($term);
            $match = null;

            foreach (array_keys($expected) as $key) {
                if ($normalized === $key || str_contains($normalized, $key) || str_contains($key, $normalized)) {
                    $match = $key;
                    break;
                }
            }

            if ($match === null) {
                $issues[] = "Aroma '{$term}' tidak ada di leksikon.";
                continue;
            }

            $provided = array_values(array_unique(array_map('strtoupper', array_map(
                'trim',
                array_map('strval', (array) ($aroma['sensors'] ?? []))
            ))));

            if ($provided === []) {
                $issues[] = "Aroma '{$term}' tidak mencantumkan sensor pendukung.";
                continue;
            }

            $allowed = $expected[$match];
            $unsupported = array_values(array_diff($provided, $allowed));
            if ($unsupported !== []) {
                $issues[] = "Aroma '{$term}' memakai sensor di luar leksikon: " . implode(', ', $unsupported) . '.';
                continue;
            }

            if ($dominant !== [] && array_intersect($provided, $dominant) === []) {
                $issues[] = "Aroma '{$term}' tidak didukung sensor dominan (" . implode(', ', $dominant) . ').';
            }
        }

        return [
            'valid'   => $issues === [] && $checked > 0,
            'issues'  => $issues,
            'checked' => $checked,
        ];
    }

    /**
     * Sensor yang paling berpengaruh menurut SHAP untuk observasi ini.
     *
     * @return array<int, string>
     */
    private function dominantSensors(array $explanation): array
    {
        $features = $explanation['methods']['shap']['features']
            ?? $explanation['methods']['lime']['features']
            ?? [];

        return array_slice(array_map(fn ($f) => (string) $f['sensor'], $features), 0, 5);
    }

    private function featureLines(array $features, ?string $labelKey, string $valueKey): string
    {
        if ($features === []) {
            return '(tidak ada)';
        }

        $parts = [];
        foreach (array_slice($features, 0, 6) as $feature) {
            $name  = $feature['sensor'] ?? '?';
            $value = number_format((float) ($feature[$valueKey] ?? 0), 4);
            $rule  = ($labelKey && ! empty($feature[$labelKey]))
                ? " [{$feature[$labelKey]}]"
                : '';
            $parts[] = "{$name}{$rule}={$value}";
        }

        return implode(', ', $parts);
    }

    private function bandLines(array $description): string
    {
        $parts = [];
        foreach ($description as $sensor => $info) {
            $parts[] = "{$sensor}={$info['band']} (z={$info['z']})";
        }

        return implode(', ', $parts);
    }

    /**
     * Narasi cadangan bila Gemini tidak tersedia - isi tetap dari data XAI,
     * bukan teks kosong, supaya demo tidak bergantung pada API.
     */
    private function fallback(array $explanation, string $reason): array
    {
        $features = $explanation['methods']['shap']['features']
            ?? $explanation['methods']['lime']['features']
            ?? [];

        $terms = [];
        foreach ($features as $feature) {
            $term = $this->termForSensor((string) $feature['sensor']);
            if ($term !== null && ! in_array($term, array_column($terms, 'term'), true)) {
                $terms[] = ['term' => $term, 'sensors' => [(string) $feature['sensor']]];
            }
            if (count($terms) >= 3) {
                break;
            }
        }

        return [
            'aromas'     => $terms,
            'catatan'    => 'Narasi cadangan dari aturan lokal karena Gemini tidak tersedia.',
            'keyakinan'  => 'rendah',
            'proper'     => 'Deskripsi aroma berbasis sensor bersifat hipotesis, bukan uji panelis.',
            'raw'        => '',
            'model'      => null,
            'source'     => 'fallback',
            'validation' => [
                'valid'   => true,
                'issues'  => [$reason],
                'checked' => count($terms),
            ],
        ];
    }

    private function termForSensor(string $sensor): ?string
    {
        $map = [
            'MQ138'   => 'melati',
            'MQ135'   => 'mawar',
            'MQ6'     => 'apel',
            'MQ3'     => 'saroteng',
            'MQ4'     => 'rumput',
            'TGS2620' => 'rumput',
            'TGS2602' => 'melati',
            'MQ2'     => 'asap',
            'MQ5'     => 'karamel',
            'MQ7'     => 'karamel',
        ];

        return $map[$sensor] ?? null;
    }
}
