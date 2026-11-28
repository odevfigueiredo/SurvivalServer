(() => {
  'use strict';
  const KEY = 'survival-maps-places-v1';
  const empty = () => ({pins:[], recent:[], gpsHistory:false});
  const valid = p => p && Number.isFinite(p.lat) && Math.abs(p.lat)<=90 && Number.isFinite(p.lng) && Math.abs(p.lng)<=180;
  const str = (s, n) => typeof s === 'string' ? s.slice(0,n) : '';
  const clean = p => ({id: str(p.id,100)||(crypto.randomUUID?.() || `${Date.now()}-${Math.random().toString(36).slice(2)}`), name:str(p.name,120)||'Local', note:str(p.note,1000), lat:p.lat, lng:p.lng, favorite:p.favorite===true, time:Number.isFinite(p.time)?p.time:Date.now()});
  const parse = o => ({pins:Array.isArray(o?.pins)?o.pins.filter(valid).slice(0,500).map(clean):[], recent:Array.isArray(o?.recent)?o.recent.filter(valid).slice(0,50).map(clean):[], gpsHistory:o?.gpsHistory===true});
  let state=empty(), storageOK=true;
  try { state=parse(JSON.parse(localStorage.getItem(KEY)||'null')); } catch(e) { storageOK=false; }
  let map, region, changeRegion, gps, lastGPS, pending, marking=false, markers=[];
  const el = id => document.getElementById(id);
  function say(s) { el('sp-message').textContent=s; }
  function persist() { try {localStorage.setItem(KEY,JSON.stringify(state)); storageOK=true;} catch(e){storageOK=false; say('Armazenamento local indisponível. Exporte seus dados antes de fechar.');} }
  function button(text,fn) {const b=document.createElement('button');b.type='button';b.textContent=text;b.onclick=fn;return b;}
  function label(p) {return `${p.lat.toFixed(5)}, ${p.lng.toFixed(5)}`;}
  function recent(p) {const q=clean({...p,time:Date.now()});state.recent=[q,...state.recent.filter(x=>Math.abs(x.lat-q.lat)>0.0003||Math.abs(x.lng-q.lng)>0.0003)].slice(0,50);persist();renderLists();}
  function go(p) {
    const inRJ=p.lng>=-45 && p.lng<=-40.7 && p.lat>=-24 && p.lat<=-20.6;
    const target=inRJ?'rio-de-janeiro':'mundo';
    // Se o mapa atual cobre outra região, mudar para um mapa conhecido quando disponível.
    if([...region.options].some(o=>o.value===target) && region.value!==target){region.value=target;changeRegion();}
    map.jumpTo({center:[p.lng,p.lat],zoom:Math.min(15,map.getMaxZoom())});
    recent(p);
  }
  function selectPoint(p) {pending={lat:p.lat,lng:p.lng};el('sp-coords').textContent=label(pending);el('sp-name').focus();say('Ponto selecionado. Dê um nome e salve.');}
  function renderMarkers(){
    markers.forEach(m=>m.remove());markers=[];
    for(const p of state.pins){
      const d=document.createElement('div'); const t=document.createElement('strong');t.textContent=(p.favorite?'★ ':'')+p.name;d.append(t);
      const c=document.createElement('p');c.textContent=label(p);d.append(c);
      if(p.note){const n=document.createElement('p');n.textContent=p.note;d.append(n);}
      d.append(button('Ir para este ponto',()=>go(p)));
      const m=new maplibregl.Marker({color:p.favorite?'#d97706':'#15803d'}).setLngLat([p.lng,p.lat]).setPopup(new maplibregl.Popup({maxWidth:'240px'}).setDOMContent(d)).addTo(map);
      markers.push(m);
    }
  }
  function renderLists(){
    for(const [id,list] of [['sp-pins',state.pins],['sp-favs',state.pins.filter(p=>p.favorite)],['sp-recent',state.recent]]){
      const box=el(id);box.replaceChildren();if(!list.length){box.textContent='Nenhum local.';continue;}
      for(const p of list){const item=document.createElement('div');item.className='sp-item';const info=document.createElement('div');const name=document.createElement('strong');name.textContent=p.name;const meta=document.createElement('small');meta.textContent=label(p)+(id==='sp-recent'?' • '+new Date(p.time).toLocaleString('pt-BR'):'');info.append(name,meta);if(p.note){const n=document.createElement('small');n.textContent=p.note;info.append(n);}item.append(info,button('Ir',()=>go(p)));
        if(id!=='sp-recent')item.append(button(p.favorite?'★':'☆',()=>{p.favorite=!p.favorite;persist();render();}),button('Editar',()=>{const n=prompt('Nome',p.name);if(n===null||!n.trim())return;const note=prompt('Descrição',p.note);if(note===null)return;p.name=n.trim().slice(0,120);p.note=note.slice(0,1000);persist();render();}),button('Excluir',()=>{if(confirm('Excluir este ponto?')){state.pins=state.pins.filter(x=>x.id!==p.id);persist();render();}}));
        box.append(item);
      }
    }
  }
  function render(){renderMarkers();renderLists();}
  function exportData(){const blob=new Blob([JSON.stringify({version:1,pins:state.pins,recent:state.recent},null,2)],{type:'application/json'});const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download='survival-maps-locais.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
  function attach(m,r,g,switcher){
    map=m;region=r;gps=g;changeRegion=switcher;
    const panel=document.createElement('aside');panel.id='sp-panel';panel.hidden=true;panel.setAttribute('aria-label','Locais salvos');
    panel.innerHTML=`<div class="sp-top"><strong>Meus locais</strong><button id="sp-close" type="button">Fechar</button></div>
      <p class="sp-hint">Dados privados deste navegador. Exporte para guardar ou transferir.</p>
      <div class="sp-buttons"><button id="sp-mark" type="button">Marcar no mapa</button><button id="sp-center" type="button">Usar centro</button><button id="sp-gps" type="button">Usar GPS</button></div>
      <form id="sp-form"><div id="sp-coords">Selecione um ponto</div><label>Nome<input id="sp-name" maxlength="120" required placeholder="Ex.: Ponto de encontro"></label><label>Descrição<textarea id="sp-note" maxlength="1000" rows="2"></textarea></label><label><input id="sp-fav" type="checkbox"> Favorito</label><button type="submit">Salvar pin</button></form>
      <p id="sp-message" role="status"></p><p id="sp-gps-status" class="sp-hint">GPS: use o botão de localização do mapa.</p>
      <label class="sp-hint"><input id="sp-history" type="checkbox"> Guardar posições do GPS no histórico (opcional)</label>
      <details open><summary>Favoritos</summary><div id="sp-favs"></div></details><details><summary>Todos os pins</summary><div id="sp-pins"></div></details><details><summary>Últimos locais</summary><div id="sp-recent"></div><button id="sp-clear" type="button">Limpar histórico</button></details>
      <div class="sp-buttons"><button id="sp-export" type="button">Exportar JSON</button><button id="sp-import" type="button">Importar JSON</button><input id="sp-file" type="file" accept=".json,application/json" hidden></div>`;
    document.body.append(panel);
    document.querySelector('header .controls').append(button('Meus locais',()=>{panel.hidden=!panel.hidden;if(!panel.hidden)renderLists();}));
    el('sp-close').onclick=()=>{panel.hidden=true;marking=false;map.getCanvas().style.cursor='';};
    el('sp-mark').onclick=()=>{marking=true;panel.hidden=true;map.getCanvas().style.cursor='crosshair';};
    map.on('click',e=>{if(!marking)return;marking=false;map.getCanvas().style.cursor='';panel.hidden=false;selectPoint(e.lngLat);});
    el('sp-center').onclick=()=>selectPoint(map.getCenter());
    el('sp-gps').onclick=()=>{if(!navigator.geolocation||!isSecureContext){say('GPS indisponível. Verifique HTTPS e permissões.');return;} say('Obtendo localização...');navigator.geolocation.getCurrentPosition(pos=>{onGPS(pos);selectPoint(lastGPS);},err=>say('GPS: '+err.message),{enableHighAccuracy:true,timeout:20000,maximumAge:0});};
    function onGPS(pos){const c=pos.coords;lastGPS={lat:c.latitude,lng:c.longitude,name:'Posição GPS',time:Date.now()};if(!valid(lastGPS))return;el('sp-gps-status').textContent=`GPS: ${label(lastGPS)} • precisão ~${Math.round(c.accuracy)} m`;if(state.gpsHistory){const prior=state.recent[0];if(!prior||Date.now()-prior.time>60000||Math.hypot(prior.lat-lastGPS.lat,prior.lng-lastGPS.lng)>0.001)recent(lastGPS);}}
    gps.on('geolocate',onGPS);gps.on('error',()=>{el('sp-gps-status').textContent='GPS indisponível ou permissão negada.';});
    el('sp-history').checked=state.gpsHistory;el('sp-history').onchange=e=>{state.gpsHistory=e.target.checked;persist();};
    el('sp-form').onsubmit=e=>{e.preventDefault();if(!pending){say('Selecione um ponto primeiro.');return;}if(state.pins.length>=500){say('Limite de 500 pins. Exporte e remova alguns.');return;}const name=el('sp-name').value.trim();if(!name)return;const p=clean({...pending,name,note:el('sp-note').value,favorite:el('sp-fav').checked});state.pins.push(p);pending=null;el('sp-form').reset();el('sp-coords').textContent='Selecione um ponto';recent(p);render();if(storageOK)say('Ponto salvo neste navegador.');};
    el('sp-clear').onclick=()=>{if(confirm('Limpar o histórico deste navegador?')){state.recent=[];persist();renderLists();}};
    el('sp-export').onclick=exportData;el('sp-import').onclick=()=>el('sp-file').click();
    el('sp-file').onchange=async e=>{const f=e.target.files[0];e.target.value='';if(!f)return;try{if(f.size>2*1024*1024)throw Error('Arquivo muito grande');const raw=JSON.parse(await f.text());if(raw.version!==1||!Array.isArray(raw.pins))throw Error('Formato inválido');const incoming=parse(raw);if(!confirm('Mesclar pontos e histórico com os dados atuais?'))return;const pins=new Map(state.pins.map(p=>[p.id,p]));for(const p of incoming.pins)if(!pins.has(p.id))pins.set(p.id,p);if(pins.size>500)throw Error('Limite de 500 pins');state.pins=[...pins.values()];state.recent=[...state.recent,...incoming.recent].sort((a,b)=>b.time-a.time).filter((p,i,a)=>a.findIndex(x=>x.id===p.id)===i).slice(0,50);persist();render();if(storageOK)say('Importação concluída.');}catch(err){say('Importação recusada: '+err.message);}};
    render();if(!storageOK)say('Não foi possível ler o armazenamento local. Exporte os dados antes de fechar.');
  }
  window.SurvivalPlaces={attach};
})();
