
/* T-Nose XAI - Random Forest + SHAP */
(function () {
    'use strict';

    const result = document.getElementById('result');
    if (!result) return;

    function esc(value) {
        return String(value ?? '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    function number(value, digits = 4) {
        const n = Number(value);
        return Number.isFinite(n) ? n.toFixed(digits) : '-';
    }

    function percent(value) {
        return number(Number(value) * 100, 2) + '%';
    }

    function kv(label, value) {
        return `
            <div class="tn-kv-item">
                <div class="tn-kv-val">${esc(value)}</div>
                <div class="tn-kv-key">${esc(label)}</div>
            </div>
        `;
    }

    function renderPrediction(ex) {
        const p = ex.prediction || {};
        const probs = p.class_probabilities || {};

        let html = `
            <div class="tn-card">
                <h2>Hasil Prediksi — ${esc(ex.sample_id)}</h2>
                <p class="tn-sub">
                    Prediksi kategori teh menggunakan Random Forest
                </p>

                <div class="tn-kv">
                    ${kv('Kategori Prediksi', p.predicted_category || '-')}
                    ${kv('Probabilitas Model',
                        percent(p.aggregated_probability))}
                    ${kv('Jumlah Pembacaan',
                        ex.number_of_readings ?? '-')}
                    ${kv('Kategori Aktual',
                        p.actual_category ?? 'Tidak tersedia')}
                </div>

                <h3>Probabilitas Setiap Kategori</h3>
                <table class="tn-table">
                    <thead>
                        <tr>
                            <th>Kategori</th>
                            <th>Probabilitas</th>
                        </tr>
                    </thead>
                    <tbody>
        `;

        Object.entries(probs).forEach(([category, probability]) => {
            html += `
                <tr>
                    <td>${esc(category)}</td>
                    <td>${percent(probability)}</td>
                </tr>
            `;
        });

        html += `
                    </tbody>
                </table>

                <div class="tn-note tn-note-info">
                    Probabilitas merupakan keluaran model,
                    bukan jaminan ketepatan prediksi.
                </div>
            </div>
        `;

        return html;
    }

    function renderSHAP(ex) {
        const xai = ex.explainability || {};
        const sensors = xai.sensors || [];

        if (!sensors.length) {
            return `
                <div class="tn-card">
                    <h2>Penjelasan SHAP</h2>
                    <p>Data SHAP belum tersedia.</p>
                </div>
            `;
        }

        const max = Math.max(
            ...sensors.map(s => Math.abs(Number(s.shap_value) || 0)),
            0.000001
        );

        let rows = '';

        sensors.forEach(sensor => {
            const value = Number(sensor.shap_value) || 0;
            const width = Math.abs(value) / max * 100;
            const positive = value >= 0;

            rows += `
                <tr>
                    <td class="tn-mono">
                        ${esc(sensor.sensor)}
                    </td>
                    <td class="tn-mono">
                        ${number(sensor.mean_sensor_value, 2)}
                    </td>
                    <td class="tn-mono ${positive ? 'tn-pos' : 'tn-neg'}">
                        ${positive ? '+' : ''}${number(value, 5)}
                    </td>
                    <td style="width:30%">
                        <div class="tn-bar-track">
                            <div class="${positive ? 'tn-bar' : 'tn-bar neg'}"
                                 style="width:${width}%">
                            </div>
                        </div>
                    </td>
                    <td>${esc(sensor.direction)}</td>
                </tr>
            `;
        });

        return `
            <div class="tn-card">
                <h2>Explainable AI — SHAP</h2>
                <p class="tn-sub">
                    Kontribusi sensor terhadap prediksi kategori
                    ${esc(xai.explained_class)}.
                </p>

                <div class="tn-kv">
                    ${kv('Metode', xai.method || 'SHAP')}
                    ${kv('Base Value', number(xai.base_value, 6))}
                    ${kv('Probabilitas Rekonstruksi',
                        percent(xai.reconstructed_probability))}
                    ${kv('Validasi Additivity',
                        xai.additivity_valid === true ? 'Valid' : 'Perlu diperiksa')}
                </div>

                <h3>Kontribusi Sensor</h3>

                <table class="tn-table">
                    <thead>
                        <tr>
                            <th>Sensor</th>
                            <th>Rata-rata Nilai</th>
                            <th>SHAP</th>
                            <th>Relatif</th>
                            <th>Arah</th>
                        </tr>
                    </thead>
                    <tbody>${rows}</tbody>
                </table>

                <div class="tn-note tn-note-info">
                    Nilai SHAP positif mendukung probabilitas
                    kategori yang dijelaskan. Nilai negatif
                    menguranginya. Kontribusi SHAP bukan
                    konsentrasi senyawa atau intensitas aroma.
                </div>
            </div>
        `;
    }

    function renderNarration(narration) {
        if (!narration) {
            return `
                <div class="tn-card">
                    <h2>Penjelasan LLM</h2>
                    <p class="tn-sub">
                        Narasi belum tersedia.
                    </p>
                </div>
            `;
        }

        // Menampilkan narasi hanya jika formatnya dikenali.
        let message = '';

        if (typeof narration === 'string') {
            message = narration;
        } else if (typeof narration.reply === 'string') {
            message = narration.reply;
        } else if (typeof narration.narrative === 'string') {
            message = narration.narrative;
        } else if (typeof narration.text === 'string') {
            message = narration.text;
        } else if (typeof narration.catatan === 'string') {
            message = narration.catatan;
        }

        return `
            <div class="tn-card">
                <h2>Penjelasan LLM</h2>
                <p class="tn-sub">
                    Interpretasi hasil analisis berdasarkan
                    informasi yang tersedia.
                </p>
                <p style="white-space:pre-wrap">
                    ${esc(message || 'Format narasi belum disesuaikan.')}
                </p>
                <div class="tn-note tn-note-info">
                    Identifikasi aroma spesifik memerlukan
                    bukti tambahan, seperti hasil panelis
                    atau analisis senyawa volatil.
                </div>
            </div>
        `;
    }

    function render(payload) {
        const ex = payload.explanation || {};

        result.innerHTML =
            renderPrediction(ex) +
            renderSHAP(ex) +
            renderNarration(payload.narration);
    }

    async function analyze(sampleId) {
        result.innerHTML = `
            <div class="tn-card">
                <div class="tn-empty">
                    <span class="tn-spinner"></span>
                    Menganalisis sampel ${esc(sampleId)}...
                </div>
            </div>
        `;

        try {
            const response = await fetch(TNOSE.analyzeUrl, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Accept': 'application/json',
                    'X-CSRF-TOKEN': TNOSE.csrf
                },
                body: JSON.stringify({
                    sample_id: sampleId,
                    top: 10
                })
            });

            const payload = await response.json();

            if (!response.ok || payload.status !== 'success') {
                throw new Error(
                    payload.reply || 'Analisis gagal.'
                );
            }

            render(payload);

        } catch (error) {
            result.innerHTML = `
                <div class="tn-card">
                    <h2>Analisis Gagal</h2>
                    <p class="tn-sub">
                        ${esc(error.message)}
                    </p>
                </div>
            `;
            console.error('T-Nose error:', error);
        }
    }

    document.addEventListener('DOMContentLoaded', () => {
        const samples = document.querySelectorAll('.tn-sample');

        samples.forEach(element => {
            element.addEventListener('click', () => {
                samples.forEach(item =>
                    item.classList.remove('active')
                );

                element.classList.add('active');
                analyze(element.dataset.sample);
            });
        });

        if (samples.length) {
            samples[0].classList.add('active');
            analyze(samples[0].dataset.sample);
        }
    });
})();
