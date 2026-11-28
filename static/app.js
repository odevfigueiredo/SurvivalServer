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
const FILES_PAGE_SIZE = 50;
let filePage = 1;
let fileRequest = null;
let searchTimer = null;
let uploadController = null;
let pendingUpload = [];
let uploadedCount = 0;
let libraryGridView = true;
let previewBatch = null;

const PREVIEW_TYPES = new Set(['image/png', 'image/jpeg', 'image/webp', 'image/gif']);
const PREVIEW_MAX_BYTES = 8 * 1024 ** 2;
const PDF_PREVIEW_MAX_BYTES = 128 * 1024 ** 2;
const VIEW_TYPES = new Set([
  ...PREVIEW_TYPES, 'application/pdf', 'video/mp4', 'video/webm',
  'audio/mpeg', 'audio/mp4', 'audio/ogg', 'text/plain',
]);

const NAS_SERVICES = [
  {name: 'Jellyfin', description: 'Filmes, séries e músicas', icon: '▶', port: 8445, installed: true},
  {name: 'SurvivalServer', description: 'Biblioteca e plano familiar', icon: '▤', page: 'library', installed: true},
  {name: 'Cockpit', description: 'Administração do Raspberry Pi', icon: '⌘', port: 9090, admin: true, installed: true},
  {name: 'Netdata', description: 'Monitoramento e desempenho', icon: '⌁', port: 8443, admin: true, installed: true},
  {name: 'Portainer', description: 'Administração de containers', icon: '▦', port: 8444, admin: true, installed: true},
  {name: 'File Browser', description: 'Gerenciamento de arquivos', icon: '▣', port: 8447, admin: true},
  {name: 'Kavita', description: 'Livros, PDFs e quadrinhos', icon: '▥', port: 8448},
  {name: 'Galeria privada', description: 'Fotos e vídeos pessoais', icon: '▧', port: 8449, admin: true},
  {name: 'Kiwix', description: 'Enciclopédias offline', icon: '◈', port: 8450},
  {name: 'Syncthing', description: 'Sincronização de dispositivos', icon: '↻', port: 8451, admin: true},
];

function serviceCard(service) {
  const card = text('article', 'nas-service-card', '');
  const head = text('div', 'nas-service-top', '');
  const icon = text('span', 'nas-service-icon', service.icon);
  icon.setAttribute('aria-hidden', 'true');
  const status = text(
    'span',
    service.installed ? 'nas-service-state installed' : 'nas-service-state',
    service.installed ? 'Instalado' : 'Planejado',
  );
  head.append(icon, status);
  card.append(head, text('h3', '', service.name), text('p', '', service.description));

  if (service.page) {
    card.append(btn('Abrir biblioteca', () => showPage(service.page)));
  } else if (service.installed) {
    const url = new URL('/', location.origin);
    url.protocol = 'https:';
    url.port = String(service.port);
    const link = text('a', 'file-action', 'Abrir serviço ↗');
    link.href = url.href;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.setAttribute('aria-label', 'Abrir ' + service.name + ' em nova aba');
    card.append(link);
  }
  return card;
}

function drawServices() {
  const services = NAS_SERVICES.filter(service => !service.admin || session?.role === 'admin');
  $('#homeServices').replaceChildren(...services.filter(service => service.installed).map(serviceCard));
  $('#allServices').replaceChildren(...services.map(serviceCard));
}

function stopPreviews() {
  if (!previewBatch) return;
  const {controller, observer, images} = previewBatch;
  previewBatch = null;
  controller.abort();
  observer.disconnect();
  for (const [cover, {image, url}] of images) {
    URL.revokeObjectURL(url);
    image.remove();
    cover.classList.remove('has-preview');
  }
  images.clear();
}

async function previewBlob(response) {
  const type = response.headers.get('Content-Type')?.split(';', 1)[0].trim().toLowerCase();
  const length = Number(response.headers.get('Content-Length'));
  if (!response.ok || !PREVIEW_TYPES.has(type) || length > PREVIEW_MAX_BYTES) {
    await response.body?.cancel();
    return null;
  }
  if (!response.body) return null;
  const reader = response.body.getReader();
  try {
    const chunks = [];
    let size = 0;
    for (;;) {
      const {done, value} = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > PREVIEW_MAX_BYTES) {
        await reader.cancel();
        return null;
      }
      chunks.push(value);
    }
    return size ? new Blob(chunks, {type}) : null;
  } finally {
    reader.releaseLock();
  }
}

async function loadPreview(cover, batch) {
  const {signal} = batch.controller;
  const options = {signal, credentials: 'same-origin', cache: 'no-store', mode: 'same-origin', redirect: 'error'};
  try {
    let response = await fetch(cover.dataset.previewUrl, options);
    if (response.status === 429) {
      await response.body?.cancel();
      await new Promise(resolve => setTimeout(resolve, 500));
      if (signal.aborted) return;
      response = await fetch(cover.dataset.previewUrl, options);
    }
    if (response.status === 401 && session === batch.session) {
      session = null;
      showAuth();
      return;
    }
    const blob = await previewBlob(response);
    if (!blob || signal.aborted || !cover.isConnected) return;

    const image = document.createElement('img');
    const url = URL.createObjectURL(blob);
    image.alt = '';
    image.decoding = 'async';
    batch.images.set(cover, {image, url});
    image.addEventListener('load', () => {
      if (!signal.aborted) cover.classList.add('has-preview');
    }, {once: true});
    image.addEventListener('error', () => {
      if (batch.images.delete(cover)) URL.revokeObjectURL(url);
      image.remove();
    }, {once: true});
    image.src = url;
    cover.append(image);
  } catch {
    // O formato continua visível quando a miniatura estiver indisponível.
  }
}

async function loadVisiblePreviews(batch) {
  if (batch.loading) return;
  batch.loading = true;
  try {
    while (!batch.controller.signal.aborted && batch.queue.length) {
      const cover = batch.queue.shift();
      if (cover.isConnected) await loadPreview(cover, batch);
    }
  } finally {
    batch.loading = false;
  }
}

function watchPreviews() {
  const list = $('#filesList');
  if (!session || !libraryGridView || previewBatch || !('IntersectionObserver' in window)
      || !$('#page-library').classList.contains('active') || list.getAttribute('aria-busy') === 'true') return;
  const covers = list.querySelectorAll('.nas-preview[data-preview-url]');
  if (!covers.length) return;

  const batch = {session, controller: new AbortController(), queue: [], images: new Map(), loading: false};
  batch.observer = new IntersectionObserver(entries => {
    if (batch.controller.signal.aborted) return;
    for (const {isIntersecting, target} of entries) {
      if (!isIntersecting) continue;
      batch.observer.unobserve(target);
      batch.queue.push(target);
    }
    loadVisiblePreviews(batch);
  }, {rootMargin: '80px'});
  previewBatch = batch;
  covers.forEach(cover => batch.observer.observe(cover));
}

function switchLibraryView(grid) {
  if (grid === libraryGridView) return;
  libraryGridView = grid;
  $('#filesList').classList.toggle('nas-grid', grid);
  $('#viewGrid').setAttribute('aria-pressed', String(grid));
  $('#viewList').setAttribute('aria-pressed', String(!grid));
  if (grid) watchPreviews();
  else stopPreviews();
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
function showAuth(){
  clearTimeout(searchTimer);
  fileRequest?.abort();
  uploadController?.abort();
  stopPreviews();
  $('#shell').hidden=true;
  toggleMenu(false);
  $('#filesList').replaceChildren();
  $('#homeServices').replaceChildren();
  $('#allServices').replaceChildren();
  document.dispatchEvent(new Event('survival:logout'));
  if (!$('#uploadModal').hidden) closeUploadModal();
  $('#loginScreen').hidden=false;
  $('#loginPassword').value='';
}
async function showApp(){
  $('#loginScreen').hidden=true; $('#shell').hidden=false;
  $('#username').textContent=session.username; $('#userrole').textContent=session.role==='admin'?'Administrador':'Somente leitura';
  $('#avatar').textContent=session.username.slice(0,1).toUpperCase();
  $all('.admin-only').forEach(el=>el.hidden=session.role!=='admin');
  drawServices();
  showPage('home', false);
  await refresh();
}
async function refresh(){
  const refreshSession = session;
  try{
    const stats = await api('/api/stats');
    if (session !== refreshSession) return;
    currentStats = stats;
    drawDashboard();
    await loadFiles();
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
  $('#sidebar').classList.toggle('open', open);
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
  $('#breadcrumb').textContent={home:'INÍCIO',services:'SERVIÇOS DO NAS',library:'BIBLIOTECA',emergency:'PLANO FAMILIAR',health:'INTEGRIDADE',guide:'ACESSO NA REDE',accounts:'CONTAS'}[page]||page;
  toggleMenu(false);
  if(page==='library') loadFiles();
  else stopPreviews();
  if(page==='emergency') loadEmergency();
  if(page==='health' && session?.role==='admin') loadDiagnostics();
  if(page==='guide') document.dispatchEvent(new CustomEvent('survival:network-open'));
  if(page==='accounts') document.dispatchEvent(new CustomEvent('survival:accounts-open'));
  if (moveFocus) {
    const heading = target.querySelector('h1');
    heading.tabIndex = -1;
    heading.focus({preventScroll:true});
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
  stopPreviews();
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
    page_size: FILES_PAGE_SIZE,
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
    $('#filesList').replaceChildren(...data.files.map(fileCard));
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
    $('#filesList').replaceChildren();
    $('#resultCount').textContent = '';
    $('#filesPagination').hidden = true;
    $('#libraryNotice').textContent = `Não foi possível carregar a biblioteca. ${err.message}`;
    $('#libraryNotice').hidden = false;
  } finally {
    if (fileRequest === controller && !controller.signal.aborted) {
      fileRequest = null;
      $('#filesList').setAttribute('aria-busy', 'false');
      watchPreviews();
    }
  }
}

function fileCard(file) {
  const card = text('article', 'file-card', '');
  const viewable = VIEW_TYPES.has(file.mime);
  const filePath = '/api/files/' + encodeURIComponent(file.id);
  const cover = text(viewable ? 'button' : 'div', 'nas-preview', '');
  const dot = file.filename.lastIndexOf('.');
  const type = dot > 0 ? file.filename.slice(dot + 1).toUpperCase().slice(0, 6) : '';
  cover.append(text('span', 'nas-file-type', type || 'ARQ'));
  if (viewable) {
    cover.type = 'button';
    cover.setAttribute('aria-label', 'Visualizar ' + file.filename);
    cover.addEventListener('click', () => window.open(filePath + '/view', '_blank', 'noopener'));
  } else {
    cover.setAttribute('aria-hidden', 'true');
  }
  if (file.mime === 'application/pdf' && file.size > 0 && file.size <= PDF_PREVIEW_MAX_BYTES) {
    cover.dataset.previewUrl = filePath + '/preview';
  } else if (PREVIEW_TYPES.has(file.mime) && file.size > 0 && file.size <= PREVIEW_MAX_BYTES) {
    cover.dataset.previewUrl = filePath + '/view';
  }

  const info = text('div', 'file-info', '');
  info.append(
    text('h3', '', file.filename),
    text('p', '', file.description || file.category),
    text('small', '', `${file.category} · ${formatBytes(file.size)} · ${new Date(file.created_at * 1000).toLocaleDateString('pt-BR')}`),
  );
  const actions = text('div', 'file-controls', '');
  if (viewable) {
    actions.append(btn('Visualizar', () => window.open(filePath + '/view', '_blank', 'noopener')));
  }
  const link = text('a', 'file-action', '↓ Baixar');
  link.href = filePath + '/download';
  link.download = file.filename;
  actions.append(link);
  if (file.external) actions.append(text('small', 'nas-external-label', 'Acervo externo · somente leitura'));
  if (session.role === 'admin' && !file.external) {
    actions.append(btn('Editar', () => editFile(file)));
    actions.append(btn('Excluir', () => deleteFile(file), 'file-action danger'));
  }
  card.append(cover, info, actions);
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
async function login(event){
  event.preventDefault(); const button=$('#loginForm button[type=submit]');button.disabled=true;$('#loginError').hidden=true;
  try{
    await api('/api/login',{method:'POST',json:{username:$('#loginUsername').value.trim(),password:$('#loginPassword').value}});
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
async function exportManifest(){
  try{
    const data=await api('/api/manifest');
    const file=new Blob([JSON.stringify(data,null,2)],{type:'application/json'});
    const url=URL.createObjectURL(file);const a=document.createElement('a');a.href=url;a.download='survival_manifesto_'+new Date().toISOString().slice(0,10)+'.json';a.click();
    setTimeout(()=>URL.revokeObjectURL(url),2000);
  }catch(err){toast(err.message);}
}

async function init(){
  cats.forEach(c=>{
    const a=document.createElement('option');a.value=c.name;a.textContent=c.name;$('#categoryFilter').append(a);
    const b=document.createElement('option');b.value=c.name;b.textContent=c.name;$('#uploadCategory').append(b);
  });
  $all('[data-page]').forEach(el=>el.addEventListener('click',()=>showPage(el.dataset.page)));
  $all('[data-go]').forEach(el=>el.addEventListener('click',()=>showPage(el.dataset.go)));
  $('#loginForm').addEventListener('submit',login);
  $('#logout').addEventListener('click',async()=>{try{await api('/api/logout',{method:'POST'});}catch{}session=null;showAuth();});
  $('#searchInput').addEventListener('input', () => {
    clearTimeout(searchTimer);
    filePage = 1;
    startLibraryLoading();
    searchTimer = setTimeout(() => loadFiles(), 250);
  });
  $('#categoryFilter').addEventListener('change', () => loadFiles(1));
  $('#filesPrevious').addEventListener('click', () => loadFiles(filePage - 1));
  $('#filesNext').addEventListener('click', () => loadFiles(filePage + 1));
  $('#viewGrid').addEventListener('click', () => switchLibraryView(true));
  $('#viewList').addEventListener('click', () => switchLibraryView(false));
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
    if (open) $('#sidebar [aria-current="page"]').focus();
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
