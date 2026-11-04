<?php

namespace Tests\Unit;

use App\Services\OpenCodeClient;
use PHPUnit\Framework\TestCase;

class OpenCodeClientTest extends TestCase
{
    public function test_it_reads_text_from_canonical_info_parts_message(): void
    {
        $message = [
            'info' => [
                'id' => 'message-1',
                'role' => 'assistant',
                'time' => ['completed' => 2000],
            ],
            'parts' => [
                ['type' => 'text', 'text' => 'Jawaban canonical'],
            ],
        ];

        self::assertSame('Jawaban canonical', OpenCodeClient::getAssistantText($message));
    }

    public function test_it_reads_text_from_string_content(): void
    {
        self::assertSame(
            'Jawaban string',
            OpenCodeClient::getAssistantText([
                'type' => 'assistant',
                'content' => 'Jawaban string',
            ])
        );
    }

    public function test_it_reads_text_from_nested_data_message(): void
    {
        self::assertSame(
            'Jawaban nested',
            OpenCodeClient::getAssistantText([
                'data' => [
                    'message' => [
                        'parts' => [['type' => 'text', 'content' => 'Jawaban nested']],
                    ],
                ],
            ])
        );
    }

    public function test_it_removes_internal_prompt_from_user_history(): void
    {
        $content = "Gaya jawaban global: instruksi internal.\n\n=== MCP Context ===\nStudent Records...\n\nUser Question: Pertanyaan asli pengguna";

        self::assertSame(
            'Pertanyaan asli pengguna',
            OpenCodeClient::sanitizeUserText($content)
        );
    }

    public function test_it_keeps_plain_user_history_text(): void
    {
        self::assertSame(
            'Pertanyaan biasa',
            OpenCodeClient::sanitizeUserText('Pertanyaan biasa')
        );
    }

    public function test_it_normalizes_top_level_message_arrays(): void
    {
        $messages = [['role' => 'user', 'content' => 'Pertanyaan']];

        self::assertSame($messages, OpenCodeClient::normalizeMessages($messages));
    }

    public function test_it_normalizes_wrapped_message_arrays(): void
    {
        $messages = [['role' => 'assistant', 'content' => 'Jawaban']];

        self::assertSame(
            $messages,
            OpenCodeClient::normalizeMessages(['data' => ['messages' => $messages]])
        );
    }
}
