<?php

namespace Tests\Feature;

use App\Services\OpenCodeClient;
use Illuminate\Http\Client\Request as HttpRequest;
use Illuminate\Support\Facades\Http;
use Tests\TestCase;

class OpenCodeClientApiTest extends TestCase
{
    public function test_it_sends_chat_to_the_current_opencode_message_endpoint(): void
    {
        Http::fake([
            'http://127.0.0.1:4096/session/ses_test/message' => Http::response([
                'info' => [
                    'id' => 'msg_test',
                    'role' => 'assistant',
                    'time' => ['completed' => 1000],
                ],
                'parts' => [
                    ['type' => 'text', 'text' => 'Jawaban test'],
                ],
            ], 200),
        ]);

        $response = app(OpenCodeClient::class)->sendMessage('ses_test', 'Pertanyaan test', [
            'model' => [
                'providerID' => 'opencode',
                'modelID' => 'big-pickle',
            ],
        ]);

        self::assertSame('Jawaban test', OpenCodeClient::getAssistantText($response->json()));

        Http::assertSent(function (HttpRequest $request): bool {
            $payload = $request->data();

            return $request->method() === 'POST'
                && $request->url() === 'http://127.0.0.1:4096/session/ses_test/message'
                && ($payload['parts'][0]['type'] ?? null) === 'text'
                && ($payload['parts'][0]['text'] ?? null) === 'Pertanyaan test'
                && ($payload['model']['providerID'] ?? null) === 'opencode'
                && ($payload['model']['modelID'] ?? null) === 'big-pickle';
        });
    }
}