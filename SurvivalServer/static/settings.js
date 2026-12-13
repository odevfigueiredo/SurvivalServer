'use strict';

(() => {
  const preferencesForm = $('#preferencesForm');
  const passwordForm = $('#changeOwnPassword');
  const serverForm = $('#serverSettingsForm');
  const serverFields = $('#serverSettingsFields');
  const reloadButton = $('#reloadServerSettings');
  const services = nasServices
    .filter(([, , , port]) => port !== 8446)
    .map(([name, , , port]) => [name, port]);
  services.splice(3, 0, ['Survival Maps', 8453]);
  let revision = null;
  let busy = false;

  function feedback(selector, message = '', state = '') {
    const element = $(selector);
    element.textContent = message;
    element.hidden = !message;
    element.dataset.state = state;
  }

  function setBusy(value) {
    busy = value;
    serverFields.disabled = value;
    reloadButton.disabled = value;
    serverForm.setAttribute('aria-busy', String(value));
  }

  function addServiceFields() {
    for (const [name, port] of services) {
      const row = text('div', 'settings-service-row', '');
      const title = text('div', 'settings-service-title', '');
      const portLabel = text('label', 'settings-visually-hidden', `Porta de ${name}`);
      const portField = document.createElement('input');
      const toggleLabel = text('label', 'settings-toggle', '');
      const toggle = document.createElement('input');
      title.append(text('strong', '', name), text('small', '', `Porta padrão ${port}`));
      portLabel.htmlFor = portField.id = `settingsPort-${port}`;
      portField.type = 'number';
      portField.min = '1';
      portField.max = '65535';
      portField.step = '1';
      portField.required = true;
      toggle.id = `settingsVisible-${port}`;
      toggle.type = 'checkbox';
      toggle.setAttribute('aria-label', `Exibir ${name}`);
      toggleLabel.append(toggle, text('span', '', 'Exibir'));
      row.append(title, portLabel, portField, toggleLabel);
      $('#settingsServices').append(row);
    }
  }

  function addDeploymentRow(label, value) {
    const row = text('div', '', '');
    const definition = text('dd', '', '');
    definition.append(value);
    row.append(text('dt', '', label), definition);
    $('#settingsDeployment').append(row);
  }

  function showDeployment(deployment) {
    $('#settingsDeployment').replaceChildren();
    addDeploymentRow('Conexão', `${deployment.scheme.toUpperCase()} · Porta ${deployment.port}`);
    addDeploymentRow('Acesso', deployment.lan_enabled ? 'Rede local' : 'Neste computador');
    addDeploymentRow('Pasta de dados', deployment.data_directory);
    if (deployment.external_roots.length) {
      const list = document.createElement('ul');
      for (const root of deployment.external_roots) list.append(text('li', '', `${root.category} · ${root.path}`));
      addDeploymentRow('Raízes externas indexadas', list);
    } else {
      addDeploymentRow('Raízes externas indexadas', 'Nenhuma pasta configurada');
    }
  }

  function renderServer(data) {
    const settings = data.settings;
    revision = data.revision;
    $('#settingsName').value = settings.name;
    $('#settingsPageSize').value = settings.page_size;
    $('#settingsPreviews').checked = settings.previews;
    $('#settingsSessionHours').value = settings.session_hours;
    $('#settingsUploadLimit').max = data.limits.upload_limit_mb;
    $('#settingsUploadLimit').value = settings.upload_limit_mb;
    $('#settingsUploadHelp').textContent = `Limite definido na inicialização: ${data.limits.upload_limit_mb} MiB.`;
    for (const [, port] of services) {
      $(`#settingsPort-${port}`).value = settings.service_ports[port] ?? port;
      $(`#settingsVisible-${port}`).checked = !settings.hidden_service_ports.includes(port);
    }
    showDeployment(data.deployment);
    serverForm.hidden = false;
  }

  function collectServerSettings() {
    const hiddenServicePorts = [];
    const servicePorts = {};
    for (const [, port] of services) {
      const configured = $(`#settingsPort-${port}`).valueAsNumber;
      if (configured !== port) servicePorts[port] = configured;
      if (!$(`#settingsVisible-${port}`).checked) hiddenServicePorts.push(port);
    }
    return {
      name: $('#settingsName').value.trim(),
      page_size: Number($('#settingsPageSize').value),
      previews: $('#settingsPreviews').checked,
      session_hours: $('#settingsSessionHours').valueAsNumber,
      upload_limit_mb: $('#settingsUploadLimit').valueAsNumber,
      hidden_service_ports: hiddenServicePorts,
      service_ports: servicePorts,
    };
  }

  async function loadServer() {
    const activeSession = session;
    if (activeSession?.role !== 'admin' || busy) return;
    setBusy(true);
    feedback('#settingsStatus', 'Carregando as configurações…');
    try {
      const data = await api('/api/settings', {signal: AbortSignal.timeout(10000)});
      if (session !== activeSession) return;
      renderServer(data);
      applyPortalSettings(data.settings);
      feedback('#settingsStatus');
    } catch (error) {
      if (session === activeSession) feedback('#settingsStatus', error.message, 'error');
    } finally {
      if (session === activeSession) setBusy(false);
    }
  }

  async function saveServer(event) {
    event.preventDefault();
    const activeSession = session;
    if (activeSession?.role !== 'admin' || busy || revision === null) return;
    const settings = collectServerSettings();
    setBusy(true);
    feedback('#settingsStatus', 'Salvando as configurações…');
    try {
      const data = await api('/api/settings', {
        method: 'PUT',
        signal: AbortSignal.timeout(10000),
        json: {settings, revision},
      });
      if (session !== activeSession) return;
      renderServer(data);
      applyPortalSettings(data.settings);
      feedback('#settingsStatus', 'Configurações salvas.', 'success');
    } catch (error) {
      if (session === activeSession) feedback('#settingsStatus', error.message, 'error');
    } finally {
      if (session === activeSession) setBusy(false);
    }
  }

  function showSettings() {
    if (!session) return;
    const preferences = readPreferences(session.username);
    $('#settingsRole').textContent = session.role === 'admin' ? 'Administrador' : 'Leitor';
    $('#prefStartPage').value = preferences.startPage;
    $('#prefLibraryView').value = preferences.libraryView;
    $('#passwordUsername').value = session.username;
    feedback('#preferencesStatus');
    if (session.role === 'admin' && revision === null) loadServer();
  }

  function savePreferences(event) {
    event.preventDefault();
    if (!session) return;
    const startPage = $('#prefStartPage').value;
    const libraryView = $('#prefLibraryView').value;
    try {
      localStorage.setItem(preferenceKey(session.username), JSON.stringify({startPage, libraryView}));
      switchView(libraryView === 'grid');
      feedback('#preferencesStatus', 'Preferências salvas neste dispositivo.', 'success');
    } catch {
      feedback('#preferencesStatus', 'Não foi possível salvar neste dispositivo.', 'error');
    }
  }

  async function changeOwnPassword(event) {
    event.preventDefault();
    const activeSession = session;
    if (!activeSession) return;
    const button = passwordForm.querySelector('button[type="submit"]');
    if (button.disabled) return;
    button.disabled = true;
    feedback('#passwordStatus');
    try {
      await api('/api/me/password', {
        method: 'PUT',
        signal: AbortSignal.timeout(10000),
        json: {current_password: $('#currentPassword').value, new_password: $('#newOwnPassword').value},
      });
      if (session !== activeSession) return;
      session = null;
      $('#loginUsername').value = activeSession.username;
      showAuth('Senha alterada. Entre novamente.');
      $('#loginPassword').focus();
    } catch (error) {
      if (session === activeSession) feedback('#passwordStatus', error.message, 'error');
    } finally {
      button.disabled = false;
    }
  }

  addServiceFields();
  preferencesForm.addEventListener('submit', savePreferences);
  passwordForm.addEventListener('submit', changeOwnPassword);
  serverForm.addEventListener('submit', saveServer);
  reloadButton.addEventListener('click', loadServer);
  document.addEventListener('survival:settings-open', showSettings);
  document.addEventListener('survival:page', event => {
    if (event.detail === 'settings') return;
    passwordForm.reset();
    feedback('#passwordStatus');
  });
  document.addEventListener('survival:logout', () => {
    revision = null;
    setBusy(false);
    passwordForm.reset();
    serverForm.reset();
    serverForm.hidden = true;
    for (const selector of ['#preferencesStatus', '#passwordStatus', '#settingsStatus']) feedback(selector);
    $('#settingsDeployment').replaceChildren();
  });
  if (session && $('#page-settings').classList.contains('active')) showSettings();
})();
