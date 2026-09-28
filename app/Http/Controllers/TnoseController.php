<?php

namespace App\Http\Controllers;

use App\Services\AromaNarrativeService;
use App\Services\TnoseClient;
use App\Services\TnoseException;
use Illuminate\Http\Request;

/**
 * Halaman /teh - Explainable AI untuk aroma teh hijau.
 *
 * Alur: pilih sampel → ambil penjelasan XAI dari service Python → susun
 * narasi aroma via Gemini → tampilkan bersama bukti sensor pendukungnya.
 */
class TnoseController extends Controller
{
    public function __construct(
        private TnoseClient $tnose,
        private AromaNarrativeService $narrative,
    ) {
    }

    public function index()
    {
        try {
            $samples = $this->tnose->samples();
        } catch (TnoseException $e) {
            return response()->view('tnose.index', [
                'error'   => $e->getMessage(),
                'samples' => null,
            ], 503);
        }

        $wheelTerms = $this->narrative->aroma_terms ?? [];

        return response()->view('tnose.index', [
            'error'       => null,
            'samples'     => $samples['samples'] ?? [],
            'clusters'    => $samples['clusters'] ?? [],
            'reference'   => $samples['reference_table'] ?? [],
            'geminiReady' => $this->narrative->isConfigured(),
            'serviceUrl'  => $this->tnose->baseUrl(),
            'wheelTerms'  => $wheelTerms,
        ]);
    }

    /**
     * Analisis satu sampel: XAI + narasi aroma.
     */
    public function analyze(Request $request)
    {
        $data = $request->validate([
            'sample_id' => ['nullable', 'string', 'max:60'],
            'top'       => ['nullable', 'integer', 'min:1', 'max:20'],
        ]);

        try {
            $explanation = $this->tnose->explain(
                sampleId: $data['sample_id'] ?? null,
                top: (int) ($data['top'] ?? 8),
            );
        } catch (TnoseException $e) {
            return response()->json([
                'status' => 'error',
                'reply'  => $e->getMessage(),
            ], 503);
        }

        $narration = $this->narrative->describe($explanation);

        return response()->json([
            'status'      => 'success',
            'explanation' => $explanation,
            'narration'   => $narration,
        ]);
    }

    /**
     * Uji konsistensi antar metode XAI untuk seluruh sampel.
     */
    public function evaluate(Request $request)
    {
        $data = $request->validate(['top' => ['nullable', 'integer', 'min:2', 'max:10']]);

        try {
            $report = $this->tnose->evaluate((int) ($data['top'] ?? 5));
        } catch (TnoseException $e) {
            return response()->json([
                'status' => 'error',
                'reply'  => $e->getMessage(),
            ], 503);
        }

        return response()->json(['status' => 'success', 'report' => $report]);
    }
}
