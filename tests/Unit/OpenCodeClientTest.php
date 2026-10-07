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
}
