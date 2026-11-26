<!DOCTYPE html>
<html lang="id">

<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta name="csrf-token" content="{{ csrf_token() }}">
    <title>T-Nose XAI &middot; Analisis Aroma Teh Hijau</title>
    <link rel="stylesheet" href="{{ asset('css/style.css') }}">
    <link rel="stylesheet" href="{{ asset('css/tnose.css') }}">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
    <style>
        /* STEP 7: metadata LLM dan daftar referensi RAG. */
        .tn-narrative-body { margin: 18px 0; line-height: 1.75; white-space: normal; overflow-wrap: anywhere; }
        .tn-narrative-paragraph { margin: 0 0 14px; padding: 0; text-align: left; text-indent: 0; }
        .tn-narrative-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-top: 14px; }
        .tn-narrative-chip, .tn-rag-status { display: inline-block; border: 1px solid rgba(148,163,184,.24); border-radius: 999px; padding: 5px 10px; font-size: .75rem; color: #cbd5e1; }
        .tn-rag-ok { color: #6ee7b7; border-color: rgba(110,231,183,.35); }
        .tn-rag-warning { color: #fcd34d; border-color: rgba(252,211,77,.35); }
        .tn-rag-section { margin-top: 24px; padding-top: 18px; border-top: 1px solid rgba(148,163,184,.18); }
        .tn-rag-header { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px; }
        .tn-rag-header h3 { margin: 0; }
        .tn-rag-help, .tn-rag-empty { color: #94a3b8; font-size: .83rem; line-height: 1.6; margin: 9px 0 15px; }
        .tn-rag-item { border: 1px solid rgba(148,163,184,.2); border-radius: 12px; margin-top: 10px; background: rgba(148,163,184,.055); overflow: hidden; }
        .tn-rag-summary { display: flex; align-items: center; gap: 10px; padding: 12px; cursor: pointer; list-style: none; }
        .tn-rag-summary::-webkit-details-marker { display: none; }
        .tn-rag-summary::after { content: '⌄'; color: #94a3b8; margin-left: 4px; }
        .tn-rag-item[open] .tn-rag-summary::after { content: '⌃'; }
        .tn-rag-ref { flex-shrink: 0; border-radius: 7px; padding: 5px 8px; font-size: .77rem; font-weight: 700; background: rgba(45,212,191,.14); color: #5eead4; }
        .tn-rag-source { flex: 1; min-width: 0; overflow-wrap: anywhere; }
        .tn-rag-source strong { display: block; font-size: .87rem; line-height: 1.5; }
        .tn-rag-source small { display: block; color: #94a3b8; margin-top: 3px; }
        .tn-rag-tag { flex-shrink: 0; font-size: .7rem; color: #94a3b8; }
        .tn-rag-cited { color: #6ee7b7; }
        .tn-rag-detail { border-top: 1px solid rgba(148,163,184,.15); padding: 13px 15px; font-size: .8rem; color: #94a3b8; }
        .tn-rag-detail p { margin: 9px 0 0; white-space: pre-wrap; overflow-wrap: anywhere; color: #cbd5e1; line-height: 1.65; }
        @media (max-width: 640px) { .tn-rag-summary { flex-wrap: wrap; } .tn-rag-tag { margin-left: auto; } }
    </style>
</head>

<body class="tn-body">

<div class="tn-wrap">

    <header class="tn-head">
        <div>
            <h1>T-Nose &middot; Explainable AI Aroma Teh Hijau</h1>
            <p>Random Forest + SHAP untuk menjelaskan prediksi kategori teh</p>
        </div>
        <div class="tn-head-actions">
            <span class="tn-pill {{ $geminiReady ? 'tn-pill-good' : 'tn-pill-warn' }}">
                <span class="tn-dot"></span>
                OpenCode {{ $geminiReady ? 'dikonfigurasi' : 'belum dikonfigurasi' }}
            </span>
            <a href="{{ route('api.dashboard') }}" class="tn-btn">API Dashboard</a>
            <a href="{{ url('/') }}" class="tn-btn">Chat</a>
        </div>
    </header>

    @if ($error)
        <div class="tn-card">
            <h2>Service T-Nose belum aktif</h2>
            <p class="tn-sub">{{ $error }}</p>
            <div class="tn-note tn-note-warn">
                Jalankan service Python lebih dulu, lalu muat ulang halaman ini:
                <span class="tn-mono">powershell -ExecutionPolicy Bypass -File scripts\start-tnose.ps1</span>
            </div>
        </div>
    @else

        <div class="tn-grid tn-grid-2">

            {{-- ================= SAMPEL ================= --}}
            <aside>
                <div class="tn-card">
                    <h2>Daftar Sampel</h2>
                    <p class="tn-sub">{{ count($samples) }} sampel &middot; 60 pembacaan per sampel</p>
                    <div class="tn-sample-list">
                        @foreach ($samples as $sample)
                            <div class="tn-sample" data-sample="{{ $sample['sample_id'] }}">
                                <span>{{ $sample['sample_id'] }}</span>
                                @if (($sample['cluster'] ?? null) !== null)
                                    <span class="tn-cluster-tag c{{ $sample['cluster'] }}">K{{ $sample['cluster'] }}</span>
                                @endif
                            </div>
                        @endforeach
                    </div>
                </div>

                @if (! empty($clusters))
                    <div class="tn-card">
                        <h2>Kelompok Aroma</h2>
                        <p class="tn-sub">Hasil KMeans pada feature z-score. Bukan kategori mutu.</p>
                        @foreach ($clusters as $cluster)
                            <div style="margin-bottom:8px">
                                <span class="tn-cluster-tag c{{ $cluster['cluster'] }}">Klaster {{ $cluster['cluster'] }}</span>
                                <div class="tn-mono" style="color:var(--tn-muted);font-size:0.68rem;margin-top:4px">
                                    {{ implode(', ', $cluster['members']) }}
                                </div>
                            </div>
                        @endforeach
                    </div>
                @endif
            </aside>

            {{-- ================= HASIL ================= --}}
            <main>
                <div id="result">
                    <div class="tn-card">
                        <div class="tn-empty">Pilih sampel di sebelah kiri untuk melihat penjelasan XAI.</div>
                    </div>
                </div>
            </main>

        </div>

        {{-- ================= TERM WHEEL CHIP ================= --}}
        @if (! empty($wheelTerms))
        <div class="tn-card tn-card-wheel" style="margin-top:20px">
            <h2>Term Roda Aroma</h2>
            <p class="tn-sub">Kamus istilah aroma, bukan hasil deteksi sensor</p>
            <div class="tn-wheel-chips" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(100px,1fr));gap:8px;margin-top:12px">
                @foreach ($wheelTerms as $term)
                    <span class="tn-chip tn-chip-{{ $term['category'] }}">{{ $term['term'] }} <span class="tn-mono" style="font-size:0.65rem;color:var(--tn-muted)"></span></span>
                @endforeach
            </div>
        </div>
        @endif

        {{-- ================= KLAIM BATASAN ================= --}}
        @if (! empty($reference))
            <div class="tn-card">
                <h2>Batasan Klaim</h2>
                <p class="tn-sub">Sensor MOS bersifat non-selektif. Semua deskripsi aroma adalah hipotesis, bukan hasil uji panelis.</p>
                <ul class="tn-limits">
                    <li>Respons sensor hanya menunjukkan <strong>indikasi</strong> kecenderungan gas, bukan deteksi spesifik senyawa aroma.</li>
                    <li>Tidak boleh disimpulkan kandungan senyawa atau konsentrasi ppm dari nilai sensor; perlu GC-MS.</li>
                    <li>Klaster KMeans adalah pengelompokan pola aroma, bukan penilaian mutu teh.</li>
                    <li>Nomor kode pada dataset adalah nomor sampel, bukan nilai kualitas.</li>
                </ul>
            </div>
        @endif

    @endif

</div>

@if (! $error)
<script>
window.TNOSE = {
    analyzeUrl: "{{ route('teh.analyze') }}",
    evaluateUrl: "{{ route('teh.evaluate') }}",
    csrf: "{{ csrf_token() }}",
    plots: {
        pca: "{{ asset('storage/tnose/plots/pca_scatter.png') }}",
        profile: "{{ asset('storage/tnose/plots/cluster_profile.png') }}"
    },
    wheelTerms: []
};
</script>
<script src="{{ asset('js/tnose.js') }}"></script>
@endif

</body>

</html>
