'use strict';

(() => {
  const byId = id => document.getElementById(id);
  const pages = {
    home: ['Início', 'home'], apps: ['Aplicativos', 'grid'], plugins: ['Survival Hub', 'plugin'],
    modes: ['Modos operacionais', 'sliders'], settings: ['Configurações e aparência', 'settings'],
    library: ['Biblioteca', 'book'], emergency: ['Plano familiar', 'people'], guide: ['Rede e acesso', 'network'],
    services: ['Atalhos NAS anteriores', 'link'], 'ruby-legacy': ['Painel Ruby clássico', 'screen'],
    accounts: ['Contas e permissões', 'people', true], backups: ['Backups', 'archive', true],
    health: ['Diagnóstico e integridade', 'shield', true],
  };
  const assets = new Set(['home','backup','books','containers','files','knowledge','maps','monitor',
    'music','network','photos','security','settings','share','sync','video']);
  const widgetLabels = {memory:'Memória RAM', temperature:'Temperatura', uptime:'Tempo ligado',
    storage:'Armazenamento', backup:'Último backup', cpu:'CPU', swap:'Swap', disk_io:'Atividade do disco'};
  const statusLabels = {running:'Em execução', stopped:'Parado', failed:'Falha', listening:'Porta ativa',
    configured:'Configurado', unknown:'Sem verificação'};
  const coreApps = [
    ['library','Biblioteca','Arquivos e enciclopédias','knowledge'],
    ['emergency','Plano familiar','Contatos e planejamento','security'],
    ['guide','Acesso na rede','Endereços e conexão local','network'],
  ];
  const defaults = {theme:'ruby', density:'normal', icons:'medium', font:'system', animation:true,
    layout:'grid', sidebar:'expanded', wallpaper:'plain', accent:'ruby', widget_size:'normal',
    widgets:['memory','storage','backup']};

  let appearance = defaults;
  let dashboard = null;
  let registry = null;
  let plugins = null;
  let active = '';
  let generation = 0;
  let timer;
  let currentDialog;
  let pageQuery = '';
  let appFilter = 'all';
  let recent = [];
  let dragging = null;
  let fieldIndex = 0;
  const isAdmin = () => session?.role === 'admin';

  function element(tag, cls, value) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (value !== undefined) node.textContent = value;
    return node;
  }

  function icon(name) {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    const use = document.createElementNS(svg.namespaceURI, 'use');
    svg.classList.add('r5-symbol');
    svg.setAttribute('aria-hidden', 'true');
    use.setAttribute('href', '/vendor/ruby5-icons.svg#' + name);
    svg.append(use);
    return svg;
  }

  function appIcon(key, fallback = 'grid') {
    if (assets.has(key)) {
      const img = element('img');
      img.src = '/ruby-icons/' + key + '.webp';
      img.alt = '';
      img.width = 56;
      img.height = 56;
      return img;
    }
    const box = element('span', 'r5-app-icon');
    box.append(icon(fallback));
    return box;
  }

  function button(label, handler, variant = '', symbol, iconOnly = false) {
    const node = element('button', 'r5-button ' + variant);
    node.type = 'button';
    if (symbol) node.append(icon(symbol));
    if (iconOnly) {
      node.title = label;
      node.setAttribute('aria-label', label);
    } else {
      node.append(label);
    }
    node.addEventListener('click', handler);
    return node;
  }

  function row(...items) {
    const node = element('div', 'r5-row');
    node.append(...items);
    return node;
  }

  function heading(label, ...actions) {
    const node = element('div', 'r5-bar');
    node.append(element('h2', '', label), ...actions);
    return node;
  }

  function section(label, content, ...actions) {
    const node = element('section', 'r5-section');
    node.append(heading(label, ...actions), content);
    return node;
  }

  function feedback(container, message, error = false) {
    const notice = element('p', 'r5-status' + (error ? ' r5-error' : ''), message);
    notice.setAttribute('role', error ? 'alert' : 'status');
    container.replaceChildren(notice);
  }

  function field(label, control) {
    const node = element('label', 'r5-field');
    const caption = element('span', '', label);
    caption.id = 'r5FieldLabel' + (++fieldIndex);
    control.setAttribute('aria-labelledby', caption.id);
    node.append(caption, control);
    return node;
  }

  function input(type, value = '') {
    const node = element('input');
    node.type = type;
    if (type !== 'file') node.value = value;
    return node;
  }

  function checkbox(label, value) {
    const node = input('checkbox');
    node.checked = value;
    const wrap = element('label', 'r5-row');
    wrap.append(node, element('span', '', label));
    return {node, wrap};
  }

  function select(options, value) {
    const node = element('select');
    for (const [key, label] of Object.entries(options)) {
      const option = element('option', '', label);
      option.value = key;
      node.append(option);
    }
    node.value = value;
    return node;
  }

  function modal(title) {
    currentDialog?.close();
    const previous = document.activeElement;
    const dialog = element('dialog', 'r5 r5-dialog');
    const head = heading(title, button('Fechar', () => dialog.close(), 'r5-text-button', 'x', true));
    head.firstElementChild.id = 'r5DialogTitle';
    dialog.setAttribute('aria-labelledby', 'r5DialogTitle');
    const content = element('div', 'r5-stack');
    dialog.append(head, content);
    document.body.append(dialog);
    dialog.addEventListener('close', () => {
      dialog.remove();
      if (currentDialog === dialog) {
        currentDialog = null;
        if (previous?.isConnected) previous.focus({preventScroll:true});
      }
    });
    dialog.addEventListener('keydown', event => {
      if (event.key === 'Escape') {
        event.preventDefault();
        event.stopPropagation();
        dialog.close();
      }
    });
    currentDialog = dialog;
    dialog.showModal();
    return {dialog, content};
  }

  function confirmAction(title, message, label, callback) {
    const {dialog, content} = modal(title);
    const status = element('div');
    const action = button(label, async () => {
      action.disabled = true;
      try { await callback(); dialog.close(); }
      catch (err) { feedback(status, err.message, true); action.disabled = false; }
    }, 'r5-primary');
    content.append(element('p', 'r5-muted', message), row(action,
      button('Cancelar', () => dialog.close())), status);
  }

  async function call(area, action = 'snapshot', body) {
    const owner = session;
    const result = await api('/api/v1/' + area + '/' + action, body === undefined ?
      {signal: AbortSignal.timeout(12000)} : {method:'POST', json:body});
    if (owner !== session) throw new Error('A sessão mudou. Abra a área novamente.');
    return result;
  }

  function norm(text) {
    return (text || '').normalize('NFD').replace(/\p{Diacritic}/gu, '').toLocaleLowerCase('pt-BR');
  }

  function usableUrl(value) {
    if (!value) return null;
    try {
      const url = new URL(value);
      return ['https:', 'http:'].includes(url.protocol) && !url.username && !url.password ? url : null;
    } catch { return null; }
  }

  function knownApps() {
    return nasServices.filter(([,,,port, admin]) => serviceIsVisible(port) && (!admin || isAdmin()))
      .map(([name, description,,port], index) => ({
        id:'legacy-' + port, name, description, url:serviceUrl(port), category:'Atalhos NAS',
        icon:({8454:'network',8445:'video',8452:'music',8446:'home',9090:'monitor',8443:'monitor',
          8444:'containers',8447:'files',8448:'books',8449:'photos',8450:'knowledge',8451:'sync'})[port],
        status:'configured', origin:'legacy', open_mode:'new', order:index,
      }));
  }

  function visibleApps() {
    return (registry?.apps || []).filter(app => !app.hidden && !app.hidden_for_user);
  }

  function visit(app) {
    if (!session) return;
    recent = [app.id, ...recent.filter(id => id !== app.id)].slice(0, 8);
    try { localStorage.setItem('ruby5-recent:' + session.username, JSON.stringify(recent)); } catch {}
  }

  function paintAppearance(value) {
    appearance = value;
    const data = document.documentElement.dataset;
    for (const [key, target] of Object.entries({theme:'r5Theme', density:'r5Density', icons:'r5Icons',
      font:'r5Font', animation:'r5Motion', sidebar:'r5Sidebar', wallpaper:'r5Wallpaper', accent:'r5Accent'})) {
      data[target] = value[key];
    }
  }

  function tile(name, description, visual, page) {
    const card = element('button', 'r5-tile r5-tile-button');
    card.type = 'button';
    card.addEventListener('click', () => showPage(page));
    card.append(appIcon(visual), element('strong', '', name), element('small', '', description));
    return card;
  }

  function metric(key) {
    const now = Date.now() / 1000;
    const cached = dashboard?.metrics || {};
    const ops = dashboard?.operations || {};
    const kernel = dashboard?.kernel || {};
    const source = ['backup','storage'].includes(key) ? cached : {...cached,...kernel};
    const stamp = key === 'backup' ? (ops.backup?.timestamp || ops.timestamp) : source.timestamp;
    let value = '';
    if (key === 'memory') {
      const memory = source.ram || source.memory;
      if (Number.isFinite(memory?.available) && Number.isFinite(memory?.total) && memory.total > 0) {
        value = Math.round(100 * (1 - memory.available / memory.total)) + '% em uso';
      } else if (Number.isFinite(memory?.used)) {
        value = formatBytes(memory.used) + ' em uso';
      }
    }
    if (key === 'temperature' && Number.isFinite(source.temperature)) value = source.temperature + ' °C';
    if (key === 'uptime' && Number.isFinite(source.uptime)) value = Math.floor(source.uptime / 3600) + ' h';
    if (key === 'storage' && Number.isFinite(cached.disk?.free)) value = formatBytes(cached.disk.free) + ' livres';
    if (key === 'backup' && ops.backup) value = ({ok:'Concluído',running:'Em andamento',failed:'Falha',error:'Falha'})[ops.backup.state] || '';
    if (key === 'cpu' && Number.isFinite(kernel.cpu_percent)) value = kernel.cpu_percent + '% em uso';
    if (key === 'swap' && Number.isFinite(kernel.swap?.total)) value = kernel.swap.total ?
      formatBytes(kernel.swap.used) + ' em uso' : 'Desativado';
    if (key === 'disk_io' && kernel.disk_io) value = kernel.disk_io.in_flight ? 'I/O em andamento' :
      (kernel.disk_io.idle_observed_seconds == null ? 'I/O sem histórico' :
        'Sem I/O observado há ' + kernel.disk_io.idle_observed_seconds + ' s');
    const date = Number.isFinite(stamp) && Math.abs(now - stamp) < 1e10 ? new Date(stamp * 1000) : null;
    const hint = key === 'disk_io' && kernel.disk_io ? 'Estado de energia não confirmado' : date ? (Math.abs(now - stamp) > 900 ? 'Cache desatualizado' : 'Leitura em cache') + ' · ' + date.toLocaleTimeString('pt-BR')
      : 'Sem leitura disponível';
    const card = element('article', 'r5-card r5-metric');
    card.append(row(icon({memory:'cpu',temperature:'heat',uptime:'clock',storage:'disk',backup:'archive',cpu:'cpu',swap:'cpu',disk_io:'disk'}[key]),
      element('small','',widgetLabels[key])), element('strong','r5-value', value || '—'), element('small','',hint));
    return card;
  }

  function renderHome() {
    const root = byId('r5Dashboard');
    byId('r5Title').textContent = portalSettings.name;
    byId('r5Greeting').textContent = 'Olá, ' + session.username + '.';
    byId('r5ActiveMode').replaceChildren(icon('sliders'), dashboard?.profile?.name || 'Modos operacionais');
    const grid = element('div', 'r5-apps');
    const favs = visibleApps().filter(app => app.favorite);
    const quick = favs.length ? favs : visibleApps().slice(0, 3);
    grid.append(...coreApps.map(([page,name,description,visual]) => tile(name,description,visual,page)));
    for (const app of quick.slice(0, 5)) grid.append(appCard(app, true));
    if (!quick.length) grid.append(tile('Aplicativos','Gerencie os atalhos locais','containers','apps'));
    root.replaceChildren(heading('Acesso rápido', button('Todos os aplicativos', () => showPage('apps'),
      'r5-text-button','link')), grid);
    if (isAdmin() && appearance.widgets.length) {
      const wrap = element('div', appearance.widget_size === 'wide' ? 'r5-layout-wide' : '');
      const metrics = element('div','r5-grid r5-metrics');
      metrics.append(...appearance.widgets.map(metric));
      wrap.append(metrics);
      root.append(section('Estado do servidor', wrap,button('Atualizar métricas', () => updateDashboard().catch(err => toast(err.message)), 'r5-text-button')));
    }
    const opened = recent.map(id => visibleApps().find(app => app.id === id) || knownApps().find(app => app.id === id)).filter(Boolean);
    if (opened.length) {
      const latest = element('div', 'r5-apps');
      latest.append(...opened.slice(0, 5).map(app => appCard(app, true)));
      root.append(section('Recentes', latest));
    }
    root.setAttribute('aria-busy', 'false');
  }

  function appCard(app, compact = false) {
    const card = element('article', 'r5-tile');
    const href = usableUrl(app.url);
    const title = element(href ? 'a' : 'div', 'r5-app-open');
    title.append(element('strong','r5-app-title',app.name));
    if (!compact && app.description) title.append(element('small','',app.description));
    if (href) {
      title.href = href.href;
      if (app.open_mode !== 'same') title.target = '_blank';
      title.rel = 'noopener noreferrer';
      title.addEventListener('click', () => visit(app));
    }
    card.append(appIcon(app.icon), title);
    if (!compact) card.append(element('small', '', statusLabels[app.status] || 'Sem verificação'));
    if (!compact && app.origin !== 'legacy') {
      card.append(row(button('Opções de ' + app.name, () => appDetails(app),'r5-text-button','dots',true)));
      if (isAdmin() && appFilter === 'all' && !pageQuery) {
        card.draggable = true;
        card.addEventListener('dragstart', event => {
          dragging = app.id;
          event.dataTransfer.effectAllowed = 'move';
          event.dataTransfer.setData('text/plain', String(app.id));
        });
        card.addEventListener('dragend', () => { dragging = null; });
        card.addEventListener('dragover', event => {
          if (dragging && dragging !== app.id) { event.preventDefault(); card.dataset.dragOver = 'true'; }
        });
        card.addEventListener('dragleave', () => { delete card.dataset.dragOver; });
        card.addEventListener('drop', event => {
          event.preventDefault();
          delete card.dataset.dragOver;
          if (dragging && dragging !== app.id) moveApp(dragging, app.id).catch(err => toast(err.message));
          dragging = null;
        });
      }
    }
    return card;
  }

  async function moveApp(source, target) {
    const ids = registry.apps.map(app => app.id);
    const to = ids.indexOf(target);
    if (to < 0 || !ids.includes(source)) return;
    ids.splice(ids.indexOf(source), 1);
    ids.splice(to, 0, source);
    await appAction('reorder', {ids});
  }

  async function appAction(action, body) {
    const epoch = generation;
    const owner = session;
    const result = await call('apps', action, body);
    if (epoch !== generation || owner !== session) return;
    registry = result;
    if (active === 'apps') renderApps();
  }

  function appDetails(app) {
    const {dialog, content} = modal(app.name);
    const status = element('div');
    const run = (action, args) => async () => {
      try { await appAction(action, args); dialog.close(); }
      catch (err) { feedback(status, err.message, true); }
    };
    const actions = row(
      button(app.favorite ? 'Remover dos favoritos' : 'Favoritar', run('favorite',{id:app.id,favorite:!app.favorite}), '', 'star'),
      button(app.hidden ? 'Mostrar' : 'Ocultar', run('hide',{id:app.id,hidden:!app.hidden})));
    const address = usableUrl(app.url);
    if (address) {
      const link = element('a','r5-button','Abrir');
      link.href = address.href;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      actions.prepend(link);
      actions.append(button('Copiar endereço', async () => {
        try { await navigator.clipboard.writeText(address.href); feedback(status,'Endereço copiado.'); }
        catch { feedback(status,'Selecione e copie o endereço mostrado abaixo.'); }
      }));
    }
    const alternate = usableUrl(app.alternate_url);
    if (alternate) {
      const link = element('a','r5-button','Abrir endereço alternativo');
      link.href = alternate.href;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      actions.append(link);
    }
    if (isAdmin()) {
      actions.append(button('Editar', () => editApp(app)), button('Duplicar', run('duplicate',{id:app.id})),
        button('Remover atalho', () => confirmAction('Remover atalho', 'O aplicativo e seus dados serão preservados.',
          'Remover atalho', () => appAction('remove',{id:app.id}))));
      const ordered = registry.apps.map(item => item.id);
      const index = ordered.indexOf(app.id);
      if (index > 0) actions.append(button('Mover antes', async () => {
        try { await moveApp(app.id, ordered[index - 1]); dialog.close(); } catch (err) { feedback(status, err.message, true); }
      }));
      if (index < ordered.length - 1) actions.append(button('Mover depois', async () => {
        try { await moveApp(app.id, ordered[index + 1]); dialog.close(); } catch (err) { feedback(status, err.message, true); }
      }));
    }
    content.append(element('p','r5-muted',app.description), element('p','r5-prose', address?.href || 'Sem endereço web confirmado.'),
      element('small','r5-muted', (app.category || 'Geral') + ' · ' + (statusLabels[app.status] || 'Sem verificação')), actions,status);
  }

  function editApp(app = {}) {
    const {dialog, content} = modal(app.id ? 'Editar atalho' : 'Novo atalho');
    const form = element('form', 'r5-stack');
    const name = input('text',app.name || '');
    name.required = true;
    name.maxLength = 80;
    const url = input('url',app.url || '');
    const alternate = input('url',app.alternate_url || '');
    const category = input('text',app.category || 'Geral');
    const description = input('text',app.description || '');
    const members = input('text',(app.users || []).join(', '));
    const open = select({new:'Nova aba',same:'Mesma aba'},app.open_mode || 'new');
    const restricted = checkbox('Restringir a administradores e às contas informadas', app.restricted || false);
    const fields = element('div','r5-grid');
    fields.append(field('Nome',name),field('Categoria',category),field('Endereço HTTP ou HTTPS',url),
      field('Endereço alternativo',alternate),field('Abertura',open),field('Contas permitidas, separadas por vírgula',members));
    const visual = element('details','r5-details');
    visual.append(element('summary','','Selecionar ícone'));
    const picks = row();
    const icons = ['', ...assets];
    const iconFilter = input('search');
    iconFilter.placeholder = 'Filtrar ícones';
    let chosen = app.icon || '';
    const labels = {home:'Portal',backup:'Backup',books:'Livros',containers:'Contêineres',files:'Arquivos',
      knowledge:'Enciclopédias',maps:'Mapas',monitor:'Monitoramento',music:'Música',network:'Rede',
      photos:'Fotos',security:'Segurança',settings:'Configurações',share:'Compartilhamento',sync:'Sincronização',video:'Vídeo'};
    function drawIcons() {
      picks.replaceChildren();
      for (const key of icons.filter(key => norm(labels[key] || 'Genérico').includes(norm(iconFilter.value)))) {
        const option = button(labels[key] || 'Genérico', () => { chosen = key; drawIcons(); }, 'r5-pick');
        option.setAttribute('aria-pressed', String(key === chosen));
        option.prepend(appIcon(key));
        picks.append(option);
      }
    }
    iconFilter.addEventListener('input',drawIcons);
    drawIcons();
    visual.append(field('Pesquisar no catálogo local',iconFilter),picks);
    const submit = element('button','r5-button r5-primary','Salvar atalho');
    const status = element('div');
    form.append(fields,field('Descrição',description),restricted.wrap,visual,row(submit,
      button('Cancelar',() => dialog.close())),status);
    form.addEventListener('submit', async event => {
      event.preventDefault();
      submit.disabled = true;
      const payload = {name:name.value, url:url.value, alternate_url:alternate.value, category:category.value,
        description:description.value, users:members.value.split(',').map(x => x.trim()).filter(Boolean),
        open_mode:open.value, icon:chosen || 'containers', restricted:restricted.node.checked};
      if (app.id) payload.id = app.id;
      if (app.service_id) payload.service_id = app.service_id;
      try { await appAction('save',payload); dialog.close(); }
      catch (err) { feedback(status,err.message,true); }
      finally { submit.disabled = false; }
    });
    content.append(form);
  }

  function discoveryPanel() {
    const wrap = element('div','r5-stack');
    const sources = registry?.sources || [];
    const scanned = registry?.scanned_at;
    if (scanned) wrap.append(element('p','r5-muted',(registry.stale ? 'Coleta desatualizada · ' : 'Última coleta · ') +
      new Date(scanned * 1000).toLocaleString('pt-BR')));
    if (Array.isArray(sources) && sources.length) wrap.append(row(...sources.map(source =>
      element('span','r5-tag', source.name + ' · ' + ({available:'Disponível',unsupported:'Sem suporte',missing:'Ausente',unavailable:'Indisponível',stale:'Desatualizada',disabled:'Desativada'}[source.status] || source.status)))));
    const proposals = registry?.proposals || [];
    if (!proposals.length) wrap.append(element('p','r5-empty','Nenhuma sugestão pendente.'));
    for (const proposal of proposals) {
      const card = element('article','r5-card');
      card.append(element('h3','',proposal.name), element('small','',
        proposal.origin + ' · ' + ({high:'Confiança alta',medium:'Confiança média',low:'Confiança baixa'}[proposal.confidence] || proposal.confidence)));
      if (proposal.reason) card.append(element('p','r5-muted',proposal.reason));
      if (!proposal.url) card.append(element('small','','Endereço web ainda não confirmado.'));
      const saved = registry?.apps?.find(app => app.id === proposal.id);
      const candidate = saved ? {...saved, url:proposal.url} : proposal;
      card.append(row(button('Revisar atalho',() => editApp(candidate),'','plus'),
        button('Ignorar',async () => {
          try { await appAction('ignore',{service_id:proposal.service_id}); } catch(err) { toast(err.message); }
        })));
      if (proposal.endpoints?.length) {
        const list = element('ul','r5-list');
        for (const endpoint of proposal.endpoints) {
          const published = endpoint.port ? 'porta publicada ' + endpoint.port : 'sem porta publicada';
          const internal = endpoint.internal_port ? ' · interna ' + endpoint.internal_port : '';
          const item = element('li','', (endpoint.protocol || 'tcp').toUpperCase() + ' · ' + published + internal + (endpoint.host ? ' · ' + endpoint.host : '') + (endpoint.scope ? ' · ' + endpoint.scope : ''));
          if (usableUrl(endpoint.url)) item.append(' ', button('Usar este endereço', () => editApp({...candidate,url:endpoint.url})));
          list.append(item);
        }
        card.append(list);
      }
      wrap.append(card);
    }
    const inventory = registry?.inventory || [];
    if (inventory.length) {
      const details = element('details','r5-details');
      details.append(element('summary','','Inventário coletado'));
      const list = element('ul','r5-list');
      for (const item of inventory) {
        const ports = (item.endpoints || []).map(ep => {
          const published = ep.port ? ' publicada ' + ep.port : '';
          const internal = ep.internal_port ? ' interna ' + ep.internal_port : '';
          return (ep.protocol || 'tcp').toUpperCase() + published + internal;
        }).join(', ');
        const line = element('li','',item.name + ' · ' + (statusLabels[item.status] || item.status || 'Sem verificação') +
          (ports ? ' · ' + ports : '') + (item.conflict ? ' · Conflito de porta' : ''));
        if (item.ignored) line.append(' ',button('Reconsiderar',async () => {
          try { await appAction('unignore',{service_id:item.service_id}); } catch (err) { toast(err.message); }
        }));
        list.append(line);
      }
      details.append(list);
      wrap.append(details);
    }
    return wrap;
  }

  function renderApps() {
    const root = byId('r5Apps');
    const search = input('search',pageQuery);
    search.placeholder = 'Nome, categoria ou descrição';
    const status = element('div');
    const toolbar = element('div','r5-bar');
    const searchField = field('Buscar aplicativos',search);
    searchField.classList.add('r5-search-field');
    const actions = row(button('Atalhos NAS',() => showPage('services'),'r5-text-button','link'));
    if (isAdmin()) {
      const scan = button('Descobrir serviços', async () => {
        scan.disabled = true;
        feedback(status,'Consultando o inventário local…');
        try { await appAction('scan',{}); } catch (err) { feedback(status,err.message,true); }
        finally { scan.disabled = false; }
      },'','search');
      actions.prepend(button('Novo atalho',() => editApp(),'r5-primary','plus'),scan);
    }
    toolbar.append(searchField,actions);
    const filters = row();
    const grid = element('div','r5-apps');
    grid.dataset.layout = appearance.layout;
    const count = element('p','r5-results');
    count.setAttribute('role','status');
    function items() {
      const match = app => norm([app.name,app.category,app.description].join(' ')).includes(norm(pageQuery));
      const all = registry?.apps || [];
      const subset = all.filter(app => (appFilter === 'hidden' ? app.hidden :
        !app.hidden && (appFilter !== 'favorites' || app.favorite) &&
        (appFilter !== 'recent' || recent.includes(app.id))) && match(app));
      const legacy = (appFilter === 'legacy' || appFilter === 'recent' || (appFilter === 'all' && !all.length)) ? knownApps().filter(app =>
        match(app) && (appFilter !== 'recent' || recent.includes(app.id))) : [];
      const appended = subset.concat(legacy.filter(app => !subset.some(item => item.url === app.url)));
      grid.replaceChildren(...appended.map(app => appCard(app)));
      if (!appended.length) grid.append(element('p','r5-empty','Nenhum atalho nesta seleção.'));
      count.textContent = appended.length + (appended.length === 1 ? ' aplicativo' : ' aplicativos');
    }
    for (const [key,label] of Object.entries({all:'Todos',favorites:'Favoritos',recent:'Recentes',hidden:'Ocultos',legacy:'Atalhos anteriores'})) {
      const choice = button(label, () => {
        appFilter = key;
        for (const option of filters.children) option.setAttribute('aria-pressed',String(option === choice));
        items();
      },'r5-pick');
      choice.setAttribute('aria-pressed',String(key === appFilter));
      filters.append(choice);
    }
    search.addEventListener('input',() => { pageQuery = search.value; items(); });
    root.replaceChildren(toolbar,filters,status,count,grid);
    items();
    if (isAdmin()) root.append(section('Descoberta e inventário',discoveryPanel()));
    root.append(section('Recursos locais',row(...coreApps.map(([page,name]) => button(name,() => showPage(page))),
      button('Painel Ruby clássico', () => showPage('ruby-legacy')))));
  }


  function renderModes(model) {
    const root = byId('r5Modes');
    const cards = element('div','r5-grid');
    for (const [key, profile] of Object.entries(model.profiles)) {
      const card = element('article','r5-card');
      const current = key === model.active;
      card.append(element('h2','',profile.name), element('small','',
        current ? 'Perfil ativo' : (profile.monitor_seconds ? 'Monitoramento a cada ' + profile.monitor_seconds + ' s' : 'Monitoramento manual')),
        button(current ? 'Ver regras' : 'Prévia',() => profilePreview(model,key), current ? 'r5-pick' : ''));
      cards.append(card);
    }
    root.replaceChildren(element('p','r5-muted r5-results','Os modos ajustam o monitoramento e as tarefas da Ruby. Os serviços do NAS mantêm sua configuração.'),cards);
    if (model.revision > 0) root.append(section('Última transição', row(
      element('span','r5-muted',model.profiles[model.previous].name + ' → ' + model.profiles[model.active].name),
      ...(isAdmin() ? [button('Reverter', () => confirmAction('Reverter modo', 'Restaurar as regras vigentes antes da última troca.',
        'Reverter', async () => {
          const next = await call('profiles','undo',{revision:model.revision,confirm:true});
          renderModes(next);
          await updateDashboard();
        }), '', 'clock')] : []))));
  }

  function profilePreview(model, key) {
    const profile = model.profiles[key];
    const {dialog,content} = modal(profile.name);
    const status = element('div');
    const seconds = input('number',profile.monitor_seconds);
    seconds.min = '0';
    seconds.max = '300';
    seconds.required = true;
    const heavy = checkbox('Permitir descoberta, integridade e backups por esta interface',profile.allow_heavy_tasks);
    const remote = checkbox('Permitir consulta HTTPS de plugin no GitHub',profile.allow_plugin_downloads);
    const rules = key === 'custom' && isAdmin() ? [field('Intervalo de monitoramento em segundos (0 para manual)',seconds), heavy.wrap, remote.wrap] :
      [element('ul','r5-list')];
    if (rules[0].tagName === 'UL') rules[0].append(
      element('li','',profile.monitor_seconds ? 'Atualização de métricas em cache a cada ' + profile.monitor_seconds + ' s.' : 'Atualização manual das métricas. O painel aberto deixa de consultar o servidor em segundo plano.'),
      element('li','',profile.allow_heavy_tasks ? 'Descoberta, verificação e novos backups permitidos.' : 'Descoberta, verificação e novos backups pausados.'),
      element('li','',profile.allow_plugin_downloads ? 'Consulta do Hub ao GitHub quando solicitada.' : 'Instalação limitada a pacotes locais.'));
    const form = element('form','r5-stack');
    form.append(...rules, element('p','r5-muted','Operações em andamento continuam. O modo não altera serviços, timers, rede ou montagem do disco.'));
    if (isAdmin()) {
      const apply = element('button','r5-button r5-primary','Aplicar modo');
      form.append(apply);
      form.addEventListener('submit', async event => {
        event.preventDefault();
        apply.disabled = true;
        const payload = {profile:key,revision:model.revision,confirm:true};
        if (key === 'custom') payload.rules = {monitor_seconds:Number(seconds.value),
          allow_heavy_tasks:heavy.node.checked,allow_plugin_downloads:remote.node.checked};
        try {
          const next = await call('profiles','apply',payload);
          dialog.close();
          renderModes(next);
          await updateDashboard();
        } catch(err) { feedback(status,err.message,true); apply.disabled = false; }
      });
    }
    content.append(form,status);
  }

  function openPlugin(plugin) {
    const {content} = modal(plugin.page?.title || plugin.name);
    for (const part of plugin.page?.sections || []) {
      const area = element('section','r5-card');
      area.append(element('h3','',part.heading),element('p','r5-prose',part.text));
      content.append(area);
    }
  }

  function saveBundle(result) {
    const data = Uint8Array.from(atob(result.bundle), symbol => symbol.charCodeAt(0));
    const url = URL.createObjectURL(new Blob([data],{type:'application/zip'}));
    const link = element('a');
    link.download = result.filename;
    link.href = url;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }

  function pluginDetails(plugin) {
    const {dialog,content} = modal(plugin.name);
    const status = element('div');
    const actions = row();
    const audience = input('text',Array.isArray(plugin.audience) ? plugin.audience.join(', ') : '');
    const visibility = select({all:'Todos',admin:'Administradores',selected:'Contas escolhidas'},
      Array.isArray(plugin.audience) ? 'selected' : (plugin.audience || 'all'));
    const accounts = field('Contas, separadas por vírgula',audience);
    accounts.hidden = visibility.value !== 'selected';
    visibility.addEventListener('change', () => { accounts.hidden = visibility.value !== 'selected'; });
    const run = (action, extra = {}) => async () => {
      try {
        const result = await call('hub',action,{id:plugin.id,confirm:true,...extra});
        dialog.close();
        renderHub(result);
      } catch (err) {
        if (dialog.open) feedback(status,err.message,true);
        else throw err;
      }
    };
    actions.append(button(plugin.enabled ? 'Desativar' : 'Ativar',run(plugin.enabled ? 'disable' : 'enable')),
      button('Exportar pacote',async () => {
        try { saveBundle(await call('hub','export',{id:plugin.id})); } catch(err) { feedback(status,err.message,true); }
      }),button('Remover plugin',() => confirmAction('Remover plugin', 'O pacote instalado e sua revisão anterior serão excluídos do Hub.',
        'Remover plugin',run('remove'))));
    if (plugin.rollback) actions.append(button('Restaurar versão anterior',() =>
      confirmAction('Restaurar plugin','O pacote anterior substituirá a versão atual.','Restaurar',run('rollback'))));
    content.append(element('p','r5-muted',plugin.description),row(element('span','r5-tag','v' + plugin.version),
      element('span','r5-tag',plugin.license),element('span','r5-tag',plugin.verified ? 'Assinatura verificada' : 'Sem assinatura verificada')),
      element('p','r5-prose','Origem · ' + plugin.source), element('small','r5-muted','SHA-256 · ' + plugin.sha256),
      field('Quem pode abrir',visibility),accounts,button('Salvar acesso',() => {
        const value = visibility.value === 'selected' ? audience.value.split(',').map(name => name.trim()).filter(Boolean) : visibility.value;
        return run('audience',{audience:value})();
      }),actions,status);
  }

  function pluginReview(review) {
    const plugin = review.plugin;
    const {dialog,content} = modal('Revisar ' + plugin.name);
    const notice = element('div');
    const list = element('ul','r5-list');
    const permissions = plugin.permissions || [];
    for (const info of ['Versão ' + plugin.version + ' · ' + plugin.author + ' · ' + plugin.license,
      'Origem · ' + plugin.source, 'SHA-256 · ' + plugin.sha256,
      review.verified ? 'Assinatura verificada com chave confiável local.' : 'Pacote sem assinatura verificada.',
      'Permissões declaradas · ' + (permissions.map(value => value === 'page.publish' ?
        'Publicar página de texto (page.publish)' : value).join(', ') || 'nenhuma'), ...(review.issues || [])]) {
      list.append(element('li','',info));
    }
    content.append(element('p','r5-muted',plugin.description),list,notice);
    if (!review.compatible || !review.ticket) return;
    const confirm = checkbox('Autorizar instalação desta versão e deste hash',false);
    const install = button('Instalar plugin',async () => {
      install.disabled = true;
      try {
        const installed = await call('hub','install',{ticket:review.ticket, sha256:plugin.sha256,
          permissions,confirm:true});
        dialog.close();
        renderHub(installed);
      } catch (err) { feedback(notice,err.message,true); install.disabled = !confirm.node.checked; }
    },'r5-primary','plus');
    install.disabled = true;
    confirm.node.addEventListener('change',() => { install.disabled = !confirm.node.checked; });
    content.append(confirm.wrap,install);
  }

  function renderHub(model) {
    plugins = model.plugins || [];
    const root = byId('r5Hub');
    const tools = element('div','r5-stack');
    const status = element('div');
    if (isAdmin()) {
      const review = async (button, body) => {
        button.disabled = true;
        feedback(status,'Verificando manifesto e integridade…');
        try { pluginReview(await call('hub','review',body)); status.replaceChildren(); }
        catch (err) { feedback(status,err.message,true); }
        finally { button.disabled = false; }
      };
      const forms = element('div','r5-grid');
      const remote = element('form','r5-card');
      const url = input('url');
      url.required = true;
      url.placeholder = 'https://github.com/dono/repositorio';
      const submit = element('button','r5-button r5-primary','Analisar URL');
      const local = element('form','r5-card');
      const bundle = input('file');
      bundle.accept = '.survivalplugin,application/zip';
      bundle.required = true;
      const inspect = element('button','r5-button','Analisar pacote');
      remote.append(element('h2','','Repositório GitHub'),field('URL HTTPS do repositório',url),submit);
      local.append(element('h2','','Instalação offline'),field('Pacote .survivalplugin',bundle),inspect);
      remote.addEventListener('submit',event => {
        event.preventDefault();
        review(submit,{url:url.value.trim()});
      });
      local.addEventListener('submit',async event => {
        event.preventDefault();
        const bytes = bundle.files[0];
        if (!bytes || bytes.size > 512 * 1024) { feedback(status,'Selecione um pacote de até 512 KiB.',true); return; }
        try {
          const data = new FileReader();
          data.onload = () => review(inspect,{bundle:String(data.result).split(',')[1]});
          data.onerror = () => feedback(status,'O pacote não pôde ser lido.',true);
          data.readAsDataURL(bytes);
        } catch(err) { feedback(status,err.message,true); }
      });
      forms.append(remote,local);
      tools.append(forms,status);
    }
    const list = element('div','r5-grid');
    if (!plugins.length) list.append(element('p','r5-empty',isAdmin() ?
      'Nenhum plugin instalado. Use um repositório compatível ou um pacote local.' : 'Nenhum plugin disponível para a sua conta.'));
    for (const plugin of plugins) {
      const card = element('article','r5-card');
      card.append(row(appIcon(plugin.icon,'plugin'), element('h3','',plugin.name)),
        element('p','r5-muted',plugin.description),
        row(element('span','r5-tag','v' + plugin.version),element('span','r5-tag',plugin.category || 'Geral')));
      const actions = row();
      if (plugin.enabled !== false) actions.append(button('Abrir ' + plugin.name,() => openPlugin(plugin),'','link'));
      if (isAdmin()) actions.append(button('Gerenciar ' + plugin.name,() => pluginDetails(plugin)));
      card.append(actions);
      list.append(card);
    }
    root.replaceChildren(tools,section('Plugins instalados',list));
  }

  function renderAppearance() {
    const root = byId('r5Appearance');
    const form = element('form','r5-card');
    const controls = {
      theme:['Tema',{ruby:'Ruby Dark',amoled:'AMOLED',graphite:'Graphite',light:'Claro',forest:'Forest',midnight:'Midnight',custom:'Personalizado'}],
      accent:['Destaque',{ruby:'Ruby',mint:'Menta',blue:'Azul',amber:'Âmbar'}],
      density:['Densidade',{normal:'Confortável',compact:'Compacta'}],
      icons:['Tamanho dos ícones',{small:'Pequeno',medium:'Médio',large:'Grande'}],
      font:['Fonte local',{system:'Sistema',serif:'Serifada',mono:'Monoespaçada'}],
      layout:['Layout de aplicativos',{grid:'Grade',list:'Lista'}],
      sidebar:['Menu no computador',{expanded:'Expandido',collapsed:'Recolhido'}],
      wallpaper:['Fundo do painel',{plain:'Ruby',contours:'Curvas de nível'}],
      widget_size:['Tamanho dos widgets',{normal:'Compactos',wide:'Largos'}],
    };
    const fields = element('div','r5-grid');
    const inputs = {};
    for (const [key,[label,choices]] of Object.entries(controls)) {
      if (!isAdmin() && key === 'widget_size') continue;
      inputs[key] = select(choices,appearance[key]);
      fields.append(field(label,inputs[key]));
    }
    const animation = checkbox('Ativar transições',appearance.animation);
    const widgets = element('div','r5-stack');
    let enabled = appearance.widgets.slice();
    function drawWidgets() {
      widgets.replaceChildren(element('h3','','Widgets do início'));
      const order = [...enabled,...Object.keys(widgetLabels).filter(key => !enabled.includes(key))];
      for (const key of order) {
        const toggle = checkbox(widgetLabels[key],enabled.includes(key));
        toggle.node.addEventListener('change',() => {
          enabled = toggle.node.checked ? [...enabled,key] : enabled.filter(item => item !== key);
          drawWidgets();
          widgets.querySelector('[data-widget="' + key + '"] input')?.focus();
        });
        const line = row(toggle.wrap);
        line.dataset.widget = key;
        const index = enabled.indexOf(key);
        if (index > 0) line.append(button('Mover ' + widgetLabels[key] + ' para cima',() => {
          [enabled[index - 1],enabled[index]] = [enabled[index],enabled[index - 1]];
          drawWidgets();
          widgets.querySelector('[data-widget="' + key + '"] input')?.focus();
        },'r5-text-button','sliders',true));
        widgets.append(line);
      }
    }
    const status = element('div');
    const save = element('button','r5-button r5-primary','Salvar aparência');
    form.append(element('h2','','Aparência'),fields,animation.wrap);
    if (isAdmin()) { drawWidgets(); form.append(widgets); }
    form.append(row(save),status);
    form.addEventListener('submit', async event => {
      event.preventDefault();
      save.disabled = true;
      const data = {...appearance, animation:animation.node.checked, widgets:enabled};
      for (const [key,control] of Object.entries(inputs)) data[key] = control.value;
      try { paintAppearance(await call('appearance','save',data)); feedback(status,'Aparência salva nesta conta.'); }
      catch(err) { feedback(status,err.message,true); }
      finally { save.disabled = false; }
    });
    root.replaceChildren(form);
  }

  async function activity() {
    const {content} = modal('Atividades administrativas');
    feedback(content,'Carregando atividades…');
    try {
      const result = await call('activity');
      const list = element('ul','r5-list');
      for (const event of result.events) list.append(element('li','',
        new Date(event.ts * 1000).toLocaleString('pt-BR') + ' · ' + event.action + ' · ' + event.detail));
      if (result.events.length) content.replaceChildren(list);
      else feedback(content,'Nenhuma atividade registrada.');
    } catch (err) { feedback(content,err.message,true); }
  }

  async function globalSearch() {
    if (!session) return;
    const {dialog,content} = modal('Busca global');
    const search = input('search');
    search.placeholder = 'Páginas, aplicativos e plugins';
    const results = element('div','r5-stack');
    content.append(field('Pesquisar no Survival Server',search),results);
    let extra = [];
    function refresh() {
      const q = norm(search.value);
      const links = Object.entries(pages).filter(([,entry]) => !entry[2] || isAdmin()).map(([key,entry]) =>
        [entry[0],entry[1],() => showPage(key)]);
      const found = links.concat(extra).filter(item => norm(item[0]).includes(q));
      results.replaceChildren(...found.slice(0,16).map(([label,symbol,go]) => button(label,() => { dialog.close(); go(); },'',symbol)));
      if (!found.length) results.append(element('p','r5-empty','Nenhum resultado.'));
    }
    search.addEventListener('input',refresh);
    search.addEventListener('keydown',event => {
      if (event.key === 'Enter') { event.preventDefault(); results.querySelector('button')?.click(); }
      if (event.key === 'ArrowDown') { event.preventDefault(); results.querySelector('button')?.focus(); }
    });
    results.addEventListener('keydown',event => {
      if (event.key === 'ArrowDown') { event.preventDefault(); document.activeElement.nextElementSibling?.focus(); }
      if (event.key === 'ArrowUp') { event.preventDefault(); (document.activeElement.previousElementSibling || search).focus(); }
    });
    search.focus();
    refresh();
    const [apps, hub] = await Promise.allSettled([call('apps'),call('hub','pages')]);
    if (!dialog.open) return;
    if (apps.status === 'fulfilled') extra.push(...apps.value.apps.filter(app => !app.hidden).map(app =>
      [app.name,'grid',() => appDetails(app)]));
    if (hub.status === 'fulfilled') extra.push(...hub.value.plugins.map(plugin => [plugin.name,'plugin',() => openPlugin(plugin)]));
    refresh();
  }

  async function updateDashboard(epoch = generation) {
    const result = await call('dashboard');
    if (epoch !== generation || !session) return;
    dashboard = result;
    if (active === 'home') {
      byId('r5ActiveMode').replaceChildren(icon('sliders'), result.profile.name);
      const metrics = byId('r5Dashboard').querySelector('.r5-metrics');
      if (metrics) metrics.replaceChildren(...appearance.widgets.map(metric));
    }
    clearTimeout(timer);
    if (active === 'home' && isAdmin() && result.profile.monitor_seconds > 0) {
      timer = setTimeout(() => {
        if (!document.hidden && active === 'home' && epoch === generation) updateDashboard(epoch).catch(() => {});
      }, 1000 * result.profile.monitor_seconds);
    }
  }

  async function openPage(page) {
    clearTimeout(timer);
    active = page;
    const epoch = ++generation;
    const belongs = () => generation === epoch && !!session;
    const target = {home:'r5Dashboard',apps:'r5Apps',modes:'r5Modes',settings:'r5Appearance',
      plugins:'r5Hub',backups:'r5Backup'}[page];
    for (const tab of document.querySelectorAll('[data-dock]')) {
      if (tab.dataset.dock === page) tab.setAttribute('aria-current','page'); else tab.removeAttribute('aria-current');
    }
    if (!session) return;
    const root = target ? byId(target) : null;
    if (root) feedback(root,'Carregando…');
    try {
      const pref = await call('appearance');
      if (!belongs()) return;
      paintAppearance(pref);
      if (page === 'home') {
        try {
          const stored = JSON.parse(localStorage.getItem('ruby5-recent:' + session.username) || '[]');
          recent = Array.isArray(stored) ? stored.filter(id => ['string','number'].includes(typeof id)).slice(0,8) : [];
        } catch { recent = []; }
        const [apps, state] = await Promise.allSettled([call('apps'),call('dashboard')]);
        if (!belongs()) return;
        registry = apps.status === 'fulfilled' ? apps.value : null;
        dashboard = state.status === 'fulfilled' ? state.value : null;
        renderHome();
        if (dashboard?.profile.monitor_seconds > 0 && isAdmin()) {
          timer = setTimeout(() => {
            if (!document.hidden && belongs()) updateDashboard(epoch).catch(() => {});
          },dashboard.profile.monitor_seconds * 1000);
        }
      } else if (page === 'apps') {
        const result = await call('apps');
        if (belongs()) { registry = result; renderApps(); }
      } else if (page === 'modes') {
        const result = await call('profiles');
        if (belongs()) renderModes(result);
      } else if (page === 'plugins') {
        const result = await call('hub',isAdmin() ? 'snapshot' : 'pages');
        if (belongs()) renderHub(result);
      } else if (page === 'backups') {
        await window.renderRubyBackup(root, (action, body = {}) =>
          action === 'snapshot' ? call('backup') : call('backup',action,body));
      } else if (page === 'settings') renderAppearance();
    } catch (err) {
      if (root && belongs()) feedback(root,err.message,true);
    }
  }

  function init() {
    document.body.classList.add('r5-login');
    const brandName = document.querySelector('.brand-copy small');
    if (brandName) brandName.textContent = 'Ruby 5 · Edição modular';
    for (const node of document.querySelectorAll('[data-icon]')) {
      const label = node.textContent.trim();
      node.title = label;
      node.setAttribute('aria-label',label);
      node.replaceChildren(icon(node.dataset.icon),element('span','r5-nav-label',label));
    }
    for (const [id,symbol] of Object.entries({menuBtn:'menu',settingsButton:'settings',r5Search:'search',
      r5Activity:'activity',r5Sidebar:'panel'})) byId(id).replaceChildren(icon(symbol));
    for (const node of document.querySelectorAll('[data-dock]')) node.addEventListener('click',() => showPage(node.dataset.dock));
    byId('r5Search').addEventListener('click',globalSearch);
    byId('r5Activity').addEventListener('click',activity);
    byId('r5Sidebar').addEventListener('click',async () => {
      try {
        const owner = session;
        const value = appearance.sidebar === 'collapsed' ? 'expanded' : 'collapsed';
        const result = await call('appearance','save',{...appearance,sidebar:value});
        if (session !== owner) return;
        paintAppearance(result);
        byId('r5Sidebar').setAttribute('aria-label',value === 'collapsed' ? 'Expandir menu' : 'Recolher menu');
      } catch (err) { toast(err.message); }
    });
    document.addEventListener('keydown',event => {
      if (session && !currentDialog && (event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        globalSearch();
      }
    });
    document.addEventListener('survival:page',event => openPage(event.detail));
    document.addEventListener('survival:portal-settings',() => { byId('r5Title').textContent = portalSettings.name; });
    document.addEventListener('visibilitychange',() => {
      if (!document.hidden && session && active === 'home' && isAdmin() && dashboard?.profile.monitor_seconds > 0) updateDashboard().catch(() => {});
    });
    document.addEventListener('survival:logout',() => {
      generation++;
      clearTimeout(timer);
      currentDialog?.close();
      dashboard = registry = plugins = null;
      pageQuery = '';
      appFilter = 'all';
      recent = [];
      paintAppearance(defaults);
      for (const id of ['r5Dashboard','r5Apps','r5Hub','r5Modes','r5Appearance','r5Backup']) byId(id).replaceChildren();
    });
  }
  init();
})();
