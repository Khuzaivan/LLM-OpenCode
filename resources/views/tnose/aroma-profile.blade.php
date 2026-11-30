<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="csrf-token" content="{{ csrf_token() }}">
  <title>Profil Aroma E-Nose | T-Nose</title>
  <style>
    :root{color-scheme:dark;font-family:Inter,system-ui,-apple-system,Segoe UI,sans-serif;background:#0b1220;color:#f1f5f9}
    *{box-sizing:border-box}body{margin:0}main{max-width:1030px;margin:auto;padding:36px 18px 70px}
    .top{display:flex;justify-content:space-between;gap:18px;align-items:start;flex-wrap:wrap}
    h1{font-size:clamp(26px,4vw,40px);margin:4px 0}h2{font-size:19px;margin:0 0 16px}
    p{line-height:1.65}.sub,.small{color:#94a3b8}.small{font-size:13px}
    a{color:#a5e8c3;text-decoration:none}a:hover{text-decoration:underline}
    .panel{background:#111e30;border:1px solid #293a4e;border-radius:18px;padding:22px;margin-top:18px}
    .controls{display:flex;gap:12px;align-items:end;flex-wrap:wrap}.control{min-width:230px;flex:1}
    label{display:block;font-size:13px;color:#cbd5e1;margin-bottom:7px}select,input,button{background:#0b1627;color:#fff;border:1px solid #4c6078;border-radius:10px;padding:12px;font:inherit}
    select{width:100%}button{background:#a5e8c3;color:#0b1220;font-weight:750;border:0;cursor:pointer}button:disabled{opacity:.55;cursor:wait}
    .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px}
    .stat{background:#0b1627;border-radius:12px;padding:15px}.metric{font-size:28px;font-weight:750;margin:6px 0}.warning{border-left:3px solid #eab308;padding:12px 14px;background:#30290f;color:#fef08a;border-radius:7px}
    .barrow{margin:13px 0}.barheader{display:flex;justify-content:space-between;font-size:14px;gap:10px}.track{height:9px;border-radius:99px;background:#25364b;margin-top:7px;overflow:hidden}.fill{height:100%;background:#6ee7b7;border-radius:99px}
    .pill{display:inline-block;border:1px solid #496178;border-radius:20px;padding:6px 10px;font-size:13px;margin:5px 5px 0 0}
    .ai-actions{display:flex;align-items:center;gap:14px;flex-wrap:wrap;margin-bottom:14px}
    .ai-actions button{background:#b6c8ff}
    .ai-narrative{line-height:1.75;overflow-wrap:anywhere}
    .ai-narrative p{margin:0 0 13px}.ai-narrative strong{color:#f8fafc}
    .ai-narrative .ai-heading{margin:16px 0 5px;font-weight:750;color:#a5e8c3}
    .reference-panel{margin-top:18px;border-top:1px solid #293a4e;padding-top:14px}
    .reference-panel h3{font-size:15px;margin:0 0 6px}
    .reference-item{padding:11px 0;border-bottom:1px solid #293a4e;font-size:13px}
    .reference-item:last-child{border-bottom:0}.reference-name{color:#f1f5f9;font-weight:600}
    .reference-meta{font-size:12px;color:#94a3b8;margin-top:3px}
    .hidden{display:none}#notice{margin-top:16px;white-space:pre-wrap}footer{margin-top:24px;color:#94a3b8;font-size:13px}
  </style>
</head>
<body>
<main>
  <div class="top"><div><div class="small">T-NOSE · EXPLAINABLE AI</div><h1>Profil Kandidat Aroma Teh</h1>
    <p class="sub">60 pembacaan sensor E-Nose → Random Forest + SHAP → Tea Aroma Wheel</p></div>
    <nav><a href="{{ url('/teh') }}">Analisis T-Nose</a> · <a href="{{ url('/') }}">Chat</a></nav>
  </div>
  <div class="panel"><h2>Pilih sampel</h2>
    <div class="controls"><div class="control"><label for="code">Kode teh</label><select id="code"><option value="">Memuat kode teh...</option></select></div>
    <div><label for="count">Jumlah pembacaan</label><select id="count"><option value="60">60 (semua)</option><option value="10">10 (uji cepat)</option><option value="5">5 (uji cepat)</option></select></div>
    <button id="analyze">Analisis aroma</button></div><div class="small" id="notice" role="status"></div>
  </div>
  <section id="output" class="hidden">
    <div class="panel"><div class="small">KODE TEH</div><h2 id="heading"></h2>
      <div class="grid"><div class="stat"><div class="small">Kandidat kategori utama</div><div class="metric" id="main-category"></div></div>
      <div class="stat"><div class="small">Frekuensi kandidat teratas</div><div class="metric" id="frequency"></div><div class="small">Bukan probabilitas aroma</div></div>
      <div class="stat"><div class="small">Pembacaan berhasil</div><div class="metric" id="success"></div></div></div>
      <p class="warning" id="disclaimer"></p></div>
    <div class="grid"><div class="panel"><h2>Distribusi kandidat kategori</h2><div id="distribution"></div></div>
      <div class="panel"><h2>Sensor sering dominan (top-3 SHAP+)</h2><div id="sensors"></div></div></div>
    <div class="grid"><div class="panel"><h2>Deskriptor dari kategori utama</h2><div id="descriptors"></div></div>
      <div class="panel"><h2>Voting prediksi RF (kategori A–F)</h2><div id="rf"></div></div></div>
    <div class="panel"><h2>Penjelasan hasil</h2><p id="explanation"></p><div id="limitations"></div></div>
    <div class="panel"><h2>Penjelasan dengan OpenCode AI</h2>
      <p class="small">AI menjelaskan hasil perhitungan dan dapat menggunakan rujukan Knowledge Base. Referensi tidak membuktikan bahwa aroma pada sampel sudah teridentifikasi.</p>
      <div class="ai-actions"><button type="button" id="ask-ai" disabled>Jelaskan dengan AI</button><span class="small" id="ai-status" role="status" aria-live="polite">Jalankan analisis aroma terlebih dahulu.</span></div>
      <div id="ai-answer" class="ai-narrative hidden"></div>
      <div id="ai-references" class="reference-panel hidden">
        <h3>Sumber Knowledge Base yang ditemukan</h3>
        <p class="small">Sumber retrieval untuk konteks penjelasan; hanya sitasi [R...] dalam narasi yang menunjukkan sumber dirujuk oleh AI. Periksa isi dokumen untuk validasi.</p>
        <div id="ai-reference-list"></div>
      </div>
      <p id="ai-warning" class="warning hidden"></p>
    </div>
  </section>
  <footer>Eksplorasi berbasis aturan sensor–taxonomy, tidak menggantikan uji sensori/GC-MS dan tidak mengidentifikasi senyawa secara spesifik.</footer>
</main>
<script>
(() => {
  const byId=id=>document.getElementById(id), code=byId('code'), run=byId('analyze'), notice=byId('notice'), askAi=byId('ask-ai');
  let lastProfile=null;
  const make=(tag,text,cls)=>{const el=document.createElement(tag);if(text!==undefined)el.textContent=String(text);if(cls)el.className=cls;return el};
  const drawBars=(id,items,total)=>{const root=byId(id);root.replaceChildren();items.forEach(([name,n])=>{
    const row=make('div',undefined,'barrow'), head=make('div',undefined,'barheader');
    head.append(make('span',name),make('strong',`${n} / ${total}`));row.append(head);
    const track=make('div',undefined,'track'), fill=make('div',undefined,'fill');fill.style.width=(total?Math.min(100,100*n/total):0)+'%';
    track.append(fill);row.append(track);root.append(row);
  });};
  function appendInline(parent, line){
    // Render tebal **...** dengan node DOM; isi model tidak ditafsirkan sebagai HTML.
    const pieces=String(line).split(/(\*\*[^*]+\*\*)/g);
    pieces.forEach(piece=>{
      if(piece.startsWith('**')&&piece.endsWith('**')&&piece.length>4){
        parent.append(make('strong',piece.slice(2,-2)));
      }else if(piece){parent.append(document.createTextNode(piece));}
    });
  }
  function renderNarrative(text){
    const root=byId('ai-answer');root.replaceChildren();
    String(text).replace(/\r\n?/g,'\n').split(/\n+/).forEach(line=>{
      const cleaned=line.trim();if(!cleaned)return;
      const isTitle=/^\*\*(Hasil|Alasan sensor|Dasar referensi|Keterbatasan)\*\*(?:\s*[—:-].*)?$/i.test(cleaned);
      const paragraph=make('p',undefined,isTitle?'ai-heading':'');
      appendInline(paragraph,cleaned);root.append(paragraph);
    });
    root.classList.remove('hidden');
  }
  function renderReferences(rag){
    const wrap=byId('ai-references'), list=byId('ai-reference-list');
    list.replaceChildren();wrap.classList.add('hidden');
    const refs=Array.isArray(rag?.references)?rag.references:[];
    if(!refs.length)return;
    refs.forEach((r,i)=>{
      const item=make('div',undefined,'reference-item');
      item.append(make('div',`[${r.ref||'R'+(i+1)}] ${r.document_name||'Dokumen'}`,'reference-name'));
      item.append(make('div',`Topik: ${r.topic||'-'} · Chunk: ${r.chunk_index??'-'}`,'reference-meta'));
      list.append(item);
    });
    wrap.classList.remove('hidden');
  }
  async function fetchJSON(url){const res=await fetch(url,{headers:{'Accept':'application/json'}});const body=await res.json().catch(()=>({detail:'Respons server bukan JSON'}));if(!res.ok)throw new Error(typeof body.detail==='string'?body.detail:'Gagal mengambil data');return body;}
  async function load(){try{
    const response=await fetchJSON(@json(route('teh.aroma.codes')));code.replaceChildren();
    (response.codes||[]).forEach(x=>{const o=make('option',`${x.code} (${x.readings} pembacaan)`);o.value=x.code;code.append(o)});
    if(!code.options.length)throw new Error('Tidak ada kode teh dalam dataset');
    const preferred=[...code.options].find(x=>x.value==='GM 646');if(preferred)code.value=preferred.value;
    notice.textContent=`${response.total_codes} kode teh tersedia. Pilih satu untuk dianalisis.`;
  }catch(err){notice.textContent=err.message;code.replaceChildren(make('option','Gagal memuat sampel'));}}
  async function analyze(){if(!code.value)return;run.disabled=true;askAi.disabled=true;lastProfile=null;byId('output').classList.add('hidden');byId('ai-answer').classList.add('hidden');byId('ai-warning').classList.add('hidden');byId('ai-answer').textContent='';byId('ai-references').classList.add('hidden');byId('ai-reference-list').replaceChildren();byId('ai-status').textContent='Jalankan analisis aroma terlebih dahulu.';notice.textContent='Menganalisis data asli. Untuk 60 pembacaan, proses dapat membutuhkan waktu...';
    try{const url=new URL(@json(route('teh.aroma.profile')),window.location.origin);url.searchParams.set('code',code.value);url.searchParams.set('per_code',byId('count').value);
      const a=await fetchJSON(url.toString());byId('heading').textContent=a.kode_teh;
      byId('main-category').textContent=a.kategori_utama_agregat||'-';
      byId('frequency').textContent=(a.proporsi_kemunculan_top1*100).toFixed(1)+'%';
      byId('success').textContent=`${a.berhasil}/${a.jumlah_pembacaan}`;
      byId('disclaimer').textContent=a.peringatan;
      drawBars('distribution',Object.entries(a.distribusi_kandidat||{}).sort((x,y)=>y[1]-x[1]),a.berhasil);
      drawBars('sensors',(a.sensor_sering_dominan||[]).map(x=>[x.sensor,x.jumlah_top3]),a.berhasil);
      const ds=byId('descriptors');ds.replaceChildren();(a.deskriptor_utama_sekategori||[]).forEach(x=>ds.append(make('span',`${x.nama} (${x.jumlah})`,'pill')));
      if(!ds.children.length)ds.append(make('p','Belum ada deskriptor yang memenuhi aturan.'));
      drawBars('rf',Object.entries(a.prediksi_rf_counts||{}).sort((x,y)=>y[1]-x[1]),a.berhasil);
      byId('explanation').textContent=a.penjelasan||'-';
      const limit=byId('limitations');limit.replaceChildren();(a.limitations||[]).forEach(x=>limit.append(make('p','• '+x,'small')));
      lastProfile={code:a.kode_teh,per_code:Number(byId('count').value)};
      byId('output').classList.remove('hidden');askAi.disabled=false;byId('ai-status').textContent='Profil siap dijelaskan oleh AI.';notice.textContent='Analisis selesai.';
    }catch(err){notice.textContent='Gagal: '+err.message;}finally{run.disabled=false;}}
  async function explainWithAI(){
    if(!lastProfile)return;
    askAi.disabled=true;byId('ai-status').textContent='Meminta penjelasan dari OpenCode...';
    byId('ai-answer').textContent='';byId('ai-answer').classList.add('hidden');byId('ai-references').classList.add('hidden');byId('ai-reference-list').replaceChildren();byId('ai-warning').classList.add('hidden');
    try{
      const res=await fetch(@json(route('teh.aroma.narrative')),{
        method:'POST',
        headers:{'Accept':'application/json','Content-Type':'application/json','X-CSRF-TOKEN':document.querySelector('meta[name="csrf-token"]').content},
        credentials:'same-origin',
        body:JSON.stringify(lastProfile)
      });
      const result=await res.json().catch(()=>({detail:'Respons server bukan JSON'}));
      if(!res.ok)throw new Error(result.detail||result.message||`HTTP ${res.status}`);
      const answer=String(result.narrative||'').trim();
      if(!answer)throw new Error('Narasi AI kosong.');
      renderNarrative(answer);renderReferences(result.rag);
      if(result.source==='fallback'||result.warning){
        byId('ai-warning').textContent=result.warning||'OpenCode belum merespons; ditampilkan narasi cadangan.';
        byId('ai-warning').classList.remove('hidden');
      }
      byId('ai-status').textContent=result.source==='opencode'?'Penjelasan OpenCode berhasil.':'Penjelasan cadangan ditampilkan.';
    }catch(err){
      byId('ai-status').textContent='Gagal: '+err.message;
    }finally{askAi.disabled=!lastProfile;}
  }
  code.addEventListener('change',()=>{askAi.disabled=true;lastProfile=null;byId('ai-status').textContent='Jalankan analisis untuk kode teh yang baru.';});
  byId('count').addEventListener('change',()=>{askAi.disabled=true;lastProfile=null;byId('ai-status').textContent='Jalankan analisis untuk jumlah pembacaan yang baru.';});
  run.addEventListener('click',analyze);askAi.addEventListener('click',explainWithAI);load();
})();
</script>
</body>
</html>
