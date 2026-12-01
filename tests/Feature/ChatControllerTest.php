<?php

namespace Tests\Feature;

use Illuminate\Http\Client\Request as HttpRequest;
use Illuminate\Support\Facades\Http;
use Tests\TestCase;

class ChatControllerTest extends TestCase
{
    private string $ragUrl;
    private string $opencodeUrl;

    protected function setUp(): void
    {
        parent::setUp();

        $this->ragUrl = rtrim(
            env('TNOSE_XAI_URL', 'http://127.0.0.1:8001'),
            '/'
        );

        $this->opencodeUrl = rtrim(
            env('OPENCODE_API_URL', 'http://127.0.0.1:4096'),
            '/'
        );

        Http::preventStrayRequests();
    }

    public function test_chat_forwards_selected_model_and_rag_context_to_opencode(): void
    {
        Http::fake([
            "{$this->ragUrl}/api/rag-search" => Http::response([
                'context' => [
                    [
                        'chunk_content' =>
                            'Aroma teh hijau memiliki karakter vegetal.',
                    ],
                ],
            ], 200),

            "{$this->opencodeUrl}/v1/chat/completions" => Http::response([
                'choices' => [
                    [
                        'message' => [
                            'content' => 'Jawaban dari model terpilih.',
                        ],
                    ],
                ],
            ], 200),
        ]);

        $response = $this->postJson('/chat/send', [
            'message' => 'Apa karakter aroma teh hijau?',
            'model' => 'free-model-test',
        ]);

        $response->assertOk()
            ->assertJsonPath('status', 'success')
            ->assertJsonPath('reply', 'Jawaban dari model terpilih.');

        Http::assertSent(function (HttpRequest $request): bool {
            return $request->url() ===
                "{$this->ragUrl}/api/rag-search"
                && $request->method() === 'POST'
                && ($request->data()['prompt'] ?? '') ===
                    'Apa karakter aroma teh hijau?';
        });

        Http::assertSent(function (HttpRequest $request): bool {
            if (
                $request->url() !==
                "{$this->opencodeUrl}/v1/chat/completions"
            ) {
                return false;
            }

            $payload = $request->data();

            $systemPrompt =
                $payload['messages'][0]['content'] ?? '';

            return $request->method() === 'POST'
                && ($payload['model'] ?? '') === 'free-model-test'
                && ($payload['messages'][1]['content'] ?? '') ===
                    'Apa karakter aroma teh hijau?'
                && str_contains($systemPrompt, 'database-assistant')
                && str_contains(
                    $systemPrompt,
                    'Aroma teh hijau memiliki karakter vegetal.'
                );
        });
    }

    public function test_chat_returns_rag_fallback_when_opencode_fails(): void
    {
        Http::fake([
            "{$this->ragUrl}/api/rag-search" => Http::response([
                'context' => [
                    [
                        'chunk_content' =>
                            'Data aroma tersedia di Knowledge Base.',
                    ],
                ],
            ], 200),

            "{$this->opencodeUrl}/v1/chat/completions" =>
                Http::response([], 503),
        ]);

        $response = $this->postJson('/chat/send', [
            'message' => 'Tampilkan data aroma.',
            'model' => 'another-free-model',
        ]);

        $response->assertOk()
            ->assertJsonPath('status', 'success')
            ->assertJsonPath(
                'reply',
                "Berikut konteks yang ditemukan di Knowledge Base:\n\nData aroma tersedia di Knowledge Base."
            );

        Http::assertSent(function (HttpRequest $request): bool {
            return $request->url() ===
                "{$this->ragUrl}/api/rag-search";
        });

        Http::assertSent(function (HttpRequest $request): bool {
            return $request->url() ===
                "{$this->opencodeUrl}/v1/chat/completions";
        });
    }
}