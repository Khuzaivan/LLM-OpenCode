<?php

namespace App\Http\Controllers\Api;

use App\Http\Controllers\Controller;
use App\Services\McpDatabaseBridge;
use App\Services\OpenCodeClient;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Http;

class OpenCodeController extends Controller
{
    private OpenCodeClient $client;
    private McpDatabaseBridge $mcpBridge;

    public function __construct(OpenCodeClient $client, McpDatabaseBridge $mcpBridge)
    {
        $this->client = $client;
        $this->mcpBridge = $mcpBridge;
    }

    /**
     * Health check
     */
    public function health(): JsonResponse
    {
        try {
            $response = $this->client->health();

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    /**
     * Get server info
     */
    public function getServer(): JsonResponse
    {
        try {
            $response = $this->client->getServer();

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Throwable $e) {
            return response()->json([
                'status' => 'error',
                'message' => 'OpenCode gagal memproses pesan. Silakan coba lagi.',
            ], 500);
        }
    }

    /**
     * Check if API is online
     */
    public function isOnline(): JsonResponse
    {
        $isOnline = $this->client->isOnline();
        return response()->json(['online' => $isOnline]);
    }

    // ==================== Models ====================

    /**
     * List all models
     */
    public function listModels(): JsonResponse
    {
        try {
            $response = $this->client->listModels();

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    /**
     * Get default model
     */
    public function getDefaultModel(): JsonResponse
    {
        try {
            $response = $this->client->getDefaultModel();

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    // ==================== Agents ====================

    /**
     * List all agents
     */
    public function listAgents(): JsonResponse
    {
        try {
            $response = $this->client->listAgents();

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    /**
     * Get specific agent
     */
    public function getAgent(string $agentId): JsonResponse
    {
        try {
            $response = $this->client->getAgent($agentId);

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    // ==================== Sessions ====================

    /**
     * List all sessions
     */
    public function listSessions(): JsonResponse
    {
        try {
            $response = $this->client->listSessions();

            if ($response->successful()) {
                $payload = $response->json();

                // Sesi narasi otomatis untuk dashboard XAI/profil aroma adalah
                // proses internal, bukan percakapan yang dibuat dari Chat utama.
                // Filter hanya daftar yang ditampilkan; jangan hapus sesi OpenCode.
                $isInternal = static function ($session): bool {
                    if (!is_array($session)) {
                        return false;
                    }

                    $title = trim((string) ($session['title'] ?? $session['name'] ?? ''));
                    return preg_match('/^(Narasi XAI\s*-|Penjelasan profil aroma\s*-)/iu', $title) === 1;
                };

                if (is_array($payload)) {
                    // Bentuk respons OpenCode: array sesi secara langsung.
                    if (array_is_list($payload)) {
                        $payload = array_values(array_filter(
                            $payload,
                            static fn ($session) => !$isInternal($session)
                        ));
                    // Toleransi bentuk respons yang dibungkus pada "data".
                    } elseif (isset($payload['data']) && is_array($payload['data'])
                        && array_is_list($payload['data'])) {
                        $payload['data'] = array_values(array_filter(
                            $payload['data'],
                            static fn ($session) => !$isInternal($session)
                        ));
                    }
                }

                return response()->json([
                    'status' => 'ok',
                    'data' => $payload,
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    /**
     * Create new session
     */
    public function createSession(Request $request): JsonResponse
    {
        try {
            $response = $this->client->createSession($request->all());

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ], 201);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    /**
     * Get specific session
     */
    public function getSession(string $sessionId): JsonResponse
    {
        try {
            $sessionResponse = $this->client->getSession($sessionId);

            if (!$sessionResponse->successful()) {
                return response()->json([
                    'status' => 'error',
                    'message' => OpenCodeClient::getErrorMessage($sessionResponse),
                ], $sessionResponse->status());
            }

            $sessionData = $sessionResponse->json();

            $messages = [];
            $warning = null;

            try {
                // Fetch session context (messages)
                $contextResponse = $this->client->getSessionContext($sessionId, 8);

                if (!$contextResponse->successful()) {
                    $warning = OpenCodeClient::getErrorMessage($contextResponse);
                } else {
                    $rawMessages = OpenCodeClient::normalizeMessages($contextResponse->json());
                foreach ($rawMessages as $msg) {
                    $role = $msg['type'] ?? $msg['role'] ?? $msg['info']['role'] ?? 'user';
                    $time = $msg['time'] ?? $msg['info']['time'] ?? [];
                    $timestamp = isset($time['created'])
                        ? \Carbon\Carbon::createFromTimestampMs($time['created'])->toIso8601String()
                        : now()->toIso8601String();

                    if ($role === 'user') {
                        $content = $this->displayUserPrompt(OpenCodeClient::getMessageText($msg));
                    } else {
                        $content = OpenCodeClient::getAssistantText($msg);
                    }

                    $messages[] = [
                        'role' => $role,
                        'content' => $content,
                        'timestamp' => $timestamp,
                    ];
                }
                }
            } catch (\Throwable $e) {
                $warning = 'Riwayat pesan tidak dapat dimuat dari server OpenCode.';
            }

            $sessionData['messages'] = $messages;
            if ($warning !== null) {
                $sessionData['warning'] = $warning;
            }

            return response()->json([
                'status' => 'ok',
                'data' => $sessionData,
            ]);
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    /**
     * Delete session
     */
    public function deleteSession(string $sessionId): JsonResponse
    {
        try {
            // Temukan path executable opencode secara dinamis
            $opencode = 'opencode';
            if (strtoupper(substr(PHP_OS, 0, 3)) === 'WIN') {
                $where = shell_exec('where.exe opencode');
                if ($where) {
                    $paths = array_filter(array_map('trim', explode("\n", $where)));
                    foreach ($paths as $path) {
                        if (str_ends_with(strtolower($path), '.cmd') || str_ends_with(strtolower($path), '.bat')) {
                            $opencode = $path;
                            break;
                        }
                    }
                    if ($opencode === 'opencode' && !empty($paths)) {
                        $opencode = array_values($paths)[0];
                    }
                }
            }

            // Coba hapus menggunakan CLI opencode jika tersedia
            $escapedSessionId = escapeshellarg($sessionId);
            $output = shell_exec('"' . $opencode . '" session delete ' . $escapedSessionId . ' 2>&1');

            if ($output && str_contains(strtolower($output), 'deleted')) {
                return response()->json([
                    'status' => 'ok',
                    'message' => 'Session deleted successfully',
                ]);
            }

            // Fallback ke HTTP API jika CLI gagal
            $response = $this->client->deleteSession($sessionId);

            // Cek apakah HTTP response sukses dan content type-nya adalah JSON (bukan HTML fallback)
            $contentType = $response->header('Content-Type');
            if ($response->successful() && str_contains($contentType, 'application/json')) {
                return response()->json([
                    'status' => 'ok',
                    'message' => 'Session deleted successfully',
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => 'Failed to delete session: ' . ($output ? trim($output) : OpenCodeClient::getErrorMessage($response)),
            ], $response->status() === 200 ? 500 : $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    /**
     * Get session statistics
     */
    public function getSessionStats(): JsonResponse
    {
        try {
            $response = $this->client->getSessionStats();

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    /**
     * Rename session
     */
    public function renameSession(Request $request, string $sessionId): JsonResponse
    {
        try {
            $validated = $request->validate(['name' => 'required|string']);

            // Temukan path executable opencode secara dinamis
            $opencode = 'opencode';
            if (strtoupper(substr(PHP_OS, 0, 3)) === 'WIN') {
                $where = shell_exec('where.exe opencode');
                if ($where) {
                    $paths = array_filter(array_map('trim', explode("\n", $where)));
                    foreach ($paths as $path) {
                        if (str_ends_with(strtolower($path), '.cmd') || str_ends_with(strtolower($path), '.bat')) {
                            $opencode = $path;
                            break;
                        }
                    }
                    if ($opencode === 'opencode' && !empty($paths)) {
                        $opencode = array_values($paths)[0];
                    }
                }
            }

            // Jalankan update database via CLI
            $escapedName = str_replace("'", "''", $validated['name']);
            $sql = "UPDATE session SET title = '{$escapedName}' WHERE id = '{$sessionId}'";
            $escapedSql = escapeshellarg($sql);

            $output = shell_exec('"' . $opencode . '" db ' . $escapedSql . ' 2>&1');

            // Fallback ke HTTP API jika CLI gagal
            $response = $this->client->renameSession($sessionId, $validated['name']);

            // Cek apakah HTTP response sukses dan content type-nya adalah JSON (bukan HTML fallback)
            $contentType = $response->header('Content-Type');
            $httpSuccess = $response->successful() && str_contains($contentType, 'application/json');

            if ($httpSuccess || trim($output) === '') {
                return response()->json([
                    'status' => 'ok',
                    'message' => 'Session renamed successfully',
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => 'Failed to rename session: ' . ($output ? trim($output) : OpenCodeClient::getErrorMessage($response)),
            ], 500);
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    /**
     * Switch session agent
     */
    public function switchAgent(Request $request, string $sessionId): JsonResponse
    {
        try {
            $validated = $request->validate(['agent' => 'required|string']);
            $response = $this->client->switchSessionAgent($sessionId, $validated['agent']);

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    /**
     * Switch session model
     */
    public function switchModel(Request $request, string $sessionId): JsonResponse
    {
        try {
            $validated = $request->validate(['model' => 'required']);
            $response = $this->client->switchSessionModel($sessionId, $request->input('model'));

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    // ==================== Chat & Messages ====================

    /**
     * Send message to session
     */
    public function sendMessage(Request $request, string $sessionId): JsonResponse
    {
        // Disable PHP max_execution_time limit for long LLM generations
        if (function_exists('set_time_limit')) {
            @set_time_limit(0);
        }

        try {
            $validated = $request->validate(['message' => 'required|string']);
            // Exclude UI-only fields that should NOT be forwarded to OpenCode's prompt API
            $options = $request->except(['message', 'include_db_context', 'agent', 'provider']);

            $messageText = $validated['message'];
            $userPrompt = $messageText;
            $agent = trim((string) $request->input('agent', env('OPENCODE_DEFAULT_AGENT', 'build')));
            $useTnoseAgent = $agent === 't-nose';

            // Switch agent if specified by the UI
            if ($agent !== '') {
                try {
                    $this->client->switchSessionAgent($sessionId, $agent);
                } catch (\Exception $e) {
                    \Log::warning('Failed to switch agent: ' . $e->getMessage());
                }
            }

            // Profil sensor lebih dahulu: hasilnya menentukan query RAG yang tepat.
            $aromaMeta = ['status' => 'not_requested', 'code' => null, 'warning' => null,
                'readings' => null, 'category' => null];
            $aromaData = ['status' => 'not_requested', 'context' => '', 'profile' => null];
            if ($useTnoseAgent) {
                $aromaData = app(\App\Services\ChatAromaProfileService::class)
                    ->contextFor($userPrompt, 60);
                $profile = $aromaData['profile'] ?? null;
                $aromaMeta = [
                    'status' => $aromaData['status'] ?? 'unavailable',
                    'code' => $aromaData['code'] ?? null,
                    'warning' => $aromaData['warning'] ?? null,
                    'readings' => is_array($profile) ? ($profile['berhasil'] ?? null) : null,
                    'category' => is_array($profile) ? ($profile['kategori_utama_agregat'] ?? null) : null,
                ];
            }

            // RAG tetap read-only. Untuk pertanyaan sampel gunakan kategori /
            // deskriptor hasil FastAPI, bukan hanya prompt kode GM.
            $ragMeta = ['status' => 'not_requested', 'references' => [], 'warnings' => []];
            if ($useTnoseAgent) {
                $ragData = $this->getRagContext(
                    $userPrompt,
                    is_array($aromaData['profile'] ?? null) ? $aromaData['profile'] : null
                );
                $ragMeta = [
                    'status' => $ragData['status'],
                    'references' => $ragData['references'],
                    'warnings' => $ragData['warnings'],
                ];
                $messageText = ($aromaData['context'] ?? '')
                    . "\n\n" . $ragData['context']
                    . "\n\nPERTANYAAN PENGGUNA:\n" . $userPrompt;

                // Pertahankan provider, model dan agent dari frontend;
                // agent t-nose tidak perlu tool akses file atau internet.
                $options['tools'] = [
                    'bash' => false, 'glob' => false, 'grep' => false,
                    'read' => false, 'edit' => false, 'write' => false,
                    'apply_patch' => false, 'webfetch' => false,
                    'websearch' => false, 'task' => false, 'list' => false,
                    'skill' => false,
                ];
            }

            $styleInstruction = 'Gunakan bahasa Indonesia yang jelas dan akurat. ' .
                'Jangan mengarang sumber, hasil GC-MS, hubungan sensor-aroma, atau kepastian prediksi.';
            if ($useTnoseAgent) {
                $styleInstruction .= ' Rujuk hanya pada referensi RAG yang benar-benar disediakan ' .
                    'untuk klaim dari Knowledge Base. Gunakan penanda [R1], [R2], dst ' .
                    'sesuai identitas sumber. Bila tidak ada referensi, katakan RAG tidak tersedia. ' .
                    'Jangan menggunakan tools, membaca file project, atau mengubah kode. ' .
                    'Tea Aroma Wheel hanyalah taksonomi deskriptor, bukan bukti sensor/VOC. ' .
                    'SHAP menjelaskan prediksi model, bukan intensitas aroma. ' .
                    'Ketika kategori teratas kurang dari 50 persen, sebut paling sering muncul, BUKAN mayoritas. ' .
                    'Data FastAPI adalah hasil hitung, bukan sitasi RAG. ' .
                    'Jangan menafsirkan label taxonomy sebagai bukti kimia. ' .
                    // Gaya narasi konsisten dengan dashboard profil aroma, tetapi
                    // tetap menyesuaikan pertanyaan pengguna.
                    'Jawab dengan bahasa Indonesia yang NATURAL, mengalir, mudah ' .
                    'dipahami mahasiswa dan pembimbing magang. Jangan hanya ' .
                    'menyalin JSON atau menumpuk angka dalam daftar panjang. ' .
                    'Jika pengguna meminta ANALISIS SAMPEL dan DATA HASIL ANALISIS ' .
                    'SENSOR DARI FASTAPI tersedia, susun jawaban dalam lima ' .
                    'bagian dengan judul: **Hasil prediksi aroma**, ' .
                    '**Penjelasan sensor dan gas**, **Mengapa kandidat ini muncul?**, ' .
                    '**Keterbatasan**, dan **Referensi**. ' .
                    'Pada bagian Hasil, sebut jumlah pembacaan, voting kelas RF, ' .
                    'kategori/deskriptor kandidat dan frekuensinya; hindari ' .
                    'menyebut kandidat dengan frekuensi kurang dari atau sama ' .
                    'dengan 50 persen sebagai mayoritas atau aroma dominan. ' .
                    'Pada bagian sensor, jelaskan alur pola respons E-Nose menuju ' .
                    'prediksi Random Forest dan kontribusi SHAP, lalu ceritakan ' .
                    'karakteristik umum atau kelompok gas yang dapat direspons ' .
                    'sensor paling berpengaruh HANYA bila tersedia dukungan ' .
                    'eksplisit dari cuplikan RAG yang dikirim. ' .
                    'Jika referensi sensor tidak tersedia, katakan karakteristik ' .
                    'gas spesifik belum dapat dikonfirmasi dari referensi yang ' .
                    'diterima; jangan mengarang target gas, nama molekul, ' .
                    'konsentrasi, atau reaksi biokimia. ' .
                    'Bedakan sensitivitas silang sensor terhadap gas dengan ' .
                    'bukti keberadaan senyawa tertentu pada sampel. ' .
                    'Pada bagian alasan kandidat, jelaskan secara eksplisit bahwa ' .
                    'JASMINE/APPLE/CEDAR/dan deskriptor lain berasal dari aturan ' .
                    'SHAP–taxonomy eksploratif, BUKAN identifikasi senyawa. ' .
                    'Gunakan sitasi [R1], [R2], dan seterusnya hanya untuk klaim ' .
                    'yang memang didukung cuplikan terkait, dan jangan mengaku ' .
                    'ada referensi untuk sensor bila yang tersedia hanya taxonomy. ' .
                    'Pada bagian keterbatasan, jelaskan bahwa frekuensi bukan ' .
                    'probabilitas atau akurasi aroma dan perlu validasi sensori ' .
                    'atau GC-MS. ' .
                    'Jika data FastAPI untuk sampel GAGAL atau kode tidak ' .
                    'tersedia, jangan membuat analisis atau nilai SHAP palsu; ' .
                    'jelaskan keterbatasan akses secara singkat. ' .
                    'Jika pertanyaan hanya TEORI UMUM atau percakapan biasa, ' .
                    'jangan memaksakan lima bagian tersebut; jawab langsung ' .
                    'sesuai maksud pertanyaan dengan narasi yang natural dan ' .
                    'referensi yang relevan saja. ' .
                    'Jika diminta membandingkan banyak sampel tetapi hanya ' .
                    'tersedia profil satu sampel, jelaskan bahwa data sampel ' .
                    'lain belum diambil; jangan mengarang perbandingan.';
            }
            $messageText = $styleInstruction . "\n\n" . $messageText;

            // Record this before sending. Some OpenCode releases only return
            // after generation is complete, so recording it afterwards makes
            // the completed assistant message look older than the request.
            $submittedAtMs = (int) (microtime(true) * 1000);

            // Send prompt message to OpenCode client
            $response = $this->client->sendMessage($sessionId, $messageText, $options);

            if ($response->successful()) {
                $assistantMessage = $response->json();
                if (is_array($assistantMessage['data'] ?? null)) {
                    $assistantMessage = $assistantMessage['data'];
                }

                if (OpenCodeClient::getAssistantText($assistantMessage) === '') {
                    $promptId = $assistantMessage['info']['id'] ?? null;
                    try {
                        $assistantMessage = $this->client->waitForAssistantMessage($sessionId, $promptId, $submittedAtMs);
                    } catch (\RuntimeException $e) {
                        return response()->json([
                            'status' => 'error',
                            'message' => $e->getMessage(),
                        ], 502);
                    }
                }

                if (!$assistantMessage) {
                    return response()->json([
                        'status' => 'error',
                        'message' => 'OpenCode belum mengirim respons sebelum batas waktu habis.',
                    ], 504);
                }

                $content = OpenCodeClient::getAssistantText($assistantMessage);

                if ($content === '') {
                    $error = $assistantMessage['error']['message'] ?? 'OpenCode tidak menghasilkan respons teks.';

                    return response()->json([
                        'status' => 'error',
                        'message' => $error,
                    ], 502);
                }

                return response()->json([
                    'status' => 'ok',
                    'data' => [
                        'content' => $content,
                        'message' => $assistantMessage,
                    ],
                    'rag' => $ragMeta,
                    'aroma' => $aromaMeta,
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    /**
     * Run command
     */
    public function runCommand(Request $request, string $sessionId): JsonResponse
    {
        try {
            $validated = $request->validate(['command' => 'required|string']);
            $response = $this->client->runCommand($sessionId, $validated['command']);

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    /**
     * Run shell command
     */
    public function runShellCommand(Request $request, string $sessionId): JsonResponse
    {
        try {
            $validated = $request->validate(['command' => 'required|string']);
            $response = $this->client->runShellCommand($sessionId, $validated['command']);

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    /**
     * Activate skill
     */
    public function activateSkill(Request $request, string $sessionId): JsonResponse
    {
        try {
            $validated = $request->validate(['skill' => 'required|string']);
            $params = $request->except('skill');

            $response = $this->client->activateSkill($sessionId, $validated['skill'], $params);

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    // ==================== Generation ====================

    /**
     * One-shot text generation
     */
    public function generate(Request $request): JsonResponse
    {
        try {
            $validated = $request->validate(['prompt' => 'required|string']);
            $options = $request->except('prompt');

            $response = $this->client->generate($validated['prompt'], $options);

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    // ==================== Providers ====================

    /**
     * List all providers
     */
    public function listProviders(): JsonResponse
    {
        try {
            $response = $this->client->listProviders();

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    /**
     * Get specific provider
     */
    public function getProvider(string $providerId): JsonResponse
    {
        try {
            $response = $this->client->getProvider($providerId);

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    // ==================== Skills ====================

    /**
     * List all skills
     */
    public function listSkills(): JsonResponse
    {
        try {
            $response = $this->client->listSkills();

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    // ==================== Commands ====================

    /**
     * List all commands
     */
    public function listCommands(): JsonResponse
    {
        try {
            $response = $this->client->listCommands();

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    // ==================== Shell ====================

    /**
     * List shell commands
     */
    public function listShellCommands(): JsonResponse
    {
        try {
            $response = $this->client->listShellCommands();

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    /**
     * Execute shell command
     */
    public function executeShellCommand(Request $request): JsonResponse
    {
        try {
            $validated = $request->validate(['command' => 'required|string']);
            $workdir = $request->input('workdir', '');

            $response = $this->client->executeShellCommand($validated['command'], $workdir);

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    /**
     * Get shell command output
     */
    public function getShellOutput(string $id): JsonResponse
    {
        try {
            $response = $this->client->getShellOutput($id);

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    /**
     * Stop shell command
     */
    public function stopShellCommand(string $id): JsonResponse
    {
        try {
            $response = $this->client->stopShellCommand($id);

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'message' => 'Shell command stopped',
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    // ==================== Filesystem ====================

    /**
     * Read file
     */
    public function readFile(Request $request): JsonResponse
    {
        try {
            $validated = $request->validate(['path' => 'required|string']);
            $response = $this->client->readFile($validated['path']);

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    /**
     * List directory
     */
    public function listDirectory(Request $request): JsonResponse
    {
        try {
            $path = $request->input('path', '');
            $response = $this->client->listDirectory($path);

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    /**
     * Find files
     */
    public function findFiles(Request $request): JsonResponse
    {
        try {
            $validated = $request->validate(['pattern' => 'required|string']);
            $response = $this->client->findFiles($validated['pattern']);

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    // ==================== Integrations ====================

    /**
     * List integrations
     */
    public function listIntegrations(): JsonResponse
    {
        try {
            $response = $this->client->listIntegrations();

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    /**
     * Get integration
     */
    public function getIntegration(string $integrationId): JsonResponse
    {
        try {
            $response = $this->client->getIntegration($integrationId);

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    /**
     * Connect integration with key
     */
    public function connectIntegrationWithKey(Request $request, string $integrationId): JsonResponse
    {
        try {
            $validated = $request->validate(['key' => 'required|string']);
            $data = $request->except('key');

            $response = $this->client->connectIntegrationWithKey($integrationId, $validated['key'], $data);

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    // ==================== Plugins ====================

    /**
     * List plugins
     */
    public function listPlugins(): JsonResponse
    {
        try {
            $response = $this->client->listPlugins();

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    // ==================== MCP ====================

    /**
     * List MCP servers
     */
    public function listMcpServers(): JsonResponse
    {
        try {
            $response = $this->client->listMcpServers();

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    /**
     * List MCP resources
     */
    public function listMcpResources(): JsonResponse
    {
        try {
            $response = $this->client->listMcpResources();

            if ($response->successful()) {
                return response()->json([
                    'status' => 'ok',
                    'data' => $response->json(),
                ]);
            }

            return response()->json([
                'status' => 'error',
                'message' => OpenCodeClient::getErrorMessage($response),
            ], $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'status' => 'error',
                'message' => $e->getMessage(),
            ], 500);
        }
    }

    /**
     * Transparent pass-through for every documented OpenCode V2 operation.
     */
    public function proxy(Request $request, ?string $path = ''): \Symfony\Component\HttpFoundation\Response
    {
        try {
            $response = $this->client->proxy(
                $request->method(),
                $path ?? '',
                $request->query(),
                $request->json()->all()
            );

            $headers = [];
            foreach (['Content-Type', 'Content-Disposition', 'Cache-Control'] as $header) {
                if ($value = $response->header($header)) {
                    $headers[$header] = $value;
                }
            }

            return response($response->body(), $response->status(), $headers);
        } catch (\Exception $e) {
            return response()->json([
                'message' => $e->getMessage(),
            ], 502);
        }
    }

    /**
     * Hanya tampilkan pertanyaan asli user pada riwayat Chat.
     * OpenCode menyimpan gabungan instruksi + konteks FastAPI/RAG + pertanyaan,
     * sehingga saat halaman refresh bagian internal harus disembunyikan.
     * Mendukung riwayat lama yang sudah terlanjur tersimpan.
     */
    private function displayUserPrompt(string $rawText): string
    {
        // Jangan mengubah pesan user biasa yang tidak diberi konteks internal.
        $isEnriched = str_starts_with(ltrim($rawText), 'Gunakan bahasa Indonesia yang jelas dan akurat.')
            || str_contains($rawText, 'DATA HASIL ANALISIS SENSOR DARI FASTAPI')
            || str_contains($rawText, 'REFERENSI RAG DARI MYSQL');

        if ($isEnriched && preg_match_all('/PERTANYAAN PENGGUNA:[ \t]*\r?\n/u', $rawText, $matches, PREG_OFFSET_CAPTURE)) {
            $last = end($matches[0]);
            $question = substr($rawText, $last[1] + strlen($last[0]));

            if (trim($question) !== '') {
                return trim(OpenCodeClient::sanitizeUserText($question));
            }
        }

        // Fallback untuk format RAG lama atau percakapan non-t-nose.
        return OpenCodeClient::sanitizeUserText($rawText);
    }

    /**
     * Retrieval FastAPI: payload memakai `query`, respons memakai `results`.
     * Tidak menjalankan operasi tulis ke MySQL.
     */
    private function getRagContext(string $prompt, ?array $aromaProfile = null): array
    {
        $result = ['status' => 'unavailable', 'references' => [], 'warnings' => [], 'context' => ''];
        try {
            $url = rtrim((string) config('services.tnose_xai.url', env('TNOSE_XAI_URL', 'http://127.0.0.1:5007')), '/');
            $isAromaProfile = is_array($aromaProfile)
                && trim((string) ($aromaProfile['kategori_utama_agregat'] ?? '')) !== '';
            $category = $isAromaProfile
                ? trim((string) $aromaProfile['kategori_utama_agregat']) : '';
            $descriptor = $isAromaProfile
                ? trim((string) ($aromaProfile['deskriptor_utama_sekategori'][0]['nama'] ?? '')) : '';

            if ($isAromaProfile) {
                // Cari langsung di taxonomy sesuai hasil sensor terhitung.
                $searchText = trim("Tea Aroma Wheel taxonomy kategori {$category} deskriptor {$descriptor}");
                $body = [
                    'query' => $searchText,
                    'top_k' => 20,
                    'topics' => ['Tea Tasting Wheel Taxonomy'],
                ];
            } else {
                // Jaga perilaku pertanyaan Chat lama.
                $needsWheel = (bool) preg_match('/(jasmine|floral|fruity|aroma wheel|tea aroma wheel|roda aroma|subkategori|kategori aroma)/i', $prompt);
                $body = ['query' => mb_substr(trim($prompt), 0, 2000), 'top_k' => 4];
                if ($needsWheel) {
                    $body['topics'] = ['Tea Tasting Wheel Taxonomy'];
                }
            }

            $response = Http::acceptJson()->asJson()->timeout(25)
                ->post("{$url}/api/rag-search", $body);
            if (!$response->successful()) {
                throw new \RuntimeException('FastAPI HTTP ' . $response->status() . ': ' . mb_substr($response->body(), 0, 180));
            }
            $references = $response->json('results', []);
            if (!is_array($references)) {
                throw new \RuntimeException('Field results pada respons RAG tidak valid');
            }

            if ($isAromaProfile) {
                // Kunci pengaman: singkirkan chunk aroma lain (seperti Earthy/Wood
                // untuk kasus FLORAL/JASMINE), jangan sitasi berdasarkan similarity saja.
                $references = array_values(array_filter($references, static function ($item) use ($category, $descriptor) {
                    if (!is_array($item)) {
                        return false;
                    }
                    $text = mb_strtoupper((string) ($item['chunk_content'] ?? ''));
                    return ($descriptor !== '' && str_contains($text, mb_strtoupper($descriptor)))
                        || str_contains($text, mb_strtoupper($category));
                }));
                usort($references, static function ($a, $b) use ($descriptor, $category) {
                    $relevance = static function ($item) use ($descriptor, $category) {
                        $text = mb_strtoupper((string) ($item['chunk_content'] ?? ''));
                        return ($descriptor !== '' && str_contains($text, mb_strtoupper($descriptor)) ? 2 : 0)
                            + (str_contains($text, mb_strtoupper($category)) ? 1 : 0);
                    };
                    return $relevance($b) <=> $relevance($a);
                });
            }

            // Untuk profil sampel: gabungkan referensi taxonomy dengan referensi
            // karakteristik sensor agar narasi gas berbasis sumber nyata.
            // Jika retrieval sensor gagal, jawaban masih dapat memakai taxonomy.
            if ($isAromaProfile) {
                $taxonomyRefs = array_slice($references, 0, 2);
                $sensorRefs = [];
                $topSensors = array_values(array_filter(array_slice(array_map(
                    static fn ($row) => is_array($row) ? trim((string) ($row['sensor'] ?? '')) : '',
                    $aromaProfile['sensor_sering_dominan'] ?? []
                ), 0, 3)));

                if ($topSensors !== []) {
                    try {
                        $sensorQuery = 'datasheet electronic nose gas sensor MOS sensitivitas cross sensitivity '
                            . implode(' ', $topSensors);
                        $sensorResponse = Http::acceptJson()->asJson()->timeout(20)
                            ->post("{$url}/api/rag-search", [
                                'query' => $sensorQuery,
                                'top_k' => 15,
                            ]);

                        if ($sensorResponse->successful()) {
                            $sensorItems = $sensorResponse->json('results', []);
                            if (is_array($sensorItems)) {
                                $seen = [];
                                foreach ($taxonomyRefs as $item) {
                                    $seen[($item['document_name'] ?? '') . '|' . ($item['chunk_index'] ?? '')] = true;
                                }
                                foreach ($sensorItems as $item) {
                                    if (!is_array($item)) {
                                        continue;
                                    }
                                    $content = (string) ($item['chunk_content'] ?? '');
                                    $document = (string) ($item['document_name'] ?? '');
                                    $key = $document . '|' . ($item['chunk_index'] ?? '');
                                    if ($content === '' || isset($seen[$key])) {
                                        continue;
                                    }
                                    $mentionsSensor = false;
                                    foreach ($topSensors as $sensor) {
                                        if (stripos($content . ' ' . $document, $sensor) !== false) {
                                            $mentionsSensor = true;
                                            break;
                                        }
                                    }
                                    $hasSensorInfo = preg_match('/(sensor|gas|MOS|sensitiv|SnO2|semikonduktor)/iu', $content) === 1;
                                    if (!$mentionsSensor || !$hasSensorInfo) {
                                        continue;
                                    }
                                    $seen[$key] = true;
                                    $sensorRefs[] = $item;
                                    if (count($sensorRefs) === 2) {
                                        break;
                                    }
                                }
                            }
                        } else {
                            $result['warnings'][] = 'Referensi sensor tidak tersedia (HTTP ' . $sensorResponse->status() . ').';
                        }
                    } catch (\Throwable $e) {
                        $result['warnings'][] = 'Pencarian referensi sensor gagal.';
                        \Log::warning('[T-Nose Chat RAG] Pencarian sensor gagal', ['error' => $e->getMessage()]);
                    }
                }
                $references = array_merge($taxonomyRefs, $sensorRefs);
            }

            $chunks = [];
            foreach (array_slice($references, 0, 4) as $index => $item) {
                if (!is_array($item)) {
                    continue;
                }
                $content = trim((string) ($item['chunk_content'] ?? ''));
                if ($content === '') {
                    continue;
                }
                $refId = 'R' . (count($result['references']) + 1);
                $document = (string) ($item['document_name'] ?? 'Tidak diketahui');
                $topic = (string) ($item['topic'] ?? 'Tanpa topik');
                $chunkIndex = (int) ($item['chunk_index'] ?? 0);
                $score = (float) ($item['score'] ?? 0);
                $result['references'][] = [
                    'ref' => $refId,
                    'document_name' => $document,
                    'topic' => $topic,
                    'chunk_index' => $chunkIndex,
                    'score' => $score,
                ];
                $chunks[] = "[{$refId}] Dokumen: {$document} | Topik: {$topic} | Chunk: {$chunkIndex}"
                    . "\n" . mb_substr($content, 0, 1000);
            }
            $result['status'] = count($chunks) ? 'ok' : 'empty';
            $result['context'] = count($chunks)
                ? "REFERENSI RAG DARI MYSQL (kutip berdasarkan nomor, jangan mengarang):\n"
                    . implode("\n\n", $chunks)
                : 'REFERENSI RAG: tidak ada chunk yang cocok dengan kategori/deskriptor aroma. Jangan mengarang sitasi atau mengutip aroma lain.';

            \Log::info('[T-Nose Chat RAG] Retrieval', [
                'status' => $result['status'],
                'references' => array_column($result['references'], 'document_name'),
                'aroma_category' => $category ?? null,
                'aroma_descriptor' => $descriptor ?? null,
            ]);
        } catch (\Throwable $e) {
            $result['warnings'][] = 'Retrieval RAG gagal: ' . $e->getMessage();
            $result['context'] = 'REFERENSI RAG: tidak tersedia karena kesalahan retrieval. Jangan mengarang sumber.';
            \Log::warning('[T-Nose Chat RAG] Retrieval gagal', ['error' => $e->getMessage()]);
        }
        return $result;
    }
}
