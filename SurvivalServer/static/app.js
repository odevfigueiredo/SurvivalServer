'use strict';
const $ = (selector) => document.querySelector(selector);
const $all = (selector) => Array.from(document.querySelectorAll(selector));
const cats = [
  { name:'Documentos', icon:'▤', sub:'Arquivos gerais' },
  { name:'Manuais', icon:'▣', sub:'Guias técnicos' },
  { name:'Mapas', icon:'⌖', sub:'Navegação' },
  { name:'Vídeos', icon:'▷', sub:'Materiais em vídeo' },
  { name:'Wikipedia/ZIM', icon:'◈', sub:'Enciclopédias' },
  { name:'Guias', icon:'◇', sub:'Preparação familiar' },
  { name:'Outros', icon:'▧', sub:'Outros arquivos' },
];
let session = null;
let currentStats = { files:0, bytes:0, categories:{} };
const DEFAULT_PORTAL_SETTINGS = Object.freeze({
  name: 'Survival Server', page_size: 50, previews: true,
  hidden_service_ports: [], service_ports: {},
});
let portalSettings = DEFAULT_PORTAL_SETTINGS;
const PERSONAL_START_PAGES = ['home', 'apps', 'plugins', 'modes', 'services', 'library', 'emergency', 'guide', 'settings'];
let filePage = 1;
let fileRequest = null;
let searchTimer = null;
let uploadController = null;
let pendingUpload = [];
let uploadedCount = 0;
let gridView = true;
let previewEpoch = 0, previewBusy = false, previewQueue = [], previewUrls = [], previewAbort = null;
const previewObserver = 'IntersectionObserver' in window ? new IntersectionObserver(entries=>{
  for(const entry of entries) if(entry.isIntersecting){
    previewObserver.unobserve(entry.target);
    previewQueue.push({el:entry.target,epoch:previewEpoch});
  }
  pumpPreviews();
},{rootMargin:'80px'}) : null;

const nasServices = [
 ['ntfy','Notificações locais','♧',8454,false,true],
  ['Jellyfin','Filmes, séries, desenhos e músicas','▶',8445,false,true],
  ['Navidrome','Músicas, álbuns e playlists','♫',8452,false,true],
  ['SurvivalServer','Biblioteca e plano familiar','▤',8446,false,true],
  ['Cockpit','Administração do Raspberry Pi','⌘',9090,true,true],
  ['Netdata','Monitoramento e desempenho','⌁',8443,true,true],
  ['Portainer','Containers Docker','▦',8444,true,true],
  ['File Browser','Gerenciamento de arquivos','▣',8447,true,true],
  ['Kavita','Livros, PDFs e quadrinhos','▥',8448,false,true],
  ['Galeria privada','Fotos e vídeos pessoais','▧',8449,true,true],
  ['Kiwix','Enciclopédias sem internet','◈',8450,false,true],
  ['Syncthing','Sincronização de dispositivos','↻',8451,true,true],
];

function serviceIsVisible(port) {
  return !portalSettings.hidden_service_ports.includes(port);
}

function servicePort(port) {
  return portalSettings.service_ports[port] ?? port;
}

function serviceUrl(port, protocol = 'https:') {
  const url = new URL(location.origin);
  url.protocol = protocol;
  url.port = String(servicePort(port));
  return url.href;
}

function applyPortalSettings(settings) {
  portalSettings = {
    name: typeof settings.name === 'string' && settings.name ? settings.name : DEFAULT_PORTAL_SETTINGS.name,
    page_size: [20, 50, 100].includes(settings.page_size) ? settings.page_size : DEFAULT_PORTAL_SETTINGS.page_size,
    previews: settings.previews !== false,
    hidden_service_ports: Array.isArray(settings.hidden_service_ports) ? settings.hidden_service_ports : [],
    service_ports: settings.service_ports ?? {},
  };
  document.title = `${portalSettings.name} — Biblioteca Offline`;
  $('.brand-copy strong').textContent = portalSettings.name;
  const rubyTitle = $('#ruby .r-brandtext h1');
  if (rubyTitle) rubyTitle.textContent = portalSettings.name;
  filePage = 1;
  drawServices();
  if (!portalSettings.previews) clearPreviews();
  document.dispatchEvent(new Event('survival:portal-settings'));
}

function preferenceKey(username) {
  return `survival-preferences-v1:${username}`;
}

function readPreferences(username) {
  try {
    const saved = JSON.parse(localStorage.getItem(preferenceKey(username)) || '{}');
    return {
      startPage: PERSONAL_START_PAGES.includes(saved.startPage) ? saved.startPage : 'home',
      libraryView: saved.libraryView === 'list' ? 'list' : 'grid',
    };
  } catch {
    return {startPage: 'home', libraryView: 'grid'};
  }
}

function drawServices(){
  for(const id of ['homeServices','allServices']){
    const grid=document.getElementById(id);grid.replaceChildren();
    for(const [name,desc,glyph,port,admin,installed] of nasServices){
      if(admin && session?.role!=='admin') continue;
      if(!serviceIsVisible(port)) continue;
      if(id==='homeServices' && !installed) continue;
      const card=text('article','nas-service-card','');
      card.dataset.servicePort = String(port);
      const head=text('div','nas-service-top','');
      head.append(text('span','nas-service-icon',glyph),text('small',installed?'nas-service-state installed':'nas-service-state',installed?'Instalado':'Planejado'));
      card.append(head,text('h3','',name),text('p','',desc));
      if(installed && port===8446){card.append(btn('Abrir biblioteca →',()=>showPage('library'),'file-action'));}
      else if(installed){
        const link=text('a','file-action','Abrir serviço ↗');link.href=serviceUrl(port);link.target='_blank';link.rel='noopener noreferrer';card.append(link);
      } else card.append(text('small','nas-service-planned',`Porta prevista: ${port}`));
      grid.append(card);
    }
  }
}
function clearPreviews(){
  previewEpoch++;previewQueue=[];previewObserver?.disconnect();previewAbort?.abort();
  for(const url of previewUrls) URL.revokeObjectURL(url);
  previewUrls=[];
}
function watchPreviews(){
  if(!session || !portalSettings.previews || !gridView || !$('#page-library').classList.contains('active'))return;
  const pending=$all('.nas-preview[data-preview-url]:not([data-preview-done])');
  for(const el of pending) {
    if(previewObserver) previewObserver.observe(el);
    else if(previewQueue.length<6)previewQueue.push({el,epoch:previewEpoch});
  }
  pumpPreviews();
}
async function pumpPreviews(){
  if(previewBusy)return;
  previewBusy=true;
  try{
    while(previewQueue.length){
      const {el,epoch}=previewQueue.shift();
      if(epoch!==previewEpoch || !el.isConnected || !session || !gridView || !$('#page-library').classList.contains('active') || el.dataset.previewDone)continue;
      const controller=new AbortController();previewAbort=controller;
      try{
        let r=await fetch(el.dataset.previewUrl,{credentials:'same-origin',cache:'no-store',signal:controller.signal});
        if(r.status===429){await new Promise(resolve=>setTimeout(resolve,500));if(epoch!==previewEpoch)continue;r=await fetch(el.dataset.previewUrl,{credentials:'same-origin',cache:'no-store',signal:controller.signal});}
        if(!r.ok || !/^image\/(png|jpeg|webp|gif)(;|$)/i.test(r.headers.get('Content-Type')||''))throw new Error('Prévia indisponível');
        const blob=await r.blob();
        if(epoch!==previewEpoch || !el.isConnected || blob.size>8*1024*1024)continue;
        const img=document.createElement('img');img.alt='';img.decoding='async';
        const url=URL.createObjectURL(blob);previewUrls.push(url);
        img.addEventListener('load',()=>{if(epoch===previewEpoch && el.isConnected)el.classList.add('has-preview');},{once:true});
        img.src=url;
        el.append(img);el.dataset.previewDone='1';
      }catch(err){if(epoch===previewEpoch && el.isConnected){el.dataset.previewDone='1';el.classList.add('preview-unavailable');}}
      finally{if(previewAbort===controller)previewAbort=null;}
    }
  } finally {previewBusy=false;}
}
function switchView(grid){
  gridView=grid;
  $('#filesList').classList.toggle('nas-grid',grid);
  $('#viewGrid').setAttribute('aria-pressed',String(grid));$('#viewList').setAttribute('aria-pressed',String(!grid));
  if(grid)watchPreviews();else {previewObserver?.disconnect();previewQueue=[];}
}

function formatBytes(n){
  if(n < 1024) return `${n} B`;
  let i = 0; while(n >= 1024 && i < 4){ n /= 1024; i++; }
  return `${n.toLocaleString('pt-BR',{maximumFractionDigits:1})} ${['B','KB','MB','GB','TB'][i]}`;
}
function toast(message){
  const el = document.createElement('div'); el.className='toast'; el.textContent=message;
  $('#toastContainer').appendChild(el);
  el.addEventListener('click',()=>el.remove());
  setTimeout(()=>el.remove(),4400);
}
async function api(path, options={}){
  const requestSession = session;
  const headers = new Headers(options.headers||{});
  if(options.json!==undefined){ headers.set('Content-Type','application/json'); options.body=JSON.stringify(options.json); }
  if(session?.csrf && options.method && !['GET','HEAD'].includes(options.method.toUpperCase())) headers.set('X-CSRF-Token',session.csrf);
  const response=await fetch(path,{...options,headers,credentials:'same-origin',cache:'no-store'});
  if(!response.ok){
    let msg=`Erro HTTP ${response.status}`;
    try{ const body=await response.json(); msg=body.error||msg; }catch{}
    if(response.status===401 && session && session===requestSession){ session=null; showAuth(); }
    throw new Error(msg);
  }
  return response.json();
}
function showAuth(notice = ''){
  clearTimeout(searchTimer);
  fileRequest?.abort();
  uploadController?.abort();
  clearPreviews();
  $('#shell').hidden=true;
  toggleMenu(false);
  document.dispatchEvent(new Event('survival:logout'));
  if (!$('#uploadModal').hidden) closeUploadModal();
  $('#loginScreen').hidden=false;
  $('#loginPassword').value='';
  $('#loginRemember').checked=false;
  $('#loginError').hidden=true;
  revealPassword(false);
  $('#loginNotice').textContent = notice;
  $('#loginNotice').hidden = !notice;
}
async function showApp(){
  const openingSession = session;
  if (!openingSession) {
    showAuth();
    return;
  }
  const preferences = readPreferences(openingSession.username);
  let settings = DEFAULT_PORTAL_SETTINGS;
  try{
    settings = await api('/api/portal-settings', {signal: AbortSignal.timeout(5000)});
  }catch{
    // Fall back to the built-in portal defaults if settings cannot be read.
  }
  if (session !== openingSession) return;
  $('#searchInput').value = '';
  $('#categoryFilter').value = 'Todas';
  $('#loginScreen').hidden=true; $('#shell').hidden=false;
  $('#username').textContent=session.username; $('#userrole').textContent=session.role==='admin'?'Administrador':'Somente leitura';
  $('#avatar').textContent=session.username.slice(0,1).toUpperCase();
  $all('.admin-only').forEach(el=>el.hidden=session.role!=='admin');
  applyPortalSettings(settings);
  switchView(preferences.libraryView === 'grid');
  const openingPage = location.hash === '#settings' ? 'settings' : preferences.startPage;
  showPage(openingPage, false);
  await refresh(false);
}
async function refresh(loadLibrary = true){
  const refreshSession = session;
  try{
    const stats = await api('/api/stats');
    if (session !== refreshSession) return;
    currentStats = stats;
    drawDashboard();
    if (loadLibrary) await loadFiles();
  }
  catch(err){ toast(err.message); }
}
function drawDashboard(){
  $('#statFiles').textContent=currentStats.files.toLocaleString('pt-BR');
  $('#statBytes').textContent=formatBytes(currentStats.bytes);
  const grid=$('#categoryGrid'); grid.replaceChildren();
  const quick=$('#quickCats'); quick.replaceChildren();
  cats.forEach(item=>{
    const count=currentStats.categories[item.name]||0;
    const card=document.createElement('button');card.className='category-card';
    const icon=document.createElement('span');icon.className='glyph';icon.textContent=item.icon;
    const title=document.createElement('strong');title.textContent=item.name;
    const small=document.createElement('small');small.textContent=`${count} arquivo(s) · ${item.sub}`;
    card.append(icon,title,small);card.addEventListener('click',()=>openCategory(item.name));grid.append(card);
    const nav=document.createElement('button');nav.className='nav-link';
    const g=document.createElement('span');g.className='nav-emoji';g.textContent=item.icon;
    nav.append(g,document.createTextNode(item.name));nav.addEventListener('click',()=>openCategory(item.name));quick.append(nav);
  });
}
function toggleMenu(open){
  open = open && window.matchMedia('(max-width:850px)').matches;
  $('#sidebar').classList.toggle('open', open);
  $('.main-area').inert = open;
  document.body.classList.toggle('r5-menu-open',open);
  $('#navScrim').hidden = !open;
  $('#menuBtn').setAttribute('aria-expanded', String(open));
  $('#menuBtn').setAttribute('aria-label', open ? 'Fechar menu' : 'Abrir menu');
}
function showPage(page, moveFocus = true){
  const target = $(`#page-${page}`);
  if (!target || target.hidden) return;
  $all('.page').forEach(el=>el.classList.toggle('active',el.id===`page-${page}`));
  $all('[data-page]').forEach(el=>{
    const active = el.dataset.page === page;
    el.classList.toggle('active', active);
    if (active) el.setAttribute('aria-current', 'page');
    else el.removeAttribute('aria-current');
  });
  $('#breadcrumb').textContent={home:'INÍCIO',apps:'APLICATIVOS',plugins:'SURVIVAL HUB',modes:'MODOS',timers:'TIMERS',backups:'BACKUPS','ruby-legacy':'RUBY CLÁSSICO',services:'SERVIÇOS DO SERVIDOR',library:'BIBLIOTECA',emergency:'PLANO FAMILIAR',health:'INTEGRIDADE',guide:'ACESSO NA REDE',accounts:'CONTAS',settings:'CONFIGURAÇÕES'}[page]||page;
  if (page === 'settings') $('#settingsButton').setAttribute('aria-current', 'page');
  else $('#settingsButton').removeAttribute('aria-current');
  if (page !== 'settings' && location.hash === '#settings') {
    history.replaceState(null, '', location.pathname + location.search);
  }
  toggleMenu(false);
  if(page==='library') loadFiles();
  else {previewObserver?.disconnect();previewQueue=[];}
  if(page==='emergency') loadEmergency();
  if(page==='health' && session?.role==='admin') loadDiagnostics();
  if(page==='guide') document.dispatchEvent(new CustomEvent('survival:network-open'));
  if(page==='accounts') document.dispatchEvent(new CustomEvent('survival:accounts-open'));
  if(page==='settings') document.dispatchEvent(new Event('survival:settings-open'));
  document.dispatchEvent(new CustomEvent('survival:page', {detail: page}));
  if (moveFocus) {
    const heading = target.querySelector('h1');
    if (heading) {
      heading.tabIndex = -1;
      heading.focus({preventScroll:true});
    }
  }
  window.scrollTo({top:0,behavior:'instant'});
}
function openCategory(category){
  $('#categoryFilter').value = category;
  filePage = 1;
  showPage('library');
}
function text(tag,cls,value){const el=document.createElement(tag);el.className=cls;el.textContent=value;return el;}
function btn(label,action,cls='file-action'){
  const el=document.createElement('button'); el.type='button';el.className=cls;el.textContent=label;
  el.addEventListener('click',action);return el;
}
function startLibraryLoading() {
  fileRequest?.abort();
  $('#filesList').setAttribute('aria-busy', 'true');
  $('#filesPrevious').disabled = true;
  $('#filesNext').disabled = true;
  $('#emptyState').hidden = true;
  $('#libraryNotice').hidden = true;
}

async function loadFiles(page = filePage) {
  clearTimeout(searchTimer);
  if (!session) return;
  filePage = page;
  startLibraryLoading();
  const controller = new AbortController();
  fileRequest = controller;
  const params = new URLSearchParams({
    q: $('#searchInput').value.trim(),
    category: $('#categoryFilter').value,
    page,
    page_size: portalSettings.page_size,
  });
  try {
    const data = await api(`/api/files?${params}`, {signal: controller.signal});
    if (controller.signal.aborted || fileRequest !== controller) return;
    const pageCount = Math.max(1, Math.ceil(data.total / data.page_size));
    if (data.page > pageCount) {
      await loadFiles(pageCount);
      return;
    }
    filePage = data.page;
    clearPreviews();
    $('#filesList').replaceChildren(...data.files.map(fileCard));
    switchView(gridView);
    $('#resultCount').textContent = data.total === 1
      ? '1 arquivo encontrado'
      : `${data.total.toLocaleString('pt-BR')} arquivos encontrados`;
    $('#emptyState').hidden = data.total > 0;
    $('#filesPagination').hidden = pageCount === 1;
    $('#filesPageStatus').textContent = `Página ${filePage} de ${pageCount}`;
    $('#filesPrevious').disabled = filePage === 1;
    $('#filesNext').disabled = filePage === pageCount;
  } catch (err) {
    if (controller.signal.aborted || fileRequest !== controller) return;
    clearPreviews();
    $('#filesList').replaceChildren();
    $('#resultCount').textContent = '';
    $('#filesPagination').hidden = true;
    $('#libraryNotice').textContent = `Não foi possível carregar a biblioteca. ${err.message}`;
    $('#libraryNotice').hidden = false;
  } finally {
    if (fileRequest === controller && !controller.signal.aborted) {
      fileRequest = null;
      $('#filesList').setAttribute('aria-busy', 'false');
    }
  }
}

function fileCard(file) {
  const card = text('article', 'file-card', '');
  const extension=(file.filename.split('.').pop()||'').toUpperCase().slice(0,6);
  const viewable=['application/pdf','image/png','image/jpeg','image/webp','image/gif','video/mp4','video/webm','audio/mpeg','audio/mp4','audio/ogg','text/plain'].includes(file.mime);
  const icon=text(viewable?'button':'div','nas-preview','');
  if(viewable){icon.type='button';icon.setAttribute('aria-label',`Visualizar ${file.filename}`);icon.addEventListener('click',()=>window.open(`/api/files/${file.id}/view`,'_blank','noopener'));}
  icon.append(text('span','nas-file-type',extension||'ARQ'));
  if(file.mime==='application/pdf' && file.size<=128*1024**2)icon.dataset.previewUrl=`/api/files/${file.id}/preview`;
  else if(['image/png','image/jpeg','image/webp','image/gif'].includes(file.mime) && file.size<=8*1024**2)icon.dataset.previewUrl=`/api/files/${file.id}/view`;
  const info = text('div', 'file-info', '');
  info.append(
    text('h3', '', file.filename),
    text('p', '', file.description || file.category),
    text('small', '', `${file.category} · ${formatBytes(file.size)} · ${new Date(file.created_at * 1000).toLocaleDateString('pt-BR')}`),
  );
  const actions = text('div', 'file-controls', '');
  if (viewable) {
    actions.append(btn('Visualizar', () => window.open(`/api/files/${file.id}/view`, '_blank', 'noopener')));
  }
  const link = text('a', 'file-action', '↓ Baixar');
  link.href = `/api/files/${file.id}/download`;
  link.download = file.filename;
  actions.append(link);
  if (file.external) actions.append(text('small', '', 'Acervo externo · somente leitura'));
  if (session.role === 'admin' && !file.external) {
    actions.append(btn('Editar', () => editFile(file)));
    actions.append(btn('Excluir', () => deleteFile(file), 'file-action danger'));
  }
  card.append(icon, info, actions);
  return card;
}
async function deleteFile(file){
  if(!confirm(`Excluir permanentemente "${file.filename}"? Essa ação não pode ser desfeita.`)) return;
  try{await api(`/api/files/${file.id}`,{method:'DELETE'});toast('Arquivo excluído');await refresh();}
  catch(err){toast(err.message);}
}
async function editFile(file){
  const description=prompt('Nova descrição (até 500 caracteres):',file.description);
  if(description===null) return;
  const category=prompt(`Categoria (${cats.map(c=>c.name).join(', ')}):`,file.category);
  if(category===null)return;
  try{await api(`/api/files/${file.id}/metadata`,{method:'PUT',json:{category,description}});toast('Arquivo atualizado');await refresh();}
  catch(err){toast(err.message);}
}
function updateUploadProgress() {
  const total = uploadedCount + pendingUpload.length;
  const progress = $('#uploadProgress');
  progress.max = total || 1;
  progress.value = uploadedCount;
  const selection = $('#uploadSelection');
  selection.hidden = total === 0;
  selection.textContent = uploadedCount
    ? `Enviados: ${uploadedCount}/${total}. Pendentes: ${pendingUpload.length}.`
    : `${total} arquivo(s) selecionado(s).`;
}

function setUploadSelection(files) {
  pendingUpload = Array.from(files);
  uploadedCount = 0;
  $('#startUpload').textContent = 'Enviar arquivos';
  $('#uploadProgress').hidden = true;
  $('#uploadError').hidden = true;
  updateUploadProgress();
}

function closeUploadModal() {
  $('#uploadModal').hidden = true;
  $('#uploadForm').reset();
  setUploadSelection([]);
  if (!$('#shell').hidden) $('#uploadButton').focus();
}

function cancelUpload() {
  if (uploadController) uploadController.abort();
  else closeUploadModal();
}

async function uploadFiles(event) {
  event.preventDefault();
  if (uploadController || !pendingUpload.length) return;
  const controller = new AbortController();
  uploadController = controller;
  const uploadSession = session;
  const category = $('#uploadCategory').value;
  const description = $('#uploadDescription').value;
  const controls = ['#uploadFiles', '#uploadCategory', '#uploadDescription', '#startUpload'].map($);
  for (const control of controls) control.disabled = true;
  $('#uploadProgress').hidden = false;
  $('#uploadError').hidden = true;

  try {
    while (pendingUpload.length && !controller.signal.aborted) {
      const file = pendingUpload[0];
      const params = new URLSearchParams({filename: file.name, category, description});
      await api(`/api/files/upload?${params}`, {
        method: 'POST',
        body: file,
        signal: controller.signal,
        headers: {'Content-Type': 'application/octet-stream'},
      });
      pendingUpload.shift();
      uploadedCount++;
      updateUploadProgress();
    }
  } catch (err) {
    if (!controller.signal.aborted) {
      $('#uploadError').textContent = `Falha ao enviar “${pendingUpload[0].name}”. ${err.message}`;
      $('#uploadError').hidden = false;
      $('#startUpload').textContent = 'Tentar novamente';
    }
  } finally {
    uploadController = null;
    for (const control of controls) control.disabled = false;
  }

  if (session !== uploadSession) return;
  if (controller.signal.aborted) {
    toast(uploadedCount ? `Envio cancelado. ${uploadedCount} arquivo(s) confirmado(s).` : 'Envio cancelado.');
    closeUploadModal();
  } else if (!pendingUpload.length) {
    toast(`${uploadedCount} arquivo(s) adicionado(s).`);
    closeUploadModal();
  }
  await refresh();
}
function revealPassword(visible){
  $('#loginPassword').type=visible?'text':'password';
  $('#togglePassword').setAttribute('aria-label',visible?'Ocultar senha':'Mostrar senha');
  $('#togglePassword use').setAttribute('href','/vendor/ruby5-icons.svg#'+(visible?'hide':'show'));
}
async function login(event){
  event.preventDefault(); const button=$('#loginForm button[type=submit]');button.disabled=true;$('#loginError').hidden=true;
  try{
    await api('/api/login',{method:'POST',json:{username:$('#loginUsername').value.trim(),password:$('#loginPassword').value,remember:$('#loginRemember').checked}});
    $('#loginPassword').value='';
    revealPassword(false);
    const result=await api('/api/me');session=result.session;await showApp();
  }catch(err){$('#loginError').textContent=err.message;$('#loginError').hidden=false;}
  finally{button.disabled=false;}
}

const planOrder = ['contacts','meeting','departure','supplies','instructions'];
const PLAN_BODY_LIMIT = 4000;

function renderPlanEntry(card, key, entry) {
  const title = text('h2', '', entry.title);
  title.id = `plan-title-${key}`;
  const body = text('pre', 'plan-body', entry.body || 'Ainda não preenchido pelo administrador.');
  card.replaceChildren(title, body);
  if (entry.updated_at) {
    card.append(text('small', 'plan-date', `Atualizado em ${new Date(entry.updated_at * 1000).toLocaleString('pt-BR')}`));
  }
  if (session?.role !== 'admin') return;
  const edit = btn('Editar seção', () => editPlanEntry(card, key, entry, body, edit), 'secondary-button');
  edit.setAttribute('aria-describedby', title.id);
  card.append(edit);
  return edit;
}

function editPlanEntry(card, key, entry, body, edit) {
  const form = text('form', 'plan-editor', '');
  const label = text('label', '', 'Conteúdo da seção (até 4.000 caracteres)');
  const field = text('textarea', '', '');
  field.id = `plan-body-${key}`;
  field.rows = 7;
  field.value = entry.body;
  label.htmlFor = field.id;
  field.addEventListener('input', () => field.setCustomValidity(''));
  const error = text('p', 'form-error', '');
  error.setAttribute('role', 'alert');
  error.hidden = true;

  const cancel = btn('Cancelar', () => {
    form.remove();
    body.hidden = false;
    edit.hidden = false;
    edit.focus();
  }, 'secondary-button');
  const save = text('button', 'primary-button', 'Salvar');
  save.type = 'submit';
  const actions = text('div', 'plan-editor-actions', '');
  actions.append(cancel, save);
  form.append(label, field, error, actions);

  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (save.disabled) return;
    if (Array.from(field.value).length > PLAN_BODY_LIMIT) {
      field.setCustomValidity('O texto deve ter até 4.000 caracteres.');
      field.reportValidity();
      return;
    }
    const value = field.value.trim();
    field.readOnly = true;
    save.disabled = cancel.disabled = true;
    error.hidden = true;
    try {
      const result = await api(`/api/emergency/${key}`, {method: 'PUT', json: {body: value}});
      renderPlanEntry(card, key, {...entry, body: value, updated_at: result.updated_at})?.focus();
      toast('Plano atualizado');
    } catch (err) {
      error.textContent = err.message;
      error.hidden = false;
    } finally {
      field.readOnly = false;
      save.disabled = cancel.disabled = false;
    }
  });

  body.hidden = true;
  edit.hidden = true;
  card.append(form);
  field.focus();
}

async function loadEmergency() {
  const planSession = session;
  try {
    const result = await api('/api/emergency');
    if (session !== planSession) return;
    const cards = planOrder.map(key => {
      const card = text('article', 'plan-card', '');
      renderPlanEntry(card, key, result.plan[key]);
      return card;
    });
    $('#emergencyCards').replaceChildren(...cards);
  } catch (err) {
    toast(err.message);
  }
}
async function loadDiagnostics(){
  if(session?.role!=='admin')return;
  try{
    const d=await api('/api/diagnostics');
    $('#diagnosticInfo').textContent=`Banco SQLite: ${d.sqlite_integrity} · Arquivos: ${d.files} · Livre: ${formatBytes(d.disk_free_bytes)} / ${formatBytes(d.disk_total_bytes)}`;
    const r=await api('/api/audit');const list=$('#auditList');list.replaceChildren();
    for(const entry of r.events){list.append(text('div','audit-event',`${new Date(entry.ts*1000).toLocaleString('pt-BR')}  •  ${entry.username}  •  ${entry.action}  •  ${entry.detail}`));}
    if(!r.events.length)list.textContent='Nenhuma atividade registrada.';
  }catch(err){toast(err.message);}
}
async function verifyAll(){
  $('#verificationOutput').textContent='Verificando conteúdo local; bibliotecas grandes podem demorar...';
  $('#verifyFiles').disabled=true;
  try{
    const r=await api('/api/verify',{method:'POST',json:{}});
    $('#verificationOutput').textContent=r.ok?`✓ ${r.files} arquivo(s) verificados sem divergências.`:`${r.failures.length} problema(s) reportado(s):\n${r.failures.join('\n')}${r.truncated?'\nLista truncada.':''}`;
  }catch(err){$('#verificationOutput').textContent='Erro: '+err.message;}
  finally{$('#verifyFiles').disabled=false;}
}
function exportManifest(){
  const link = document.createElement('a');
  link.href = '/api/manifest/download';
  link.download = '';
  link.click();
}

async function init(){
  cats.forEach(c=>{
    const a=document.createElement('option');a.value=c.name;a.textContent=c.name;$('#categoryFilter').append(a);
    const b=document.createElement('option');b.value=c.name;b.textContent=c.name;$('#uploadCategory').append(b);
  });
  $all('[data-page]').forEach(el=>el.addEventListener('click',()=>showPage(el.dataset.page)));
  $all('[data-go]').forEach(el=>el.addEventListener('click',()=>showPage(el.dataset.go)));
  window.addEventListener('hashchange', () => {
    if (session && location.hash === '#settings') showPage('settings');
  });
  $('#togglePassword').addEventListener('click',()=>revealPassword($('#loginPassword').type==='password'));
  $('#loginForm').addEventListener('submit',login);
  $('#logout').addEventListener('click',async()=>{
    try { await api('/api/logout',{method:'POST'}); }
    catch { if(session) toast('Não foi possível encerrar a sessão. Confira a conexão e tente novamente.'); return; }
    session=null; $('#loginUsername').value=''; showAuth();
  });
  $('#searchInput').addEventListener('input', () => {
    clearTimeout(searchTimer);
    filePage = 1;
    startLibraryLoading();
    searchTimer = setTimeout(() => loadFiles(), 250);
  });
  $('#categoryFilter').addEventListener('change', () => loadFiles(1));
  $('#filesPrevious').addEventListener('click', () => loadFiles(filePage - 1));
  $('#filesNext').addEventListener('click', () => loadFiles(filePage + 1));
  $('#viewGrid').addEventListener('click',()=>switchView(true));
  $('#viewList').addEventListener('click',()=>switchView(false));
  switchView(true);
  $('#uploadButton').addEventListener('click', () => {
    $('#uploadModal').hidden = false;
    $('#uploadFiles').focus();
  });
  $('#closeUpload').addEventListener('click',cancelUpload);
  $('#cancelUpload').addEventListener('click',cancelUpload);
  $('#uploadForm').addEventListener('submit',uploadFiles);
  $('#uploadFiles').addEventListener('change', event => setUploadSelection(event.currentTarget.files));
  $('#uploadModal').addEventListener('keydown', event => {
    if (event.key === 'Escape') cancelUpload();
  });
  $('#dropzone').addEventListener('dragover', event => {
    event.preventDefault();
    if (!uploadController) event.currentTarget.classList.add('dragging');
  });
  $('#dropzone').addEventListener('dragleave',e=>e.currentTarget.classList.remove('dragging'));
  $('#dropzone').addEventListener('drop', event => {
    event.preventDefault();
    event.currentTarget.classList.remove('dragging');
    if (uploadController || !event.dataTransfer.files.length) return;
    $('#uploadFiles').files = event.dataTransfer.files;
    setUploadSelection($('#uploadFiles').files);
  });
  $('#menuBtn').addEventListener('click',()=>{
    const open = !$('#sidebar').classList.contains('open');
    toggleMenu(open);
    if (open) ($('#sidebar [aria-current="page"]') || $('#sidebar .nav-link'))?.focus();
  });
  $('#r5MenuClose').addEventListener('click', () => { toggleMenu(false); $('#menuBtn').focus(); });
  window.matchMedia('(max-width:850px)').addEventListener('change', () => toggleMenu(false));
  $('#sidebar').addEventListener('keydown', event => {
    if (!$('#sidebar').classList.contains('open') || event.key !== 'Tab') return;
    const items = [...$('#sidebar').querySelectorAll('button')].filter(node => node.getClientRects().length && !node.disabled);
    const first = items[0], last = items[items.length - 1];
    if ((event.shiftKey && document.activeElement === first) || (!event.shiftKey && document.activeElement === last)) {
      event.preventDefault();
      (event.shiftKey ? last : first).focus();
    }
  });
  $('#navScrim').addEventListener('click',()=>{toggleMenu(false);$('#menuBtn').focus();});
  document.addEventListener('keydown', event=>{
    if(event.key==='Escape' && $('#sidebar').classList.contains('open')){
      toggleMenu(false);
      $('#menuBtn').focus();
    }
  });
  $('#refreshDiagnostic').addEventListener('click',loadDiagnostics);
  $('#verifyFiles').addEventListener('click',verifyAll);
  $('#exportManifest').addEventListener('click',exportManifest);
  try{const me=await api('/api/me');session=me.session;if(session)await showApp();else showAuth();}catch{showAuth();}
}
init();

window.survivalQrMatrix = value => {
  const encoder = qrcode(0, 'M');
  encoder.addData(value);
  encoder.make();
  const count = encoder.getModuleCount();
  return Array.from({length:count}, (_, row) =>
    Array.from({length:count}, (_, column) => encoder.isDark(row, column)));
};
