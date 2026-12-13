'use strict';

// The page works with both the unprivileged reader and the optional local socket.
window.renderRubyTimers = async function(root, ui) {
  const {element, row, button, field, input, select, checkbox, modal, heading, confirmAction,
    feedback, call, belongs, norm} = ui;
  const days = {'':'Todos os dias',Mon:'Segunda',Tue:'Terça',Wed:'Quarta',Thu:'Quinta',
    Fri:'Sexta',Sat:'Sábado',Sun:'Domingo'};
  const labels = {start:'Retomar',stop:'Pausar',enable:'Ativar no boot e iniciar',
    disable:'Desativar no boot e parar',reset:'Restaurar configuração original'};
  const intervalText = value => value % 3600 === 0 ? value / 3600 + ' h' :
    value % 60 === 0 ? value / 60 + ' min' : value + ' s';
  const search = input('search');
  search.placeholder = 'Nome ou unidade';
  const list = element('div','r5-timer-list');
  const status = element('div');
  const intro = element('p','r5-muted');
  const summary = element('div');
  const refresh = button('Atualizar', () => load());
  let model;
  let busy = false;

  function scheduleText(s) {
    if (!s) return 'Agenda personalizada no servidor';
    return s.kind === 'calendar' ? days[s.day] + ' às ' + s.time :
      'A cada ' + intervalText(s.interval) + (s.after_end ? ' após o término' : ' após o início');
  }

  async function load(message = '') {
    refresh.disabled = true;
    try {
      const result = await call('timers');
      if (!belongs()) return;
      model = result;
      const active = result.items.filter(t => t.state === 'active').length;
      summary.textContent = active + ' de ' + result.items.length + ' ativos · Fuso do servidor ' + result.zone;
      intro.textContent = result.notice || 'Alterações afetam o servidor inteiro. Pausar não interrompe uma tarefa já iniciada.';
      if (message) feedback(status,message); else status.replaceChildren();
      draw();
    } catch (error) {
      if (belongs()) feedback(status,error.message,true);
    } finally { refresh.disabled = false; }
  }

  async function update(t, action, changes = {}) {
    if (!belongs() || busy) throw new Error('Atualize a página antes de alterar o timer.');
    busy = true;
    try {
      await call('timers',action,{unit:t.unit,revision:t.revision,confirm:true,...changes});
      if (belongs()) await load('Timer atualizado no servidor.');
    } finally { busy = false; }
  }

  function confirm(t, action) {
    const meanings = {
      start:'O agendamento será retomado agora. O início automático permanece como está.',
      stop:'O timer ficará parado até ser retomado ou iniciado no próximo boot. A execução atual continua.',
      enable:'O agendamento começará agora e nas próximas inicializações.',
      disable:'O timer será parado agora e não iniciará automaticamente.',
      reset:'Remove somente o ajuste criado no portal e recupera a agenda e o nome definidos no servidor.',
    };
    confirmAction(labels[action],t.name + ' · ' + meanings[action] +
      (['start','enable','reset'].includes(action) ? ' Uma tarefa vencida pode iniciar imediatamente.' : ''),
      'Confirmar',() => update(t,action));
  }

  function edit(t) {
    const {dialog,content} = modal('Editar timer');
    const form = element('form','r5-stack');
    const s = t.schedule;
    const name = input('text',t.name);
    name.maxLength = 80;
    name.required = true;
    const kind = select({calendar:'Horário fixo',interval:'Intervalo'},s.kind);
    const day = select(days,s.day || '');
    const clock = input('time',s.time || '03:00');
    clock.required = true;
    const calendar = element('div','r5-timer-fields');
    calendar.append(field('Repetir',day),field('Horário do servidor',clock));
    const numeric = (v,min,max) => {
      const node = input('number',v);
      node.min = min; node.max = max; node.required = true;
      return node;
    };
    const seconds = s.interval || Math.max(300,t.minimum);
    const unit = select({1:'Segundos',60:'Minutos',3600:'Horas'},
      String(seconds % 3600 === 0 ? 3600 : seconds % 60 === 0 ? 60 : 1));
    const every = numeric(seconds / Number(unit.value),1,2592000);
    const limits = () => {
      every.min = Math.ceil(t.minimum / Number(unit.value));
      every.max = Math.floor(2592000 / Number(unit.value));
    };
    unit.addEventListener('change',limits);
    limits();
    const boot = numeric(s.boot || 60,1,2592000);
    const after = select({start:'Após o início',end:'Após o término'},s.after_end ? 'end' : 'start');
    const interval = element('div','r5-timer-fields');
    interval.append(field('Repetir a cada',every),field('Unidade',unit),field('Contar a partir de',after),
      field('Atraso após o boot (s)',boot));
    const persistent = checkbox('Recuperar execução perdida ao iniciar',s.persistent);
    const accuracy = numeric(s.accuracy,1,3600);
    const jitter = numeric(s.jitter,0,86400);
    const details = element('details','r5-details');
    const params = element('div','r5-timer-fields');
    params.append(field('Tolerância (s)',accuracy),field('Atraso aleatório máximo (s)',jitter));
    details.append(element('summary','','Opções de tempo'),params);
    const save = element('button','r5-button r5-primary','Salvar alterações');
    const error = element('div');
    const preview = element('small','r5-muted');
    const values = () => ({accuracy:Number(accuracy.value), jitter:Number(jitter.value), persistent:persistent.node.checked,
      kind:kind.value,...(kind.value === 'calendar' ? {day:day.value,time:clock.value} :
        {interval:Number(every.value) * Number(unit.value),boot:Number(boot.value),after_end:after.value === 'end'})});
    function display() {
      for (const group of [calendar,interval]) {
        group.hidden = (group === calendar) !== (kind.value === 'calendar');
        group.querySelectorAll('select,input').forEach(node => node.disabled = group.hidden);
      }
      persistent.wrap.hidden = calendar.hidden;
      preview.textContent = scheduleText(values()) + ' · ' + model.zone;
    }
    form.append(element('small','r5-muted',t.unit),field('Nome do timer',name),field('Agendamento',kind),
      calendar,interval,persistent.wrap,details,preview,
      element('small','r5-muted',t.state === 'active' ?
        'Ao salvar, o timer é reiniciado. Uma tarefa vencida pode começar agora.' : 'O timer continuará parado.'),
      row(save,button('Cancelar',()=>dialog.close())),error);
    display();
    form.addEventListener('input',display);
    form.addEventListener('invalid',e=>{ if (details.contains(e.target)) details.open=true; },true);
    form.addEventListener('submit',async e => {
      e.preventDefault();
      save.disabled = true;
      try {
        await update(t,'save',{name:name.value.trim(),schedule:values()});
        dialog.close();
      } catch (err) { feedback(error,err.message,true); }
      finally { save.disabled = false; }
    });
    content.append(form);
    name.focus();
  }

  function draw() {
    if (!model) return;
    list.replaceChildren();
    for (const t of model.items) {
      if (!norm(t.name + ' ' + t.unit).includes(norm(search.value))) continue;
      const card = element('article','r5-card r5-timer');
      const active = t.state === 'active';
      const state = element('span','r5-tag',active ? 'Ativo' : t.state === 'failed' ? 'Falha' : 'Parado');
      if (active) state.classList.add('r5-running');
      const title = row(element('h3','',t.name),state);
      card.append(title,element('small','',t.unit),element('strong','',scheduleText(t.schedule)),
        element('small','',t.enabled ? 'Inicia com o servidor' : 'Início automático desligado'));
      if (active && t.next) card.append(element('small','','Próxima · ' + t.next));
      if (t.last) card.append(element('small','','Última ativação · ' + t.last));
      if (model.writable && t.editable) {
        const power = active ? 'stop' : 'start';
        const startup = t.enabled ? 'disable' : 'enable';
        const actions = row();
        if (t.schedule) actions.append(button('Editar',()=>edit(t),'','edit'));
        actions.append(button(labels[power],()=>confirm(t,power)));
        const more = element('details','r5-details');
        more.append(element('summary','','Inicialização e restauração'),button(labels[startup],()=>confirm(t,startup)));
        if (t.custom) more.append(button(labels.reset,()=>confirm(t,'reset'),'r5-text-button'));
        card.append(actions,more);
      } else card.append(element('small','','Somente leitura'));
      list.append(card);
    }
    if (model.items.length && !list.childElementCount) list.append(element('p','r5-empty','Nenhum timer encontrado.'));
  }

  search.addEventListener('input',draw);
  const toolbar = row(field('Buscar timer',search),refresh);
  toolbar.classList.add('r5-timer-toolbar');
  root.replaceChildren(intro,toolbar,summary,status,list);
  await load();
};
