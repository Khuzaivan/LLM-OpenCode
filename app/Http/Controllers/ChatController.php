<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Support\Facades\Http;

class ChatController extends Controller
{
    public function index()
    {
        return view('chat');
    }

    public function sendMessage(Request $request)
    {
        $validated = $request->validate([
            'message' => ['required', 'string', 'max:10000'],
            'model' => ['nullable', 'string', 'max:255'],
        ]);
        $userPrompt = trim($validated['message']);
        $model = trim((string) $request->input('model', env('OPENCODE_MODEL', 'big-pickle')));
        $model = $model !== '' ? $model : env('OPENCODE_MODEL', 'big-pickle');
        $contextText = '';

        try {
            $ragUrl = rtrim(env('TNOSE_XAI_URL', 'http://127.0.0.1:8001'), '/');
            try {
                $ragResponse = Http::acceptJson()
                    ->timeout((int) env('TNOSE_XAI_TIMEOUT', 120))
                    ->post("{$ragUrl}/api/rag-search", [
                        'prompt' => $userPrompt,
                    ]);

                $context = $ragResponse->successful()
                    ? $ragResponse->json('context', [])
                    : [];

                $contextText = is_array($context)
                    ? collect($context)
                        ->filter(fn ($item): bool => is_array($item))
                        ->map(fn (array $item): string => trim((string) ($item['chunk_content'] ?? '')))
                        ->filter()
                        ->implode("\n\n")
                    : '';
            } catch (\Throwable $exception) {
                $contextText = '';
            }

            $contextText = $contextText ?: 'Tidak ditemukan konteks spesifik di Knowledge Base.';
            $fallbackReply = $contextText === 'Tidak ditemukan konteks spesifik di Knowledge Base.'
                ? 'Maaf, data yang relevan tidak ditemukan di Knowledge Base.'
                : "Berikut konteks yang ditemukan di Knowledge Base:\n\n{$contextText}";

            $systemInstruction = <<<SYSTEM
Kamu adalah Agent Khusus 'database-assistant' yang bertugas mengelola informasi Knowledge Base Teh, Sensor E-Nose (TGS/MQ, VOCs), serta data tabel 'student' dari MariaDB.

ATURAN GUARDRAILS KETAT (STRICT BOUNDARIES):
1. Fokus Utama: Jawab pertanyaan HANYA berdasarkan konteks Knowledge Base yang disediakan (Data Teh, Sensor E-Nose, dan Tabel Student).
2. Pembatasan Topik (Out-of-Scope Guardrail): Jika pertanyaan pengguna SAMA SEKALI TIDAK RELEVAN dengan konteks Teh, Sensor E-Nose, atau Data Student (misalnya pertanyaan tentang politik, koding umum, resep masakan umum, hiburan, dll.), JANGAN jawab pertanyaan tersebut.
3. Respon Penolakan Halus: Jika di luar topik, kembalikan balasan resmi: 'Maaf, sebagai Agent Database Assistant, saya hanya difokuskan untuk menjawab pertanyaan terkait Knowledge Base Teh, Sensor E-Nose, serta Data Student di database.'
4. Format Output: Jawab dengan narasi bahasa Indonesia yang sopan, rapi, dan informatif layaknya asisten pintar AI umum.

KNOWLEDGE BASE:
---
{$contextText}
---
SYSTEM;

            $opencodeUrl = rtrim(env('OPENCODE_API_URL', 'http://127.0.0.1:4096'), '/');
            $llmClient = Http::acceptJson()
                ->timeout((int) env('OPENCODE_TIMEOUT', 300));

            if ($opencodeKey = env('OPENCODE_API_KEY')) {
                $llmClient = $llmClient->withToken($opencodeKey);
            }

            $llmResponse = $llmClient->post("{$opencodeUrl}/v1/chat/completions", [
                'model' => $model,
                'messages' => [
                    [
                        'role' => 'system',
                        'content' => $systemInstruction,
                    ],
                    [
                        'role' => 'user',
                        'content' => $userPrompt,
                    ],
                ],
            ]);

            if ($llmResponse->failed()) {
                return $this->successResponse($fallbackReply);
            }

            $aiReply = trim((string) $llmResponse->json('choices.0.message.content', ''));
            if ($aiReply === '') {
                return $this->successResponse($fallbackReply);
            }

            return $this->successResponse($aiReply);
        } catch (\Throwable $exception) {
            $fallbackReply = $contextText !== ''
                ? "Berikut konteks yang ditemukan di Knowledge Base:\n\n{$contextText}"
                : 'Maaf, data yang relevan tidak ditemukan di Knowledge Base.';

            return $this->successResponse($fallbackReply);
        }
    }

    private function successResponse(string $reply)
    {
        return response()->json([
            'status' => 'success',
            'reply' => $reply,
            'answer' => $reply,
        ]);
    }
}