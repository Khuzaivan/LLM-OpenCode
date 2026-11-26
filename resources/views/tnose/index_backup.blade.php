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
            <p class="tn-sub">Terdeteksi dari pola sensor</p>
            <div class="tn-wheel-chips" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(100px,1fr));gap:8px;margin-top:12px">
                @foreach ($wheelTerms as $term)
                    <span class="tn-chip tn-chip-{{ $term['category'] }}">{{ $term['term'] }} <span class="tn-mono" style="font-size:0.65rem;color:var(--tn-muted)">({$term['sensors']})</span></span>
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
