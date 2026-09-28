<?php

namespace App\Services;

use Illuminate\Http\Client\ConnectionException;
use Illuminate\Http\Client\Response;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Facades\Log;
use RuntimeException;

/**
 * Client HTTP untuk service Python T-Nose XAI (FastAPI di port 5007).
 *
 * Semua kegagalan dikembalikan sebagai exception agar controller bisa
 * menampilkan pesan yang jelas ke user, bukan diam-diam halaman kosong.
 */
class TnoseClient
{
    private string $baseUrl;

    private int $timeout;

    public function __construct()
    {
        $this->baseUrl = rtrim(config('services.tnose.url', 'http://127.0.0.1:5007'), '/');
        $this->timeout = (int) config('services.tnose.timeout', 120);
    }

    public function baseUrl(): string
    {
        return $this->baseUrl;
    }

    private function get(string $path, array $query = []): array
    {
        $response = $this->send(fn($client) => $client->get($this->baseUrl . $path, $query));
        return $this->decode($response, "GET {$path}");
    }

    private function post(string $path, array $body): array
    {
        $response = $this->send(fn($client) => $client->post($this->baseUrl . $path, $body));
        return $this->decode($response, "POST {$path}");
    }

    private function send(callable $call): Response
    {
        try {
            return $call(Http::timeout($this->timeout)->acceptJson());
        } catch (ConnectionException $e) {
            Log::error('[Tnose] Service tidak bisa dihubungi: ' . $e->getMessage());
            throw new TnoseUnavailableException(
                "Service T-Nose XAI tidak aktif di {$this->baseUrl}. Jalankan: scripts\\start-tnose.ps1",
                previous: $e
            );
        }
    }

    private function decode(Response $response, string $label): array
    {
        if ($response->failed()) {
            $detail = $response->json('detail') ?? $response->body();
            Log::error("[Tnose] {$label} gagal ({$response->status()}): " . mb_substr((string) $detail, 0, 500));
            throw new TnoseException("[Tnose] {$label} gagal: " . mb_substr((string) $detail, 0, 300));
        }

        return (array) $response->json();
    }

    public function health(): array
    {
        return $this->get('/health');
    }

    public function manifest(): array
    {
        return $this->get('/manifest');
    }

    public function samples(): array
    {
        return $this->get('/samples');
    }

    /**
     * @param  array<string, float>|null  $sensors
     */
    public function explain(?string $sampleId, ?array $sensors = null, int $top = 8, ?array $methods = null): array
    {
        $body = array_filter([
            'sample_id' => $sampleId,
            'sensors'   => $sensors,
            'top'       => $top,
            'methods'   => $methods,
        ], fn ($value) => $value !== null && $value !== []);

        return $this->post('/explain', $body);
    }

    public function evaluate(int $top = 5): array
    {
        return $this->post('/evaluate', ['top' => $top]);
    }

    public function wheel(): array
    {
        return $this->get('/wheel');
    }
}
