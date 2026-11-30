<?php

namespace App\Http\Controllers;

use App\Services\AromaProfileNarrativeService;
use Illuminate\Http\Client\ConnectionException;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Cache;
use Illuminate\Support\Facades\Http;

class AromaProfileController extends Controller
{
    private function baseUrl(): string
    {
        return rtrim(config('services.tnose.url', 'http://127.0.0.1:5007'), '/');
    }

    private function cacheKey(string $code, int $perCode): string
    {
        return 'tnose:aroma-profile:' . hash('sha256', $code . '|' . $perCode);
    }

    public function index()
    {
        return view('tnose.aroma-profile');
    }

    public function codes()
    {
        try {
            $response = Http::timeout(20)->acceptJson()->get($this->baseUrl() . '/api/aroma/codes');

            return response()->json($response->json() ?? ['detail' => $response->body()], $response->status());
        } catch (ConnectionException $e) {
            return response()->json(['detail' => 'FastAPI tidak dapat dihubungi pada port 5007.'], 503);
        }
    }

    public function profile(Request $request)
    {
        $data = $request->validate([
            'code' => ['required', 'string', 'max:60'],
            'per_code' => ['nullable', 'integer', 'min:1', 'max:60'],
        ]);

        $code = strtoupper(trim($data['code']));
        $perCode = (int) ($data['per_code'] ?? 60);

        try {
            $response = Http::timeout(240)->acceptJson()->get(
                $this->baseUrl() . '/api/aroma/profile/' . rawurlencode($code),
                ['per_code' => $perCode]
            );

            $payload = $response->json();
            if ($response->successful() && is_array($payload)) {
                // Cache hasil backend asli; AI tidak menerima profil bebas dari browser.
                Cache::put($this->cacheKey($code, $perCode), $payload, now()->addMinutes(20));
            }

            return response()->json($payload ?? ['detail' => $response->body()], $response->status());
        } catch (ConnectionException $e) {
            return response()->json(['detail' => 'FastAPI tidak merespons. Pastikan server aktif dan model telah dimuat.'], 503);
        }
    }

    public function narrative(Request $request, AromaProfileNarrativeService $service)
    {
        set_time_limit(180);
        $data = $request->validate([
            'code' => ['required', 'string', 'max:60'],
            'per_code' => ['required', 'integer', 'min:1', 'max:60'],
        ]);

        $code = strtoupper(trim($data['code']));
        $perCode = (int) $data['per_code'];
        $profile = Cache::get($this->cacheKey($code, $perCode));

        if (!is_array($profile)) {
            return response()->json([
                'detail' => 'Hasil profil belum tersedia atau cache kedaluwarsa. Klik Analisis aroma terlebih dahulu.',
            ], 409);
        }

        // Cegah penggunaan cache dengan kode yang tidak cocok.
        if (strtoupper(trim((string) ($profile['kode_teh'] ?? ''))) !== $code) {
            return response()->json(['detail' => 'Data profil tidak cocok dengan kode teh.'], 409);
        }

        return response()->json($service->describe($profile));
    }
}
