'use strict';

(() => {
  const byId = id => document.getElementById(id);
  const pages = {
    home: ['Início', 'home'], apps: ['Aplicativos', 'grid'], plugins: ['Survival Hub', 'plugin'],
    modes: ['Modos operacionais', 'sliders'], settings: ['Configurações e aparência', 'settings'],
    library: ['Biblioteca', 'book'], emergency: ['Plano familiar', 'people'], guide: ['Rede e acesso', 'network'],
    services: ['Atalhos do Servidor', 'link'], 'ruby-legacy': ['Painel Ruby clássico', 'screen'],
    accounts: ['Contas e permissões', 'people', true], backups: ['Backups', 'archive', true],
    timers: ['Timers do servidor', 'clock', true],
    health: ['Diagnóstico e integridade', 'shield', true],
  };
  const dockAssets = {home:'cabin', apps:'apps', plugins:'plugins', modes:'modes', settings:'settings'};
  const assets = new Set(['home','backup','books','containers','files','knowledge','maps','monitor',
    'music','network','photos','security','settings','share','sync','video',
    'terminal','cloud','camera','bell','router','shield','drive','heart','globe']);
  const iconLabels = {home:'Portal',backup:'Backup',books:'Livros',containers:'Contêineres',files:'Arquivos',
    knowledge:'Enciclopédias',maps:'Mapas',monitor:'Monitoramento',music:'Música',network:'Rede',
    photos:'Fotos',security:'Segurança',settings:'Configurações',share:'Compartilhamento',sync:'Sincronização',
    video:'Vídeo',terminal:'Terminal',cloud:'Nuvem',camera:'Câmera',bell:'Notificações',router:'Roteador',
    shield:'Proteção',drive:'Disco',heart:'Saúde',globe:'Internet'};
  const backgrounds = {plain:'Ruby',contours:'Curvas de nível',pine:'Floresta',nocturne:'Noturno',dunes:'Dunas'};
  const emptyMedia = {catalog:{},originals:{},names:{},presets:{},icons:{},wallpaper:null,available:false};
  let media = emptyMedia;
  const displayName = app => media.names[app.id] || app.name;
  const imagePath = (slot, hash) => '/api/v1/media/image/' + slot + '/' + hash;
  const widgetLabels = {memory:'Memória RAM', temperature:'Temperatura', uptime:'Tempo ligado',
    storage:'Armazenamento', backup:'Último backup', cpu:'CPU', swap:'Swap', disk_io:'Atividade do disco'};
  const statusLabels = {running:'Em execução', stopped:'Parado', failed:'Falha', listening:'Porta ativa',
    configured:'Configurado', unknown:'Sem verificação'};
  const coreApps = [
    ['library','Biblioteca','Arquivos e enciclopédias','books'],
    ['emergency','Plano familiar','Contatos e planejamento','security'],
    ['guide','Acesso na rede','Endereços e conexão local','network'],
  ];
  const defaults = {theme:'ruby', density:'normal', icons:'medium', font:'system', animation:true,
    layout:'grid', mobile_apps:'summary', sidebar:'collapsed', wallpaper:'plain', accent:'ruby', widget_size:'normal',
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
  let appCategory = '';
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
    const service = Object.hasOwn(media.catalog,key);
    const original = Object.hasOwn(media.originals,key);
    if (service || original || assets.has(key) || Object.values(dockAssets).includes(key)) {
      const img = element('img');
      if (key === 'cabin') {
        img.src = '/ruby-icons/cabin.svg';
      } else if (original) {
        img.src = '/ruby-icons/services/' + key.slice('original-'.length) + '.webp';
        img.className = 'r5-service';
      } else {
        img.src = service ? '/ruby-icons/services/' + key + '.svg' : '/ruby-icons/' + key + '.webp';
      }
      img.alt = '';
      img.width = 80;
      img.height = 80;
      img.decoding = 'async';
      return img;
    }
    const box = element('span', 'r5-app-icon');
    box.append(icon(fallback));
    return box;
  }

  function suggestIcon(name) {
    const value = ' ' + norm(name).replace(/[^a-z0-9]+/g,' ') + ' ';
    const products = Object.entries(media.catalog).sort((a,b) => b[1].length - a[1].length);
    return products.find(([key,label]) => [label,key].some(text => {
      const tokens = norm(text).split(/[^a-z0-9]+/);
      return value.includes(' ' + tokens.join(' ') + ' ') || value.includes(' ' + tokens.join('') + ' ');
    }))?.[0] || '';
  }

  function shortcutIcon(app) {
    const hash = media.icons[app.id];
    if (!hash) return appIcon(media.presets[app.id] || app.icon);
    const img = element('img');
    img.alt = '';
    img.src = imagePath(app.id,hash);
    img.addEventListener('error', () => img.replaceWith(appIcon(app.icon)), {once:true});
    return img;
  }

  function imageInput() {
    const file = input('file');
    file.accept = 'image/png,image/jpeg,image/webp';
    return file;
  }

  async function imageBundle(file, kind) {
    if (!file || !file.size || file.size > media.limits[kind]) {
      throw new Error(kind === 'icon' ? 'Selecione um ícone de até 512 KiB.' : 'Selecione um fundo de até 2 MiB.');
    }
    return new Promise((resolve,reject) => {
      const reader = new FileReader();
      reader.onerror = () => reject(new Error('Não foi possível ler a imagem.'));
      reader.onload = () => resolve(reader.result.split(',')[1]);
      reader.readAsDataURL(file);
    });
  }

  function personalize(app) {
    const {dialog,content} = modal('Personalizar atalho');
    const form = element('form','r5-stack');
    form.classList.add('r5-personal-form');
    const name = input('text',displayName(app));
    name.maxLength = 80;
    name.placeholder = app.name;
    const preview = element('div','r5-personal-preview');
    const caption = element('strong','',displayName(app));
    preview.append(shortcutIcon(app),caption);
    name.addEventListener('input',() => { caption.textContent = name.value.trim() || app.name; });
    const file = imageInput();
    const grid = element('div','r5-icon-gallery');
    let choice = media.icons[app.id] ? 'keep' : (media.presets[app.id] || '');
    const status = element('div');
    let localUrl;
    function release() {
      if (localUrl) URL.revokeObjectURL(localUrl);
      localUrl = null;
    }
    dialog.addEventListener('close',release,{once:true});
    function choose(key) {
      choice = key;
      release();
      let visual;
      if (key === 'upload') {
        localUrl = URL.createObjectURL(file.files[0]);
        visual = element('img');
        visual.alt = '';
        visual.src = localUrl;
      } else {
        file.value = '';
        visual = key === 'keep' ? shortcutIcon(app) : appIcon(key || app.icon);
      }
      preview.firstElementChild.replaceWith(visual);
      for (const pick of grid.children) pick.setAttribute('aria-pressed',String(pick.dataset.icon === key));
    }
    const switcher = row();
    switcher.classList.add('r5-segments');
    const search = input('search');
    search.placeholder = 'Buscar ícone';
    search.setAttribute('aria-label','Buscar ícone');
    const groups = {symbols:'Símbolos',catalog:'Ruby',originals:'Originais'};
    let group = Object.hasOwn(media.originals,choice) ? 'originals' :
      Object.hasOwn(media.catalog,choice) ? 'catalog' : 'symbols';
    for (const [key,label] of Object.entries(groups)) {
      const tab = button(label,() => {
        group = key;
        search.value = '';
        showGroup();
      });
      tab.dataset.group = key;
      switcher.append(tab);
    }
    function showGroup() {
      for (const tab of switcher.children) tab.setAttribute('aria-pressed',String(tab.dataset.group === group));
      search.hidden = group === 'symbols';
      grid.replaceChildren();
      const labels = search.hidden ? iconLabels : media[group];
      const keys = search.hidden ? assets : Object.keys(labels).sort((a,b) => labels[a].localeCompare(labels[b]));
      for (const key of keys) {
        const label = labels[key];
        if (!norm(label).includes(norm(search.value))) continue;
        const pick = button(label,() => choose(key),'r5-pick');
        pick.replaceChildren(appIcon(key));
        pick.setAttribute('aria-label',label);
        pick.title = label;
        pick.dataset.icon = key;
        pick.setAttribute('aria-pressed',String(choice === key));
        grid.append(pick);
      }
      if (!grid.children.length) grid.append(element('small','r5-muted','Nenhum ícone encontrado.'));
    }
    search.addEventListener('input', showGroup);
    switcher.setAttribute('role','group');
    switcher.setAttribute('aria-label','Coleção de ícones');
    showGroup();
    form.append(preview,field('Nome do atalho',name),element('small','r5-muted',
      'Só a sua conta verá as mudanças. O destino do atalho permanece igual.'),
      switcher,search,grid);
    if (media.available) {
      form.append(field('Enviar ícone · PNG, JPEG ou WebP até 512 KiB',file));
      file.addEventListener('change',() => {
        status.replaceChildren();
        if (file.files[0]?.size > media.limits.icon) {
          feedback(status,'Escolha uma imagem de até 512 KiB.',true);
          file.value = '';
        }
        choose(file.files.length ? 'upload' : media.icons[app.id] ? 'keep' : (media.presets[app.id] || ''));
      });
    } else form.append(mediaHelp());
    const save = element('button','r5-button r5-primary','Salvar para mim');
    const reset = button('Restaurar original',() => {
      name.value = caption.textContent = app.name;
      choose('');
    });
    form.append(row(save,reset),status);
    content.append(form);
    form.addEventListener('submit',async event => {
      event.preventDefault();
      const owner = session;
      save.disabled = true;
      try {
        const alias = name.value.trim();
        const payload = {id:app.id,name:alias === app.name ? '' : alias,icon:choice};
        if (choice === 'upload') payload.bundle = await imageBundle(file.files[0],'icon');
        if (owner !== session || !dialog.open) return;
        media = await call('media','shortcut',payload);
        dialog.close();
        if (active === 'apps') renderApps();
        if (active === 'home') renderHome();
        toast('Atalho salvo na sua conta.');
      } catch (err) { feedback(status,err.message,true); }
      finally { save.disabled = false; }
    });
  }

  function mediaHelp() {
    return element('small','r5-muted',isAdmin()
      ? 'Para enviar imagens, instale survival/requirements-visual.txt no Python do servidor e reinicie o Core.'
      : 'O administrador pode ativar o envio de imagens neste servidor.');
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
    dialog.addEventListener('click',event => {
      if (event.target !== dialog || !dialog.classList.contains('r5-shortcut-menu')) return;
      const box = dialog.getBoundingClientRect();
      if (event.clientX < box.left || event.clientX > box.right ||
          event.clientY < box.top || event.clientY > box.bottom) dialog.close();
    });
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
        id:'legacy-' + port, name, description, url:serviceUrl(port), category:'Atalhos do Servidor',
        icon:({8454:'ntfy',8445:'jellyfin',8452:'navidrome',8446:'home',9090:'cockpit',8443:'netdata',
          8444:'portainer',8447:'filebrowser-quantum',8448:'kavita',8449:'pigallery2',8450:'kiwix',8451:'syncthing'})[port],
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
    byId('r5Wallpaper')?.remove();
    const background = wallpaperSource(value.wallpaper);
    if (background && value.wallpaper !== 'plain') {
      const img = element('img','r5-wallpaper');
      img.id = 'r5Wallpaper';
      img.alt = '';
      img.src = background;
      byId('shell').prepend(img);
    }
    const data = document.documentElement.dataset;
    for (const [key, target] of Object.entries({theme:'r5Theme', density:'r5Density', icons:'r5Icons',
      mobile_apps:'r5MobileApps', font:'r5Font', animation:'r5Motion', sidebar:'r5Sidebar', wallpaper:'r5Wallpaper', accent:'r5Accent'})) {
      data[target] = value[key];
    }
    byId('r5Sidebar').setAttribute('aria-label', value.sidebar === 'collapsed' ? 'Expandir menu' : 'Recolher menu');
  }

  function tile(name, description, visual, page) {
    const app = {id:'core-' + page,name,icon:visual};
    const card = element('article','r5-tile');
    const open = button(displayName(app), () => showPage(page));
    open.className = 'r5-tile-button';
    open.title = description;
    open.replaceChildren(shortcutIcon(app),element('strong','r5-app-title',displayName(app)),
      element('small','r5-app-description',description));
    card.append(open,button('Personalizar ' + displayName(app), () => personalize(app),'r5-app-options','dots',true));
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

    const visible = visibleApps();
    const favorites = visible.filter(app => app.favorite);
    const shortcuts = favorites.length ? favorites : visible;
    const grid = element('div', 'r5-apps');
    grid.append(...shortcuts.slice(0, 8).map(app => appCard(app, true)));
    if (!shortcuts.length) {
      grid.append(tile('Aplicativos', 'Abra o catálogo de aplicativos locais', 'apps', 'apps'));
    }
    const launcher = element('div', 'r5-launcher r5-stack');
    const primary = section('Acesso rápido', grid, button('Todos os aplicativos', () => {
      appFilter = 'all';
      appCategory = '';
      pageQuery = '';
      showPage('apps');
    }, 'r5-text-button', 'link'));
    primary.classList.add('r5-launcher-group');
    if (favorites.length) {
      const tag = element('span', 'r5-collection-tag', 'Favoritos');
      tag.setAttribute('aria-hidden', 'true');
      primary.querySelector('h2').append(tag);
    }
    launcher.append(primary);

    const tools = element('div', 'r5-apps');
    const builtIn = [...coreApps, ['services', 'Atalhos do Servidor', 'Acessos da rede local', 'apps']];
    tools.append(...builtIn.map(([page, name, description, visual]) => tile(name, description, visual, page)));
    const resources = section('Recursos do servidor', tools);
    resources.classList.add('r5-launcher-group');
    launcher.append(resources);

    const pinned = new Set(shortcuts.slice(0, 8).map(app => app.id));
    const available = new Map([...knownApps(), ...visible].map(app => [app.id, app]));
    const opened = recent.filter(id => !pinned.has(id)).map(id => available.get(id)).filter(Boolean).slice(0, 4);
    if (opened.length) {
      const latest = element('div', 'r5-apps');
      latest.append(...opened.map(app => appCard(app, true)));
      const history = section('Recentes', latest);
      history.classList.add('r5-launcher-group');
      launcher.append(history);
    }

    if (isAdmin() && appearance.widgets.length) {
      const wrap = element('div', appearance.widget_size === 'wide' ? 'r5-layout-wide' : '');
      const metrics = element('div','r5-grid r5-metrics');
      metrics.append(...appearance.widgets.map(metric));
      wrap.append(metrics);
      launcher.append(section('Estado do servidor', wrap,
        button('Atualizar métricas', () => updateDashboard().catch(err => toast(err.message)), 'r5-text-button')));
    }
    root.replaceChildren(launcher);
    root.setAttribute('aria-busy', 'false');
  }

  function appCard(app, compact = false) {
    const card = element('article', 'r5-tile');
    card.dataset.shortcutId = app.id;
    const href = usableUrl(app.url);
    const title = element(href ? 'a' : 'div', 'r5-app-open');
    const labels = element('span', 'r5-app-labels');
    labels.append(element('strong', 'r5-app-title', displayName(app)));
    const status = statusLabels[app.status] || 'Sem verificação';
    const description = [app.description, status].filter(Boolean).join(' · ');
    if (!compact) labels.append(element('small', 'r5-app-description', description));
    title.title = compact ? (app.description || displayName(app)) : description;
    title.append(shortcutIcon(app), labels);
    if (href) {
      title.href = href.href;
      title.setAttribute('aria-label', displayName(app));
      if (app.open_mode !== 'same') title.target = '_blank';
      title.rel = 'noopener noreferrer';
      title.addEventListener('click', () => visit(app));
    }
    card.append(title);
    if (!compact && app.favorite) {
      const marker = element('span', 'r5-app-favorite');
      marker.title = 'Favorito';
      marker.append(icon('star'));
      card.append(marker);
    }
    {
      const options = button('Opções de ' + displayName(app), () => appDetails(app), 'r5-app-options', 'dots', true);
      if (app.favorite) options.setAttribute('aria-description', 'Favorito');
      card.append(options);
      if (!compact && app.origin !== 'legacy' && isAdmin() && appFilter === 'all' && !pageQuery && !appCategory) {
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
    if (active === 'home') renderHome();
  }

  function appDetails(app) {
    const {dialog, content} = modal(displayName(app));
    dialog.classList.add('r5-shortcut-menu');
    dialog.querySelector('.r5-bar').prepend(shortcutIcon(app));
    const status = element('div');
    const run = (action, args) => async () => {
      try { await appAction(action, args); dialog.close(); }
      catch (err) { feedback(status, err.message, true); }
    };
    const address = usableUrl(app.url);
    const alternate = usableUrl(app.alternate_url);
    const group = (title,cls = '') => {
      const list = element('div','r5-action-list ' + cls);
      list.setAttribute('role','group');
      list.setAttribute('aria-label',title);
      content.append(list);
      return list;
    };
    const subtitle = [app.category,statusLabels[app.status] || 'Sem verificação'].filter(Boolean).join(' · ');
    content.append(element('small','r5-muted',subtitle));
    if (app.description) content.append(element('p','r5-prose',app.description));
    if (address) {
      const target = element('div','r5-target');
      target.append(element('span','r5-prose r5-ip',address.href),button('Copiar endereço', async () => {
        try { await navigator.clipboard.writeText(address.href); feedback(status,'Endereço copiado.'); }
        catch { feedback(status,'Selecione e copie o endereço exibido.'); }
      },'r5-text-button','copy',true));
      content.append(target);
    }
    const open = group('Acesso','r5-direct-actions');
    for (const [url,title] of [[address,'Abrir'],[alternate,'Abrir endereço alternativo']]) {
      if (!url) continue;
      const link = element('a','r5-button' + (url === address ? ' r5-primary' : ''),title);
      link.prepend(icon('link'));
      link.href = url.href;
      link.target = app.open_mode === 'same' ? '_self' : '_blank';
      link.rel = 'noopener noreferrer';
      link.addEventListener('click',() => visit(app));
      open.append(link);
    }
    if (app.origin !== 'legacy') open.append(button(app.favorite ? 'Remover dos favoritos' : 'Favoritar',
      run('favorite',{id:app.id,favorite:!app.favorite}),'','star'));
    const personal = group('Minha conta');
    personal.append(button('Personalizar para mim', () => personalize(app),'','settings'));
    if (app.origin !== 'legacy') personal.append(button(app.hidden ? 'Mostrar' : 'Ocultar',
      run('hide',{id:app.id,hidden:!app.hidden}),'',app.hidden ? 'show' : 'hide'));
    if (isAdmin() && app.origin !== 'legacy') {
      content.append(element('small','r5-section-label','Atalho compartilhado'));
      const admin = group('Atalho compartilhado','r5-admin-actions');
      admin.append(button('Editar',() => editApp(app),'','edit'),button('Duplicar',run('duplicate',{id:app.id}),'','copy'));
      const ordered = registry.apps.map(item => item.id);
      const index = ordered.indexOf(app.id);
      for (const [delta,label,symbol] of [[-1,'Mover antes','up'],[1,'Mover depois','down']]) {
        if (index < 0 || !ordered[index + delta]) continue;
        admin.append(button(label,async () => {
          try { await moveApp(app.id,ordered[index + delta]); dialog.close(); }
          catch (err) { feedback(status,err.message,true); }
        },'',symbol));
      }
      admin.append(button('Remover atalho', () => confirmAction('Remover atalho',
        'O aplicativo e seus dados serão preservados.', 'Remover atalho', () => appAction('remove',{id:app.id})),
        'r5-delete','delete'));
    }
    content.append(status);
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
    picks.classList.add('r5-shared-icons');
    const labels = {...iconLabels,...media.catalog,...Object.fromEntries(
      Object.entries(media.originals).map(([key,label]) => [key,label + ' · original']))};
    const icons = ['', ...Object.keys(media.catalog), ...assets, ...Object.keys(media.originals)];
    const iconFilter = input('search');
    iconFilter.placeholder = 'Filtrar ícones';
    let chosen = app.icon || '';
    let manual = !!chosen;
    const selected = element('span','r5-selected-icon');
    visual.querySelector('summary').append(selected);
    name.addEventListener('input',() => {
      if (!manual) { chosen = suggestIcon(name.value); drawIcons(); }
    });
    function drawIcons() {
      selected.replaceChildren(appIcon(chosen),labels[chosen] || 'Genérico');
      picks.replaceChildren();
      for (const key of icons.filter(key => norm(labels[key] || 'Genérico').includes(norm(iconFilter.value)))) {
        const option = button(labels[key] || 'Genérico', () => { chosen = key; manual = true; drawIcons(); }, 'r5-pick');
        option.setAttribute('aria-pressed', String(key === chosen));
        const art = appIcon(key);
        if (art.tagName === 'IMG') art.loading = 'lazy';
        option.prepend(art);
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
        open_mode:open.value, icon:chosen || 'app', restricted:restricted.node.checked};
      if (app.id) payload.id = app.id;
      if (app.service_id) payload.service_id = app.service_id;
      try { await appAction('save',payload); dialog.close(); }
      catch (err) { feedback(status,err.message,true); }
      finally { submit.disabled = false; }
    });
    content.append(form);
  }

  function endpointLabel(endpoint, withBinding = true) {
    const published = endpoint.port ? 'porta publicada ' + endpoint.port : 'sem porta publicada';
    const internal = endpoint.internal_port ? ' · interna ' + endpoint.internal_port : '';
    const summary = (endpoint.protocol || 'tcp').toUpperCase() + ' · ' + published + internal;
    if (!withBinding) return summary;
    let binding = endpoint.host || '';
    if (endpoint.scope === 'all-interfaces') {
      binding = 'Todas as interfaces';
      if (endpoint.host !== '::' && registry.addresses?.length) binding += ' · ' + registry.addresses.join(', ');
    }
    if (endpoint.scope === 'loopback') binding += ' · somente no servidor';
    return binding ? summary + ' · ' + binding : summary;
  }

  function automaticDiscovery(policy) {
    const form = element('form','r5-card r5-schedule');
    const enabled = checkbox('Descoberta automática',policy.enabled);
    const interval = select({120:'2 minutos',300:'5 minutos',900:'15 minutos',1800:'30 minutos',3600:'1 hora'},
      String(policy.interval_seconds));
    const save = element('button','r5-button','Salvar frequência');
    const status = element('div');
    const info = policy.paused ? 'Coleta pausada pelo modo atual.' : !policy.enabled ? 'Coleta manual.' :
      policy.failed ? 'Última tentativa falhou. A coleta será repetida.' :
      policy.next_due * 1000 > Date.now() ? 'Próxima coleta às ' + new Date(policy.next_due * 1000)
        .toLocaleTimeString('pt-BR',{hour:'2-digit',minute:'2-digit'}) + '.' : 'Coleta agendada.';
    form.append(row(enabled.wrap,element('small','',info)),
      element('small','','Consulta os apps, IPs e portas deste servidor mesmo com o painel fechado. Você aprova cada alteração de endereço.'),
      row(field('Intervalo entre coletas',interval),save),status);
    form.addEventListener('change',() => { form.dataset.changed = 'true'; });
    form.addEventListener('submit',async event => {
      event.preventDefault();
      save.disabled = true;
      try {
        await appAction('policy',{enabled:enabled.node.checked,interval_seconds:Number(interval.value)});
        toast('Frequência de descoberta salva.');
      } catch (err) { feedback(status,err.message,true); }
      finally { save.disabled = false; }
    });
    return form;
  }

  function watchDiscovery(panel) {
    const epoch = generation;
    const initial = registry;
    if (!initial.policy?.enabled || initial.policy.paused) return;
    async function refresh() {
      if (!panel.isConnected || epoch !== generation || registry !== initial) return;
      if (!document.hidden && !currentDialog && !panel.contains(document.activeElement) &&
          !panel.querySelector('[data-changed],details[open],input[type=search]:not(:placeholder-shown)')) {
        try {
          const next = await call('apps');
          if (epoch !== generation || registry !== initial || !panel.isConnected) return;
          if (!currentDialog && !panel.contains(document.activeElement) && !panel.querySelector('[data-changed],details[open],input[type=search]:not(:placeholder-shown)') &&
              (initial.scanned_at !== next.scanned_at || JSON.stringify(initial.policy) !== JSON.stringify(next.policy))) {
            registry = next;
            panel.replaceWith(discoveryPanel());
            return;
          }
        } catch { /* A transient connection error should not discard the last inventory. */ }
      }
      if (epoch === generation && panel.isConnected) timer = setTimeout(refresh,30000);
    }
    clearTimeout(timer);
    timer = setTimeout(refresh,Math.min(30000,Math.max(3000,initial.policy.next_due * 1000 - Date.now() + 2000)));
  }

  function discoveryPanel() {
    const wrap = element('div','r5-stack');
    if (registry.policy) wrap.append(automaticDiscovery(registry.policy));
    watchDiscovery(wrap);
    const sources = registry?.sources || [];
    if (registry.addresses?.length) {
      const ips = row(element('strong','','IPv4 do servidor'),...registry.addresses.map(ip => element('span','r5-tag',ip)));
      for (const tag of ips.querySelectorAll('.r5-tag')) tag.classList.add('r5-ip');
      wrap.append(ips);
    }
    const scanned = registry?.scanned_at;
    if (scanned) wrap.append(element('p','r5-muted',(registry.stale ? 'Coleta desatualizada · ' : 'Última coleta · ') +
      new Date(scanned * 1000).toLocaleString('pt-BR')));
    if (Array.isArray(sources) && sources.length) wrap.append(row(...sources.map(source =>
      element('span','r5-tag', source.name + ' · ' + ({available:'Disponível',unsupported:'Sem suporte',missing:'Ausente',unavailable:'Indisponível',stale:'Desatualizada',disabled:'Desativada',partial:'Parcial'}[source.status] || source.status)))));
    const inventory = registry?.inventory || [];
    const proposals = registry?.proposals || [];
    const filter = input('search');
    filter.placeholder = 'Nome, IP ou porta';
    const rows = [];
    const containerIps = item => item.container_ips?.length ? 'IP interno do container · ' + item.container_ips.join(', ') : '';
    if (inventory.length) wrap.append(field('Filtrar inventário e sugestões',filter));
    const pending = element('details','r5-details');
    const unpublished = proposals.filter(item => !item.url).length;
    pending.append(element('summary','','Sem endereço web confirmado (' + unpublished + ')'));
    if (!proposals.length) wrap.append(element('p','r5-empty','Nenhuma sugestão pendente.'));
    for (const proposal of proposals) {
      const card = element('article','r5-card');
      card.append(element('h3','',proposal.name), element('small','',
        proposal.origin + ' · ' + ({high:'Confiança alta',medium:'Confiança média',low:'Confiança baixa'}[proposal.confidence] || proposal.confidence)));
      if (proposal.reason) card.append(element('p','r5-muted',proposal.reason));
      if (proposal.url) card.append(element('p','r5-prose r5-ip',proposal.url));
      if (containerIps(proposal)) card.append(element('small','r5-ip',containerIps(proposal)));
      const saved = registry?.apps?.find(app => app.id === proposal.id);
      if (saved) card.append(element('small','r5-ip','Atalho atual · ' + saved.url));
      const candidate = saved ? {...saved, url:proposal.url} : proposal;
      card.append(row(button('Revisar atalho',() => editApp(candidate),'','plus'),
        button('Ignorar',async () => {
          try { await appAction('ignore',{service_id:proposal.service_id}); } catch(err) { toast(err.message); }
        })));
      if (proposal.endpoints?.length) {
        const list = element('ul','r5-list');
        for (const endpoint of proposal.endpoints) {
          const label = endpointLabel(endpoint,false);
          const item = element('li','',label);
          const binding = endpointLabel(endpoint).slice(label.length);
          if (binding) item.append(element('span','r5-ip',binding));
          if (usableUrl(endpoint.url)) item.append(' ', button('Usar este endereço', () => editApp({...candidate,url:endpoint.url})));
          list.append(item);
        }
        card.append(list);
      }
      rows.push([card,norm(card.textContent)]);
      (proposal.url || unpublished <= 5 ? wrap : pending).append(card);
    }
    if (unpublished > 5) wrap.append(pending);
    if (inventory.length) {
      const details = element('details','r5-details');
      details.append(element('summary','','Inventário coletado'));
      const list = element('ul','r5-list');
      for (const item of inventory) {
        const ports = (item.endpoints || []).map(ep => endpointLabel(ep)).join(', ');
        const line = element('li','',item.name + ' · ' + (statusLabels[item.status] || item.status || 'Sem verificação') +
          (ports ? ' · ' + ports : '') + (item.conflict ? ' · Conflito de porta' : ''));
        if (item.url) line.append(' · ' + item.url);
        if (containerIps(item)) line.append(' · ' + containerIps(item));
        if (ports || containerIps(item) || item.url) line.classList.add('r5-ip');
        rows.push([line,norm(line.textContent)]);
        if (item.ignored) line.append(' ',button('Reconsiderar',async () => {
          try { await appAction('unignore',{service_id:item.service_id}); } catch (err) { toast(err.message); }
        }));
        list.append(line);
      }
      details.append(list);
      const empty = element('p','r5-empty','Nenhum serviço encontrado.');
      empty.hidden = true;
      wrap.append(details,empty);
      filter.addEventListener('input',() => {
        const query = norm(filter.value.trim());
        for (const [node,text] of rows) node.hidden = !text.includes(query);
        for (const group of [details,pending]) {
          group.hidden = !group.querySelector('article:not([hidden]),li:not([hidden])');
          group.open = !!query && !group.hidden;
        }
        empty.hidden = rows.some(([node]) => !node.hidden);
      });
    }
    return wrap;
  }

  function renderApps() {
    const root = byId('r5Apps');
    const search = input('search',pageQuery);
    search.placeholder = 'Buscar apps';
    const status = element('div');
    const toolbar = element('div','r5-bar r5-app-toolbar');
    const searchField = field('Buscar aplicativos',search);
    searchField.classList.add('r5-search-field');
    searchField.prepend(icon('search'));
    const actions = row();
    const tools = element('div','r5-mobile-tools');
    const extra = row();
    const toggle = button('Filtros e opções', () => {
      const open = root.classList.toggle('tools-open');
      toggle.setAttribute('aria-expanded', String(open));
    },'','sliders',true);
    toggle.setAttribute('aria-expanded', 'false');
    toggle.setAttribute('aria-controls', 'appFilters');
    tools.append(toggle);
    if (isAdmin()) {
      const scan = button('Descobrir serviços', async () => {
        scan.disabled = true;
        feedback(status,'Consultando o inventário local…');
        try { await appAction('scan',{}); } catch (err) { feedback(status,err.message,true); }
        finally { scan.disabled = false; }
      },'','search');
      actions.prepend(button('Novo atalho',() => editApp(),'r5-primary','plus'),scan);
      tools.append(button('Novo atalho',() => editApp(),'r5-primary','plus',true));
      extra.append(button('Descobrir serviços',() => scan.click(),'','search'));

    }
    toolbar.append(searchField,tools);
    if (actions.childElementCount) toolbar.append(actions);
    const filters = row();
    filters.classList.add('r5-app-filter-tabs');
    filters.setAttribute('role', 'group');
    filters.setAttribute('aria-label', 'Coleção de aplicativos');
    const registered = registry?.apps || [];
    const configured = knownApps().filter(app => !registered.some(item => usableUrl(item.url)?.href === app.url));
    const categorySelect = element('select');
    const categories = [...new Set([...registered, ...configured].map(app => app.category).filter(Boolean))]
      .sort((a, b) => a.localeCompare(b, 'pt-BR'));
    for (const category of ['', ...categories]) {
      const option = element('option', '', category || 'Todas as categorias');
      option.value = category;
      categorySelect.append(option);
    }
    if (!categories.includes(appCategory)) appCategory = '';
    categorySelect.value = appCategory;
    const categoryField = field('Categoria dos aplicativos', categorySelect);
    categoryField.classList.add('r5-app-category');
    const catalog = element('div', 'r5-catalog');
    const count = element('p','r5-results');
    count.setAttribute('role','status');
    const details = row(categoryField, count);
    details.classList.add('r5-app-controls-detail');
    const controls = row(filters, details);
    controls.id = 'appFilters';
    controls.classList.add('r5-app-controls');
    extra.classList.add('r5-mobile-extra');
    extra.append(button('Aparência',() => showPage('settings'),'','settings'));
    controls.append(extra);
    const info = element('div','r5-mobile-info');
    const brief = element('span');
    brief.setAttribute('role','status');
    const clear = button('Limpar filtros',() => {
      appFilter = 'all'; appCategory = ''; pageQuery = ''; renderApps();
    },'r5-text-button');
    info.append(brief,clear);
    function items() {
      const match = app => (!appCategory || app.category === appCategory) &&
        norm([displayName(app), app.name, app.category, app.description].join(' ')).includes(norm(pageQuery));
      const subset = registered.filter(app => {
        if (!match(app)) return false;
        if (appFilter === 'legacy') return false;
        if (appFilter === 'hidden') return !!app.hidden;
        if (app.hidden || app.hidden_for_user) return false;
        if (appFilter === 'favorites') return !!app.favorite;
        if (appFilter === 'recent') return recent.includes(app.id);
        return true;
      });
      const legacy = ['all', 'legacy', 'recent'].includes(appFilter) ? configured.filter(app =>
        match(app) && (appFilter !== 'recent' || recent.includes(app.id))) : [];
      const results = [...subset, ...legacy];
      if (appFilter === 'recent') results.sort((a, b) => recent.indexOf(a.id) - recent.indexOf(b.id));
      const makeGrid = apps => {
        const grid = element('div', 'r5-apps');
        grid.dataset.layout = appearance.layout;
        grid.append(...apps.map(app => appCard(app)));
        return grid;
      };
      if (!results.length) {
        catalog.replaceChildren(element('p', 'r5-empty', 'Nenhum atalho nesta seleção.'));
      } else if (appFilter === 'all' && subset.length && legacy.length) {
        catalog.replaceChildren(section('Atalhos cadastrados', makeGrid(subset)),
          section('Atalhos do Servidor', makeGrid(legacy)));
      } else {
        catalog.replaceChildren(makeGrid(results));
      }
      count.textContent = results.length + (results.length === 1 ? ' aplicativo' : ' aplicativos');
      const selected = [appFilter !== 'all' && filters.querySelector('[aria-pressed=true]')?.textContent,appCategory].filter(Boolean);
      const favorites = results.filter(app => app.favorite).length;
      brief.textContent = [count.textContent,...selected,
        !selected.length && favorites ? favorites + (favorites === 1 ? ' favorito' : ' favoritos') : ''].filter(Boolean).join(' · ');
      clear.hidden = !selected.length && !pageQuery;
      info.classList.toggle('filtered', !clear.hidden);
      toggle.classList.toggle('has-filter', !!selected.length);
    }
    for (const [key,label] of Object.entries({all:'Todos',favorites:'Favoritos',recent:'Recentes',hidden:'Ocultos',legacy:'Servidor'})) {
      const choice = button(label, () => {
        appFilter = key;
        for (const option of filters.children) option.setAttribute('aria-pressed',String(option === choice));
        items();
      },'r5-pick');
      choice.setAttribute('aria-pressed',String(key === appFilter));
      if (key === 'legacy') choice.setAttribute('aria-label', 'Atalhos do Servidor');
      filters.append(choice);
    }
    search.addEventListener('input',() => { pageQuery = search.value; items(); });
    categorySelect.addEventListener('change', () => { appCategory = categorySelect.value; items(); });
    root.classList.remove('tools-open');
    root.replaceChildren(toolbar,controls,info,status,catalog);
    items();
    if (isAdmin()) root.append(section('Descoberta e inventário',discoveryPanel()));
    root.append(section('Recursos locais',row(...coreApps.map(([page,name]) => button(name,() => showPage(page))),
      button('Abrir portal do servidor', () => showPage('services')), button('Painel Ruby clássico', () => showPage('ruby-legacy')))));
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
    root.replaceChildren(element('p','r5-muted r5-results','Os modos ajustam o monitoramento e as tarefas da Ruby. Os serviços do Servidor mantêm sua configuração.'),cards);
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

  function wallpaperSource(key) {
    if (key === 'personal') return media.wallpaper && imagePath('wallpaper',media.wallpaper);
    if (key === 'plain') return '/images/ruby-wallpaper.webp';
    return ['pine','nocturne','dunes'].includes(key) ? '/images/ruby-wallpaper-' + key + '.webp' : null;
  }

  function wallpapers(save) {
    const container = element('div','r5-stack');
    const list = element('div','r5-wallpapers');
    list.setAttribute('role','group');
    list.setAttribute('aria-label','Fundo do painel');
    const state = {value:appearance.wallpaper,container};
    const file = imageInput();
    const status = element('div');
    const upload = button('Enviar e aplicar',() => change(true));
    const clear = button('Excluir minha imagem',() => confirmAction('Excluir minha imagem',
      'A cópia do fundo será removida da sua conta.', 'Excluir imagem', () => change(false)));
    function draw() {
      list.replaceChildren();
      clear.hidden = !media.wallpaper;
      const choices = {...backgrounds};
      if (media.wallpaper) choices.personal = 'Minha imagem';
      for (const [key,label] of Object.entries(choices)) {
        const option = button(label,() => {
          state.value = key;
          for (const pick of list.children) pick.setAttribute('aria-pressed',String(pick === option));
          feedback(status,'Use Salvar aparência para confirmar o fundo.');
        },'r5-pick');
        const url = wallpaperSource(key);
        const preview = element(url ? 'img' : 'span','r5-background-sample');
        if (url) { preview.alt = ''; preview.src = url; }
        option.prepend(preview);
        option.setAttribute('aria-pressed',String(key === state.value));
        list.append(option);
      }
    }
    async function change(sending) {
      const owner = session;
      upload.disabled = clear.disabled = save.disabled = true;
      try {
        const body = sending ? {bundle:await imageBundle(file.files[0],'wallpaper')} : {};
        if (owner !== session || !container.isConnected) return;
        media = await call('media',sending ? 'wallpaper_set' : 'wallpaper_clear',body);
        file.value = '';
        state.value = sending ? 'personal' : appearance.wallpaper === 'personal' ? 'plain' : appearance.wallpaper;
        paintAppearance({...appearance,wallpaper:state.value});
        draw();
        feedback(status,sending ? 'Fundo aplicado ao Início e aos Aplicativos.' : 'Imagem removida da sua conta.');
      } catch (err) { feedback(status,err.message,true); }
      finally { upload.disabled = clear.disabled = save.disabled = false; }
    }
    draw();
    container.append(element('h3','','Fundo do painel'),list);
    if (media.available) {
      container.append(field('Imagem da sua conta · PNG, JPEG ou WebP até 2 MiB',file),row(upload,clear));
    } else container.append(mediaHelp(),clear);
    container.append(status);
    return state;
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
      mobile_apps:['Aplicativos no celular',{minimal:'Só atalhos',summary:'Resumo e atalhos',expanded:'Filtros sempre visíveis'}],
      sidebar:['Menu no computador',{expanded:'Expandido',collapsed:'Recolhido'}],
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
    const wallpaper = wallpapers(save);
    form.append(element('h2','','Aparência'),fields,animation.wrap,wallpaper.container);
    if (isAdmin()) { drawWidgets(); form.append(widgets); }
    form.append(row(save),status);
    form.addEventListener('submit', async event => {
      event.preventDefault();
      save.disabled = true;
      const data = {...appearance, wallpaper:wallpaper.value, animation:animation.node.checked, widgets:enabled};
      for (const [key,control] of Object.entries(inputs)) data[key] = control.value;
      try {
        paintAppearance(await call('appearance','save',data));
        wallpaper.container.querySelector('.r5-status')?.remove();
        feedback(status,'Aparência salva nesta conta.');
      }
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
        [media.names['core-' + key] || entry[0],entry[1],() => showPage(key),entry[0]]);
      const found = links.concat(extra).filter(item => norm(item[0] + ' ' + (item[3] || '')).includes(q));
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
    if (apps.status === 'fulfilled') {
      if (!registry) registry = apps.value;
      const list = [...apps.value.apps.filter(app => !app.hidden), ...knownApps().filter(app =>
        !apps.value.apps.some(item => usableUrl(item.url)?.href === app.url))];
      extra.push(...list.map(app => [displayName(app),'grid',() => appDetails(app),app.name]));
    }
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
      plugins:'r5Hub',timers:'r5Timers',backups:'r5Backup'}[page];
    for (const tab of document.querySelectorAll('[data-dock]')) {
      if (tab.dataset.dock === page) tab.setAttribute('aria-current','page'); else tab.removeAttribute('aria-current');
    }
    if (!session) return;
    const root = target ? byId(target) : null;
    if (root) feedback(root,'Carregando…');
    try {
      const [pref, personal] = await Promise.all([call('appearance'),call('media')]);
      if (!belongs()) return;
      media = personal;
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
      } else if (page === 'timers' && isAdmin()) {
        await window.renderRubyTimers(root, {element, row, button, field, input, select, checkbox,
          modal, heading, confirmAction, feedback, call, belongs, norm});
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
      const visual = node.dataset.dock ? appIcon(dockAssets[node.dataset.dock]) : icon(node.dataset.icon);
      node.replaceChildren(visual, element('span','r5-nav-label',label));
    }
    for (const [id,symbol] of Object.entries({menuBtn:'menu',settingsButton:'settings',
      r5Activity:'activity',r5Sidebar:'panel',r5MenuClose:'x',logout:'logout'})) byId(id).replaceChildren(icon(symbol));
    byId('r5Search').prepend(icon('search'));
    const nav = document.querySelector('.r5-dock');
    nav.addEventListener('keydown',event => {
      if (!['ArrowRight','ArrowLeft','Home','End'].includes(event.key)) return;
      const tabs = [...nav.querySelectorAll('button')];
      const i = tabs.indexOf(event.target);
      if (i < 0) return;
      event.preventDefault();
      const next = event.key === 'Home' ? 0 : event.key === 'End' ? tabs.length - 1 :
        (i + (event.key === 'ArrowRight' ? 1 : -1) + tabs.length) % tabs.length;
      tabs[next].focus();
    });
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
      } catch (err) { toast(err.message); }
    });
    document.addEventListener('keydown',event => {
      if (session && !currentDialog && (event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        toggleMenu(false);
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
      appCategory = '';
      recent = [];
      media = emptyMedia;
      paintAppearance(defaults);
      for (const id of ['r5Dashboard','r5Apps','r5Hub','r5Modes','r5Appearance','r5Backup','r5Timers']) byId(id).replaceChildren();
    });
  }
  init();
})();
