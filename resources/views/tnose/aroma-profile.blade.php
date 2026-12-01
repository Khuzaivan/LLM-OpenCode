<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="csrf-token" content="{{ csrf_token() }}">
  <title>Profil Kandidat Aroma | T-Nose</title>
  <style>
    :root{color-scheme:dark;--bg:#080f1c;--panel:#121e30;--panel2:#0d1829;--edge:#2a3b50;--text:#ecf3fb;--muted:#9db0c8;--mint:#89e1bd;--violet:#afbbff;--amber:#f3d58e;--red:#ffabb0}
    *{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:radial-gradient(ellipse 75% 28% at 48% -8%,#17344a 0%,transparent 80%),var(--bg);color:var(--text);font:15px/1.6 Inter,system-ui,-apple-system,'Segoe UI',sans-serif}
    button,select{font:inherit}button{cursor:pointer}button:disabled{cursor:not-allowed;opacity:.55}a{color:var(--mint);text-decoration:none}a:hover{text-decoration:underline}
    .wrap{max-width:1120px;margin:auto;padding:31px 20px 76px}.top{display:flex;align-items:start;justify-content:space-between;gap:18px;flex-wrap:wrap;margin-bottom:24px}.eyebrow{color:var(--mint);font-size:11px;font-weight:800;letter-spacing:2px;text-transform:uppercase}.top h1{margin:8px 0 3px;line-height:1.2;letter-spacing:-.8px;font-size:clamp(27px,4vw,41px)}.sub{margin:8px 0 0;color:var(--muted)}.nav{display:flex;gap:10px;flex-wrap:wrap}.nav a{border:1px solid var(--edge);border-radius:10px;padding:8px 13px;color:var(--text);background:var(--panel)}
    .panel{background:var(--panel);border:1px solid var(--edge);border-radius:18px;padding:22px;box-shadow:0 12px 32px rgba(0,0,0,.1)}.panel + .panel{margin-top:16px}.section{margin-top:21px}.section-head{display:flex;align-items:center;gap:10px;justify-content:space-between;flex-wrap:wrap;margin:0 0 12px}.section-head h2{font-size:17px;margin:0;letter-spacing:-.2px}.section-hint{font-size:12px;color:var(--muted)}
    .form-row{display:grid;grid-template-columns:minmax(0,1fr) 190px auto;gap:12px;align-items:end}.field label{font-size:12px;display:block;color:var(--muted);margin:0 0 6px}select{width:100%;min-height:45px;border:1px solid #40536c;border-radius:10px;padding:0 11px;background:#0c1728;color:var(--text)}select:focus-visible,button:focus-visible,a:focus-visible,summary:focus-visible{outline:2px solid var(--mint);outline-offset:3px}.primary{background:var(--mint);border:0;color:#0b1b1b;padding:0 19px;min-height:45px;border-radius:10px;font-weight:800}.ai-button{background:var(--violet);border:0;color:#0d1534;font-weight:800;min-height:43px;padding:0 20px;border-radius:10px}.small{font-size:12px;color:var(--muted)}.status{min-height:20px;margin:10px 0 0;font-size:12px;color:var(--muted)}.status.error{color:var(--red)}.hidden{display:none!important}
    .hero{position:relative;overflow:hidden;background:linear-gradient(125deg,#172d3b 0%,#131f37 60%,#1c2440 100%);border:1px solid #355064;border-radius:20px;padding:26px;margin-top:18px}.hero:after{content:'';pointer-events:none;position:absolute;width:280px;height:280px;border:1px solid rgba(137,225,189,.14);border-radius:50%;right:-90px;top:-155px;box-shadow:0 0 0 42px rgba(137,225,189,.03),0 0 0 86px rgba(137,225,189,.025)}.hero-top{display:flex;align-items:center;gap:10px;flex-wrap:wrap;position:relative;z-index:1}.sample-id{font-size:12px;color:var(--muted)}.chip{display:inline-flex;align-items:center;gap:6px;border:1px solid #48635e;background:#173329;border-radius:999px;color:#c4f5de;font-weight:700;padding:4px 10px;font-size:11px}.chip.neutral{border-color:#536078;background:#263044;color:#d8e1ff}.hero-content{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(250px,.7fr);align-items:center;gap:20px;margin-top:19px;position:relative;z-index:1}.mini-label{color:var(--muted);font-size:12px}.aroma-name{font-size:clamp(33px,5.3vw,60px);line-height:1.05;letter-spacing:-1.5px;margin:7px 0 12px;overflow-wrap:anywhere}.aroma-category{font-size:15px;color:#bfe8da}.hero-note{max-width:560px;color:var(--muted);margin:11px 0 0;font-size:13px}.hero-metric{background:rgba(3,11,23,.5);border:1px solid rgba(137,225,189,.13);border-radius:16px;padding:19px}.hero-percent{font-size:44px;letter-spacing:-1px;font-weight:850;line-height:1.15}.hero-metric .small{margin-top:6px}
    .stat-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:13px;margin-top:14px}.stat{border-radius:15px;padding:17px;background:var(--panel2);border:1px solid var(--edge)}.stat .value{font-weight:800;font-size:24px;letter-spacing:-.4px;margin-top:6px;line-height:1.25;overflow-wrap:anywhere}.stat .detail{margin-top:4px;font-size:12px;color:var(--muted)}.disclaimer{border-left:3px solid #d9b35d;padding:11px 14px;background:#302a1d;color:#f5dfaa;border-radius:7px;margin:16px 0 0;font-size:12px}
    .two-col{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.two-col .panel{margin:0}.barrow{margin:0 0 17px}.barrow:last-child{margin-bottom:0}.barheader{display:flex;gap:12px;justify-content:space-between;align-items:baseline;font-size:13px}.barheader span{overflow-wrap:anywhere}.barheader strong{white-space:nowrap;font-size:12px;font-variant-numeric:tabular-nums}.track{height:9px;background:#26374c;border-radius:999px;overflow:hidden;margin-top:8px}.fill{height:100%;background:var(--mint);border-radius:999px;transition:width .25s ease}.barrow.leader .barheader span{color:var(--mint);font-weight:750}.barrow.leader .track{background:#294a48}.barrow.leader .fill{background:#a1f0c5}.taglist{display:flex;flex-wrap:wrap;gap:8px}.tag{display:inline-flex;border:1px solid #4a6179;border-radius:999px;padding:6px 11px;font-size:12px;background:#17263b;font-weight:700}.empty{color:var(--muted);font-size:13px}.fine-print{font-size:12px;color:var(--muted);line-height:1.65;margin:12px 0 0}.explain-text{line-height:1.75;margin:0}.limitations{margin:13px 0 0;padding:0 0 0 18px;color:var(--muted);font-size:13px}.limitations li{margin:7px 0}
    .ai-head{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}.ai-head p{margin:5px 0 0}.ai-actions{display:flex;gap:13px;flex-wrap:wrap;align-items:center;margin-top:16px}.ai-narrative{margin-top:18px;line-height:1.7;overflow-wrap:anywhere}.ai-narrative p{margin:0 0 12px}.ai-narrative strong{color:#fff}.ai-heading{color:var(--mint);font-weight:800;margin:20px 0 6px!important}.ref-wrap{margin-top:19px;padding-top:18px;border-top:1px solid var(--edge)}.ref-wrap h3{font-size:14px;margin:0 0 4px}.ref-list{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin-top:13px}.ref{background:var(--panel2);border:1px solid var(--edge);border-radius:12px;padding:13px}.ref-title{font-weight:750;font-size:12px;overflow-wrap:anywhere}.ref-meta{font-size:11px;color:var(--muted);margin-top:5px}.ref-badge{font-size:10px;color:var(--mint);margin-bottom:5px;font-weight:700;letter-spacing:.6px}.foot{margin:24px 0 0;text-align:center;font-size:12px;color:var(--muted)}
    @media(max-width:760px){.wrap{padding:20px 13px 56px}.panel{padding:17px}.form-row,.hero-content,.two-col{grid-template-columns:1fr}.form-row .primary{width:100%}.hero{padding:19px}.stat-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.ref-list{grid-template-columns:1fr}}@media(max-width:420px){.stat-grid{grid-template-columns:1fr}.aroma-name{font-size:37px}.hero-percent{font-size:37px}}@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}.fill{transition:none}}
  </style>
</head>
<body>
<main class="wrap">
  <header class="top">
    <div><div class="eyebrow">T-Nose · Explainable AI</div><h1>Profil Kandidat Aroma Teh</h1><p class="sub">Sensor E-Nose → Random Forest → SHAP → Tea Aroma Wheel</p></div>
    <nav class="nav" aria-label="Navigasi"><a href="{{ url('/teh') }}">Analisis T-Nose</a><a href="{{ url('/') }}">Chat utama</a></nav>
  </header>

  <section class="panel" aria-label="Pilih sampel"><div class="section-head"><h2>Mulai analisis</h2><span class="section-hint">Pilih sampel dan jumlah pembacaan</span></div>
    <div class="form-row">
      <div class="field"><label for="code">Kode teh</label><select id="code"><option value="">Memuat daftar sampel...</option></select></div>
      <div class="field"><label for="count">Jumlah pembacaan</label><select id="count"><option value="60">60 — Semua data</option><option value="10">10 — Uji cepat</option><option value="5">5 — Uji cepat</option></select></div>
      <button type="button" id="analyze" class="primary" disabled>Analisis aroma</button>
    </div><p class="status" id="notice" role="status" aria-live="polite">Menghubungkan ke layanan data...</p>
  </section>

  <section id="output" class="hidden" aria-label="Hasil analisis">
    <div class="hero" id="hero">
      <div class="hero-top"><span class="eyebrow">Hasil analisis sistem</span><span id="validity" class="chip neutral">KANDIDAT BELUM TERVERIFIKASI</span><span id="sample-id" class="sample-id"></span></div>
      <div class="hero-content"><div><div class="mini-label">Kandidat deskriptor aroma</div><h2 class="aroma-name" id="aroma-name">—</h2><div class="aroma-category">Kategori: <strong id="main-category">—</strong></div><p id="hero-note" class="hero-note"></p></div>
        <div class="hero-metric"><div class="mini-label">Frekuensi kandidat kategori teratas</div><div class="hero-percent" id="frequency">—</div><div id="frequency-count" class="small"></div><div class="small">Frekuensi aturan heuristik, bukan probabilitas aroma</div></div>
      </div>
      <p id="disclaimer" class="disclaimer"></p>
    </div>

    <div class="stat-grid">
      <div class="stat"><div class="mini-label">Kode teh</div><div class="value" id="heading">—</div><div class="detail">Sampel yang dianalisis</div></div>
      <div class="stat"><div class="mini-label">Pembacaan berhasil</div><div class="value" id="success">—</div><div class="detail">Dari data yang diproses</div></div>
      <div class="stat"><div class="mini-label">Voting Random Forest utama</div><div class="value" id="rf-leader">—</div><div class="detail" id="rf-leader-note">Prediksi kelas A–F, bukan aroma</div></div>
    </div>

    <div class="section"><div class="section-head"><h2>Rincian hasil perhitungan</h2><span class="section-hint">Data FastAPI · bukan referensi RAG</span></div>
      <div class="two-col"><div class="panel"><div class="section-head"><h2>Distribusi kandidat aroma</h2></div><div id="distribution"></div></div>
        <div class="panel"><div class="section-head"><h2>Sensor dominan</h2><span class="section-hint">Sering masuk top-3 SHAP+</span></div><div id="sensors"></div><p class="fine-print">Frekuensi kontribusi fitur terhadap prediksi Random Forest; bukan bukti sensor mendeteksi aroma tertentu.</p></div></div>
      <div class="two-col" style="margin-top:14px"><div class="panel"><div class="section-head"><h2>Deskriptor kandidat</h2></div><div id="descriptors" class="taglist"></div><p class="fine-print">Deskriptor dalam kategori kandidat teratas menurut pemetaan eksploratif.</p></div>
        <div class="panel"><div class="section-head"><h2>Voting Random Forest</h2></div><div id="rf"></div><p class="fine-print">Kelas yang diprediksi model, bukan kategori aroma Tea Aroma Wheel.</p></div></div>
    </div>

    <section class="section panel" aria-labelledby="summary-title"><div class="section-head"><h2 id="summary-title">Ringkasan interpretasi</h2><span class="section-hint">Otomatis dari hasil analisis</span></div><p class="explain-text" id="explanation"></p><ul class="limitations" id="limitations"></ul></section>

    <section class="section panel" aria-labelledby="ai-title"><div class="ai-head"><div><div class="eyebrow">Penjelasan AI + Knowledge Base</div><h2 id="ai-title" style="margin:7px 0 0;font-size:20px">Penjelasan dengan OpenCode AI</h2><p class="small">AI menguraikan hasil yang dihitung FastAPI dan dapat memakai referensi RAG. Referensi tidak memvalidasi aroma sampel.</p></div><span class="chip neutral">AI INTERPRETATION</span></div>
      <div class="ai-actions"><button type="button" id="ask-ai" class="ai-button" disabled>Jelaskan dengan AI</button><span class="small" id="ai-status" role="status" aria-live="polite">Jalankan analisis aroma terlebih dahulu.</span></div>
      <div id="ai-answer" class="ai-narrative hidden"></div>
      <div id="ai-references" class="ref-wrap hidden"><h3>Sumber Knowledge Base yang ditemukan</h3><div class="small">Daftar sumber yang ditemukan RAG. Hanya sitasi [R...] dalam narasi yang menunjukkan rujukan AI; cocokkan klaim dengan isi sumber.</div><div id="ai-reference-list" class="ref-list"></div></div>
      <p id="ai-warning" class="disclaimer hidden"></p>
    </section>
  </section>
  <footer class="foot">Hasil aroma merupakan kandidat berbasis pemetaan SHAP–taxonomy eksploratif; bukan hasil identifikasi kimia, GC-MS, atau verifikasi sensori.</footer>
</main>
<script>
(() => {
  'use strict';
  const el = id => document.getElementById(id);
  const code = el('code'), run = el('analyze'), notice = el('notice'), askAi = el('ask-ai');
  const urls = { codes: @json(route('teh.aroma.codes')), profile: @json(route('teh.aroma.profile')), narrative: @json(route('teh.aroma.narrative')) };
  let lastProfile = null;
  const node = (tag,text,cls) => {const n=document.createElement(tag);if(text!==undefined)n.textContent=String(text);if(cls)n.className=cls;return n};
  const nfmt = n => Number(n||0).toLocaleString('id-ID');
  const pct = (n,total) => total > 0 ? (100 * Number(n||0) / total).toLocaleString('id-ID',{maximumFractionDigits:1})+'%' : '0%';
  const counts = obj => Object.entries(obj||{}).map(([k,v])=>[k,Number(v)||0]).sort((a,b)=>b[1]-a[1] || a[0].localeCompare(b[0]));
  function drawBars(id, items,total){
    const root=el(id);root.replaceChildren();
    if(!items.length){root.append(node('p','Tidak ada data tersedia.','empty'));return;}
    const top=items[0][1];const tie=items.filter(x=>x[1]===top).length>1;
    items.forEach(([name,num],i)=>{
      const item=node('div',undefined,'barrow'+(i===0&&!tie?' leader':''));
      const header=node('div',undefined,'barheader');header.append(node('span',name),node('strong',`${nfmt(num)}/${nfmt(total)} (${pct(num,total)})`));item.append(header);
      const track=node('div',undefined,'track'),fill=node('div',undefined,'fill');
      fill.style.width=(total>0?Math.max(0,Math.min(100,100*num/total)):0)+'%';track.append(fill);item.append(track);root.append(item);
    });
  }
  function appendInline(parent,line){
    String(line).split(/(\*\*[^*]+\*\*)/g).forEach(part=>{
      if(part.startsWith('**')&&part.endsWith('**')&&part.length>4)parent.append(node('strong',part.slice(2,-2)));
      else if(part)parent.append(document.createTextNode(part));
    });
  }
  function renderNarrative(value){
    const root=el('ai-answer');root.replaceChildren();
    String(value).replace(/\r\n?/g,'\n').split(/\n+/).forEach(raw=>{
      const line=raw.trim();if(!line)return;
      const isHeader=/^(?:\*\*)?(Hasil|Alasan sensor|Dasar referensi|Keterbatasan)(?:\*\*)?\s*[:—-]?$/i.test(line);
      const p=node('p',undefined,isHeader?'ai-heading':'');appendInline(p,line);root.append(p);
    });root.classList.remove('hidden');
  }
  function renderReferences(rag){
    const root=el('ai-references'),list=el('ai-reference-list');list.replaceChildren();root.classList.add('hidden');
    const refs=Array.isArray(rag?.references)?rag.references:[];
    if(!refs.length)return;
    refs.forEach((r,i)=>{
      const card=node('div',undefined,'ref');const topic=String(r.topic||'');const doc=String(r.document_name||'Dokumen');
      const type=/wheel|taxonomy/i.test(doc+' '+topic)?'TAXONOMY':/MQ|sensor/i.test(doc+' '+topic)?'SENSOR':'DATASET / REFERENSI';
      card.append(node('div',type,'ref-badge'));
      card.append(node('div',`[${r.ref||'R'+(i+1)}] ${doc}`,'ref-title'));
      card.append(node('div',`Topik: ${topic||'-'} · Chunk: ${r.chunk_index??'-'}`,'ref-meta'));
      list.append(card);
    });root.classList.remove('hidden');
  }
  async function fetchJSON(url,options={}){
    const res=await fetch(url,{credentials:'same-origin',headers:{'Accept':'application/json',...(options.headers||{})},...options});
    const data=await res.json().catch(()=>({message:'Respons server bukan JSON'}));
    if(!res.ok)throw new Error(data.message||data.detail||`Server HTTP ${res.status}`);return data;
  }
  function resetAi(){lastProfile=null;askAi.disabled=true;el('ai-answer').classList.add('hidden');el('ai-answer').replaceChildren();el('ai-references').classList.add('hidden');el('ai-reference-list').replaceChildren();el('ai-warning').classList.add('hidden');el('ai-status').textContent='Jalankan analisis aroma terlebih dahulu.';}
  async function load(){
    try{
      const data=await fetchJSON(urls.codes);code.replaceChildren();
      (data.codes||[]).forEach(item=>{const opt=node('option',`${item.code} (${item.readings} pembacaan)`);opt.value=item.code;code.append(opt);});
      if(!code.options.length)throw new Error('Tidak ada sampel tersedia.');
      const preferred=[...code.options].find(x=>x.value==='GM 646');if(preferred)code.value='GM 646';
      run.disabled=false;notice.textContent=`${data.total_codes||code.options.length} kode teh tersedia. Pilih sampel untuk dianalisis.`;
    }catch(err){code.replaceChildren(node('option','Gagal memuat sampel'));notice.textContent='Gagal: '+err.message;notice.classList.add('error');}
  }
  async function analyze(){
    if(!code.value)return;
    const selectedCode=code.value,selectedCount=Number(el('count').value);
    run.disabled=true;resetAi();el('output').classList.add('hidden');notice.classList.remove('error');notice.textContent='Menganalisis pembacaan sensor...';
    try{
      const url=new URL(urls.profile,window.location.origin);url.searchParams.set('code',selectedCode);url.searchParams.set('per_code',String(selectedCount));
      const data=await fetchJSON(url.toString());
      const success=Number(data.berhasil)||0;const freq=Number(data.frekuensi_top1)||0;const d=Array.isArray(data.deskriptor_utama_sekategori)?data.deskriptor_utama_sekategori:[];
      const categories=counts(data.distribusi_kandidat),vote=counts(data.prediksi_rf_counts);
      const catTop=categories[0]?.[1]||0;const tied=categories.filter(x=>x[1]===catTop).length>1;
      const descTop=d.length?Math.max(...d.map(x=>Number(x.jumlah)||0)):0;
      const descriptors=d.filter(x=>Number(x.jumlah)===descTop).map(x=>String(x.nama));
      const aromaName=!success?'BELUM ADA HASIL':tied?'TIDAK ADA KANDIDAT TUNGGAL':descriptors.length===1?descriptors[0]:descriptors.length>1?descriptors.join(' / '):'BELUM ADA DESKRIPTOR';
      el('heading').textContent=data.kode_teh||selectedCode;el('sample-id').textContent='Sampel: '+(data.kode_teh||selectedCode);
      el('aroma-name').textContent=aromaName;el('main-category').textContent=tied?'Beberapa kategori setara':(data.kategori_utama_agregat||'-');
      el('frequency').textContent=pct(freq,success);el('frequency-count').textContent=`${nfmt(freq)} dari ${nfmt(success)} pembacaan`;
      el('success').textContent=`${success}/${Number(data.jumlah_pembacaan)||selectedCount}`;
      el('validity').textContent=data.aroma_verified===true?'STATUS VERIFIKASI DILAPORKAN':'KANDIDAT BELUM TERVERIFIKASI';
      el('hero-note').textContent=tied?`Terdapat ${categories.filter(x=>x[1]===catTop).length} kategori dengan frekuensi tertinggi yang sama. Tidak ada satu kategori aroma yang unggul.`:freq*2<success?'Kandidat paling sering muncul, tetapi belum mewakili mayoritas pembacaan.':freq*2===success?'Kandidat muncul pada separuh pembacaan, bukan mayoritas.':'Kandidat paling sering muncul berdasarkan aturan SHAP–taxonomy eksploratif.';
      el('disclaimer').textContent=data.peringatan||'Hasil ini kandidat heuristik, bukan probabilitas aroma atau bukti identifikasi kimia.';
      el('rf-leader').textContent=vote.length?vote[0][0]:'—';el('rf-leader-note').textContent=vote.length?`${vote[0][1]}/${success} pembacaan (${pct(vote[0][1],success)}) · kelas prediksi`:'Tidak ada voting RF';
      drawBars('distribution',categories,success);drawBars('sensors',(data.sensor_sering_dominan||[]).map(x=>[String(x.sensor),Number(x.jumlah_top3)||0]),success);
      const ds=el('descriptors');ds.replaceChildren();d.forEach(x=>ds.append(node('span',`${x.nama} (${x.jumlah})`,'tag')));if(!d.length)ds.append(node('span','Belum ada kandidat deskriptor.','empty'));
      drawBars('rf',vote,success);el('explanation').textContent=data.penjelasan||'Tidak ada penjelasan perhitungan.';
      const lim=el('limitations');lim.replaceChildren();(data.limitations||[]).forEach(s=>lim.append(node('li',s)));
      lastProfile={code:data.kode_teh||selectedCode,per_code:selectedCount};askAi.disabled=false;el('ai-status').textContent='Hasil tersedia. Klik untuk meminta penjelasan AI.';
      el('output').classList.remove('hidden');notice.textContent='Analisis selesai.';
    }catch(err){notice.textContent='Gagal: '+err.message;notice.classList.add('error');}
    finally{run.disabled=false;}
  }
  async function explainWithAI(){
    if(!lastProfile)return;
    askAi.disabled=true;askAi.textContent='Sedang menjelaskan...';el('ai-status').textContent='Menghubungi OpenCode dan mengambil referensi RAG...';
    el('ai-answer').classList.add('hidden');el('ai-answer').replaceChildren();el('ai-references').classList.add('hidden');el('ai-reference-list').replaceChildren();el('ai-warning').classList.add('hidden');
    try{
      const data=await fetchJSON(urls.narrative,{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-TOKEN':document.querySelector('meta[name="csrf-token"]').content},body:JSON.stringify(lastProfile)});
      const narrative=String(data.narrative||'').trim();if(!narrative)throw new Error('Narasi AI kosong.');
      renderNarrative(narrative);renderReferences(data.rag);
      if(data.source==='fallback'||data.warning){el('ai-warning').textContent=data.warning||'Penjelasan cadangan ditampilkan.';el('ai-warning').classList.remove('hidden');}
      el('ai-status').textContent=data.source==='opencode'?'Penjelasan OpenCode berhasil.':'Penjelasan cadangan ditampilkan.';
    }catch(err){el('ai-status').textContent='Gagal: '+err.message;}
    finally{askAi.textContent='Jelaskan dengan AI';askAi.disabled=!lastProfile;}
  }
  function changed(){resetAi();el('output').classList.add('hidden');notice.textContent='Pilihan berubah. Klik Analisis aroma untuk menampilkan hasil baru.';}
  code.addEventListener('change',changed);el('count').addEventListener('change',changed);run.addEventListener('click',analyze);askAi.addEventListener('click',explainWithAI);load();
})();
</script>
</body>
</html>
