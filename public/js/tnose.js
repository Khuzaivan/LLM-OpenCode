/* T-Nose XAI - interaksi halaman /teh
   Vanilla JS, tanpa dependensi, mengikuti gaya proyek yang memakai asset() langsung. */

(function () {
    'use strict';

    var result = document.getElementById('result');
    var current = null;

    function esc(value) {
        return String(value === null || value === undefined ? '' : value)
            .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
    }

    function num(value) {
        var n = Number(value);
        return isNaN(n) ? '0.0000' : n.toFixed(4);
    }

    function post(url, body) {
        return fetch(url, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-CSRF-TOKEN': TNOSE.csrf },
            body: JSON.stringify(body || {})
        }).then(function (r) { return r.json(); });
    }

    /* ---------------------------- render parts ---------------------------- */

    function renderPrediction(pred) {
        var p = pred.prediction || {};
        var items = '';

        if (p.predicted_class !== undefined) {
            items += kv('Kelompok aroma', 'Klaster ' + p.predicted_class);
            items += kv('Probabilitas', num(p.value));
            var probs = p.probabilities || {};
            Object.keys(probs).forEach(function (k) {
                items += kv('P(klaster ' + k + ')', num(probs[k]));
            });
        } else {
            items += kv('Skor aroma', num(p.value));
            items += kv('Kategori', esc(p.band || '-'));
        }

        if (pred.cluster !== undefined && pred.cluster !== null) {
            items += kv('Cluster KMeans', String(pred.cluster));
        }
        items += kv('Mode model', esc(pred.mode || '-'));

        return '<div class="tn-kv">' + items + '</div>';
    }

    function kv(key, value) {
        return '<div class="tn-kv-item"><div class="tn-kv-val">' + value +
            '</div><div class="tn-kv-key">' + esc(key) + '</div></div>';
    }

    function renderBands(desc) {
        var rows = '';
        Object.keys(desc || {}).forEach(function (sensor) {
            var info = desc[sensor];
            var band = String(info.band || '').toLowerCase();
            var cls = band === 'tinggi' ? 'tn-band-high' : (band === 'rendah' ? 'tn-band-low' : 'tn-band-normal');
            rows += '<tr><td class="tn-mono">' + esc(sensor) + '</td>' +
                '<td class="tn-mono">' + esc(info.value) + '</td>' +
                '<td class="tn-mono">' + esc(info.z) + '</td>' +
                '<td><span class="tn-band ' + cls + '">' + esc(info.band) + '</span></td></tr>';
        });

        return '<table class="tn-table"><thead><tr><th>Sensor</th><th>Nilai</th><th>z-score</th><th>Zona</th></tr></thead>' +
            '<tbody>' + rows + '</tbody></table>';
    }

    function renderFeatures(features, withRule) {
        if (!features || !features.length) {
            return '<p class="tn-sub">Tidak ada data.</p>';
        }

        var max = 0;
        features.forEach(function (f) {
            max = Math.max(max, Math.abs(Number(f.contribution || f.importance || 0)));
        });
        max = max || 1;

        var rows = features.map(function (f) {
            var value = Number(f.contribution !== undefined ? f.contribution : f.importance);
            var cls = value >= 0 ? 'tn-pos' : 'tn-neg';
            var width = Math.round(Math.abs(value) / max * 100);
            var barCls = value >= 0 ? 'tn-bar' : 'tn-bar neg';
            return '<tr>' +
                '<td class="tn-mono">' + esc(f.sensor) + (withRule && f.rule ? '<div style="color:var(--tn-muted);font-size:0.65rem">' + esc(f.rule) + '</div>' : '') + '</td>' +
                '<td class="tn-mono ' + cls + '">' + (value >= 0 ? '+' : '') + num(value) + '</td>' +
                '<td style="width:35%"><div class="tn-bar-track"><div class="' + barCls + '" style="width:' + width + '%"></div></div></td>' +
                '<td style="color:var(--tn-muted);font-size:0.7rem">' + esc(f.direction || 'global') + '</td>' +
                '</tr>';
        });

        return '<table class="tn-table"><thead><tr><th>Sensor</th><th>Kontribusi</th><th>Relatif</th><th>Arah</th></tr></thead>' +
            '<tbody>' + rows.join('') + '</tbody></table>';
    }

    function renderNarration(narration) {
        if (!narration) { return ''; }

        var wheelTerms = '';
        var terms = narration.wheel_terms || narration.aroma_terms || [];
        if (terms && terms.length) {
            var categoryMap = {
                floral: 'tn-chip-teal',
                fruity: 'tn-chip-amber',
                green: 'tn-chip-green',
                woody: 'tn-chip-indigo',
                roasted: 'tn-chip-red',
                other: 'tn-chip-blue'
            };
            var chips = '';
            terms.forEach(function (t) {
                var cls = categoryMap[t.category] || 'tn-chip-blue';
                chips += '<span class="tn-chip ' + cls + '">' + esc(t.term) + '</span>';
            });
            wheelTerms = '<div style="margin-bottom:12px"><div class="tn-label">Term Aroma</div>' + chips + '</div>';
        }

        var aromas = '';
        (narration.aromas || []).forEach(function (a) {
            aromas += '<div class="tn-aroma"><span class="tn-aroma-name">' + esc(a.term) + '</span>' +
                '<span class="tn-aroma-sensors tn-mono">' + esc((a.sensors || []).join(', ') || 'tanpa sensor') + '</span></div>';
        });

        var validation = narration.validation || {};
        var badge = validation.valid
            ? '<span class="tn-pill tn-pill-good"><span class="tn-dot"></span>Terverifikasi sensor</span>'
            : '<span class="tn-pill tn-pill-warn"><span class="tn-dot"></span>Ada catatan</span>';

        var issues = '';
        if (validation.issues && validation.issues.length) {
            issues = '<div class="tn-note tn-note-warn" style="margin-top:10px"><strong>Catatan validasi:</strong><ul class="tn-limits">' +
                validation.issues.map(function (i) { return '<li>' + esc(i) + '</li>'; }).join('') + '</ul></div>';
        }

        return '<div style="display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:12px">' +
            wheelTerms +
            badge +
            '<span class="tn-mono" style="color:var(--tn-muted);font-size:0.68rem">sumber: ' +
            esc(narration.source === 'gemini' ? narration.model : 'aturan lokal') + '</span></div>' +
            (aromas || '<p class="tn-sub">Tidak ada aroma yang teridentifikasi.</p>') +
            (narration.catatan ? '<div class="tn-note tn-note-info" style="margin-top:8px">' + esc(narration.catatan) + '</div>' : '') +
            '<div style="margin-top:8px;font-size:0.75rem;color:var(--tn-muted)">Tingkat keyakinan: <strong>' +
            esc(narration.keyakinan || '-') + '</strong></div>' +
            (narration.proper ? '<div style="margin-top:6px;font-size:0.75rem;color:var(--tn-muted);font-style:italic">' + esc(narration.proper) + '</div>' : '') +
            issues;
    }

    function renderPlots(plots) {
        var out = '';
        Object.keys(plots || {}).forEach(function (key) {
            out += '<div style="margin-bottom:14px"><div class="tn-label">' + esc(key) + '</div>' +
                '<img class="tn-img" loading="lazy" alt="' + esc(key) + '" src="/storage/' + esc(plots[key]) + '"></div>';
        });
        return out;
    }

    function render(payload) {
        var ex = payload.explanation || {};
        var methods = ex.methods || {};
        var errors = ex.errors || {};

        var errorHtml = '';
        if (Object.keys(errors).length) {
            errorHtml = '<div class="tn-note tn-note-warn" style="margin-bottom:14px"><strong>Sebagian metode XAI gagal:</strong><ul class="tn-limits">' +
                Object.keys(errors).map(function (k) { return '<li>' + esc(k) + ': ' + esc(errors[k]) + '</li>'; }).join('') +
                '</ul></div>';
        }

        var html = '';

        html += '<div class="tn-card"><h2>Hasil Prediksi &mdash; ' + esc(ex.prediction.sample_id) + '</h2>' +
            '<p class="tn-sub">' + esc(ex.prediction.target || '') + '</p>' +
            renderPrediction(ex.prediction) + '</div>';

        html += '<div class="tn-card"><h2>Narasi Aroma (Gemini)</h2>' +
            '<p class="tn-sub">Deskripsi dibatasi leksikon aroma dan diverifikasi terhadap sensor pendukung.</p>' +
            renderNarration(payload.narration) + '</div>';

        html += '<div class="tn-card"><h2>Penjelasan XAI</h2>' +
            '<p class="tn-sub">Empat sudut pandang. Tab LIME adalah default karena paling mudah dipahami pengguna.</p>' +
            errorHtml +
            '<div class="tn-tabs">' +
            '<button class="tn-tab active" data-tab="lime">LIME</button>' +
            '<button class="tn-tab" data-tab="breakdown">Break Down</button>' +
            '<button class="tn-tab" data-tab="shap">SHAP</button>' +
            '<button class="tn-tab" data-tab="global_importance">Penting Global</button>' +
            '<button class="tn-tab" data-tab="sensors">Zona Sensor</button>' +
            '</div><div id="tab-body"></div></div>';

        html += '<div class="tn-card"><h2>Visualisasi</h2><p class="tn-sub">Radar sensor, dekomposisi, dan importance.</p>' +
            renderPlots(ex.plots) +
            '<div style="display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(300px,1fr))">' +
            '<div><div class="tn-label">Sebaran PCA</div><img class="tn-img" loading="lazy" src="' + TNOSE.plots.pca + '"></div>' +
            '<div><div class="tn-label">Profil klaster</div><img class="tn-img" loading="lazy" src="' + TNOSE.plots.profile + '"></div>' +
            '</div></div>';

        result.innerHTML = html;

        var body = document.getElementById('tab-body');
        function showTab(key) {
            if (key === 'sensors') { body.innerHTML = renderBands(ex.prediction.sensor_description); return; }
            var m = methods[key];
            if (!m) { body.innerHTML = '<p class="tn-sub">Metode tidak tersedia.</p>'; return; }
            body.innerHTML = '<p class="tn-sub">' + esc(m.explanation || '') + '</p>' +
                renderFeatures(m.features, key === 'lime');
        }
        showTab('lime');

        Array.prototype.forEach.call(result.querySelectorAll('.tn-tab'), function (btn) {
            btn.addEventListener('click', function () {
                Array.prototype.forEach.call(result.querySelectorAll('.tn-tab'), function (b) {
                    b.classList.remove('active');
                });
                btn.classList.add('active');
                showTab(btn.dataset.tab);
            });
        });
    }

    function analyze(sampleId) {
        current = sampleId;
        result.innerHTML = '<div class="tn-card"><div class="tn-empty"><span class="tn-spinner"></span>' +
            'Menghitung penjelasan XAI untuk ' + esc(sampleId) + '...</div></div>';

        post(TNOSE.analyzeUrl, { sample_id: sampleId, top: 8 })
            .then(function (payload) {
                if (payload.status !== 'success') {
                    result.innerHTML = '<div class="tn-card"><h2>Gagal</h2><p class="tn-sub">' +
                        esc(payload.reply || 'Kesalahan tidak diketahui') + '</p></div>';
                    return;
                }
                render(payload);
            })
            .catch(function (e) {
                result.innerHTML = '<div class="tn-card"><h2>Gagal menghubungi server</h2><p class="tn-sub">' +
                    esc(e.message) + '</p></div>';
            });
    }

    document.addEventListener('DOMContentLoaded', function () {
        var list = result && document.querySelectorAll('.tn-sample');
        if (!list || !list.length) { return; }

        Array.prototype.forEach.call(list, function (el) {
            el.addEventListener('click', function () {
                Array.prototype.forEach.call(list, function (b) { b.classList.remove('active'); });
                el.classList.add('active');
                analyze(el.dataset.sample);
            });
        });

        // Muat sampel pertama supaya halaman tidak kosong.
        list[0].classList.add('active');
        analyze(list[0].dataset.sample);
    });
})();
