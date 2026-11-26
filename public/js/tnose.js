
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

    function extractNarrative(narration) {
        if (typeof narration === 'string') return narration;
        if (!narration || typeof narration !== 'object') return '';
        for (const key of ['narrative', 'reply', 'text', 'catatan']) {
            if (typeof narration[key] === 'string' && narration[key].trim()) {
                return narration[key];
            }
        }
        return '';
    }

    function renderNarrativeText(message) {
        // Trim setiap paragraf supaya whitespace dari template/LLM
        // tidak membuat baris pertama tampak menjorok ke kanan.
        const paragraphs = String(message || '')
            .replace(/\r\n?/g, '\n')
            .trim()
            .split(/\n\s*\n/)
            .map(part => part.trim().replace(/\n\s*/g, ' '))
            .filter(Boolean);

        if (!paragraphs.length) {
            return '<p>Format narasi belum tersedia.</p>';
        }

        return paragraphs.map(paragraph =>
            `<p class="tn-narrative-paragraph">${esc(paragraph)}</p>`
        ).join('');
    }

    function renderReferences(narration, message) {
        const rag = narration && typeof narration === 'object' ? narration.rag : null;
        if (!rag) {
            return `
                <div class="tn-rag-empty">
                    Metadata referensi RAG belum tersedia pada respons ini.
                </div>
            `;
        }

        const refs = Array.isArray(rag.references) ? rag.references : [];
        const isOk = rag.status === 'ok';
        const citedIds = new Set();
        for (const match of String(message).matchAll(/\[R(\d+)\]/gi)) {
            citedIds.add(Number(match[1]));
        }

        const statusText = isOk ? 'Retrieval berhasil' :
            (rag.status === 'unavailable' ? 'Retrieval tidak tersedia' :
                'Retrieval belum berhasil');

        let html = `
            <section class="tn-rag-section" aria-label="Referensi dari RAG">
                <div class="tn-rag-header">
                    <h3>Referensi RAG</h3>
                    <span class="tn-rag-status ${isOk ? 'tn-rag-ok' : 'tn-rag-warning'}">
                        ${esc(statusText)} · ${refs.length} sumber
                    </span>
                </div>
                <p class="tn-rag-help">
                    Nomor [R1], [R2], dst. mengikuti urutan dokumen yang
                    diberikan ke LLM. Skor similarity adalah kedekatan teks,
                    bukan tingkat kebenaran ilmiah.
                </p>
        `;

        if (!refs.length) {
            html += '<p class="tn-rag-empty">Tidak ada referensi yang dapat ditampilkan.</p>';
        } else {
            refs.forEach((ref, i) => {
                const numberId = i + 1;
                const cited = citedIds.has(numberId);
                const rawScore = Number(ref.score);
                const scoreText = Number.isFinite(rawScore) ? rawScore.toFixed(3) : '-';
                const rawContent = typeof ref.chunk_content === 'string'
                    ? ref.chunk_content.trim() : '';
                const excerpt = rawContent.length > 850
                    ? `${rawContent.slice(0, 850)}…` : rawContent;
                const sourceName = ref.document_name || 'Dokumen tanpa nama';
                const index = ref.chunk_index ?? '-';

                html += `
                    <details class="tn-rag-item" ${cited ? 'open' : ''}>
                        <summary class="tn-rag-summary">
                            <span class="tn-rag-ref">R${numberId}</span>
                            <span class="tn-rag-source">
                                <strong>${esc(sourceName)}</strong>
                                <small>${esc(ref.topic || 'Topik tidak tersedia')}</small>
                            </span>
                            <span class="tn-rag-tag ${cited ? 'tn-rag-cited' : ''}">
                                ${cited ? 'Dikutip LLM' : 'Hasil retrieval'}
                            </span>
                        </summary>
                        <div class="tn-rag-detail">
                            <div>Chunk ${esc(index)} · Similarity ${esc(scoreText)}</div>
                            <p>${esc(excerpt || 'Cuplikan tidak tersedia.')}</p>
                        </div>
                    </details>
                `;
            });
        }

        if (Array.isArray(rag.warnings) && rag.warnings.length) {
            html += `<p class="tn-rag-empty">Catatan: ${esc(rag.warnings.join('; '))}</p>`;
        }
        return html + '</section>';
    }

    function renderNarration(narration) {
        if (!narration) {
            return `
                <div class="tn-card">
                    <h2>Penjelasan LLM</h2>
                    <p class="tn-sub">Narasi belum tersedia.</p>
                </div>
            `;
        }

        const message = extractNarrative(narration);
        const isObject = typeof narration === 'object' && narration !== null;
        const source = isObject && narration.source === 'opencode' ? 'OpenCode' : 'Narasi cadangan';
        const provider = isObject && narration.provider ? narration.provider : null;
        const model = isObject && narration.model ? narration.model : null;
        const agent = isObject && narration.agent ? narration.agent : null;
        const meta = [provider && `Provider: ${provider}`, model && `Model: ${model}`,
            agent && `Agent: ${agent}`].filter(Boolean);

        return `
            <div class="tn-card">
                <h2>Penjelasan LLM</h2>
                <p class="tn-sub">Interpretasi prediksi berdasarkan SHAP dan referensi yang tersedia.</p>
                <div class="tn-narrative-meta">
                    <span class="tn-rag-status ${source === 'OpenCode' ? 'tn-rag-ok' : 'tn-rag-warning'}">
                        ${esc(source)}
                    </span>
                    ${meta.map(item => `<span class="tn-narrative-chip">${esc(item)}</span>`).join('')}
                </div>
                <div class="tn-narrative-body">${renderNarrativeText(message)}</div>
                <div class="tn-note tn-note-info">
                    Identifikasi aroma spesifik memerlukan bukti tambahan,
                    seperti hasil panelis atau analisis senyawa volatil.
                </div>
                ${renderReferences(narration, message)}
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

    let latestRequest = 0;

    async function analyze(sampleId) {
        const requestId = ++latestRequest;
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
            if (requestId !== latestRequest) return;

            if (!response.ok || payload.status !== 'success') {
                throw new Error(
                    payload.reply || 'Analisis gagal.'
                );
            }

            render(payload);

        } catch (error) {
            if (requestId !== latestRequest) return;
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
