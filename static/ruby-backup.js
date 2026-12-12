/* Offline backup controls for Ruby 5. API values only enter the DOM as text. */
(() => {
  "use strict";
  const el = (tag, text, cls) => {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  };
  const card = (title) => {
    const panel = el("section", undefined, "r5-card");
    panel.append(el("h3", title));
    return panel;
  };
  const button = (text, fn, main = false) => {
    const b = el("button", text, "r5-button" + (main ? " r5-primary" : ""));
    b.type = "button";
    b.addEventListener("click", fn);
    return b;
  };
  const field = (title, node) => {
    const label = el("label", title, "r5-field");
    label.append(node);
    return label;
  };
  const when = (ts) => Number.isFinite(ts) ? new Date(ts * 1000).toLocaleString("pt-BR") : "—";
  const choices = (values, selected) => {
    const menu = el("select");
    for (const [value, text] of values) {
      const option = el("option", text);
      option.value = value;
      option.selected = value === selected;
      menu.append(option);
    }
    return menu;
  };
  const reader = (file) => new Promise((resolve, reject) => {
    const r = new FileReader();
    r.addEventListener("load", () => resolve(String(r.result).split(",")[1]));
    r.addEventListener("error", () => reject(new Error("Não foi possível ler a cópia selecionada")));
    r.readAsDataURL(file);
  });
  function saveArchive(result) {
    const bytes = Uint8Array.from(atob(result.bundle), (c) => c.charCodeAt(0));
    const url = URL.createObjectURL(new Blob([bytes], {type: "application/octet-stream"}));
    const link = el("a");
    link.href = url;
    link.download = result.filename;
    link.hidden = true;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  window.renderRubyBackup = async (container, call) => {
    const message = el("p", "Carregando central de backups…", "r5-muted");
    message.setAttribute("role", "status");
    message.setAttribute("aria-live", "polite");
    const content = el("div", undefined, "r5-grid");
    container.replaceChildren(message, content);
    let pending = false;
    const refresh = async () => {
      const data = await call("snapshot");
      if (!container.contains(content)) return;
      const exec = async (action, payload, text, download = false) => {
        if (pending) return;
        pending = true;
        const controls = [...content.querySelectorAll("button,input,select")].filter((n) => !n.disabled);
        for (const node of controls) node.disabled = true;
        content.setAttribute("aria-busy", "true");
        message.textContent = "Executando operação…";
        try {
          const result = await call(action, payload);
          if (download) saveArchive(result);
          await refresh();
          message.textContent = result.recovery ? "Cópia de recuperação criada em " + result.recovery : text;
        } catch (error) {
          message.textContent = error.message || "Falha na operação de backup";
          try { await refresh(); } catch { /* keep operation error */ }
        } finally {
          content.removeAttribute("aria-busy");
          for (const node of controls) node.disabled = false;
          pending = false;
        }
      };

      const guardian = card("Backup Guardian");
      guardian.append(el("p", "Cópias consistentes da biblioteca gerenciada e do catálogo do Core. Referências externas e dados de outros serviços ficam de fora.", "r5-muted"));
      if (data.configured) {
        const formats = [["plain", "Snapshot sem criptografia"]];
        if (data.encrypted) formats.unshift(["sealed", "Exportação criptografada"]);
        const format = choices(formats, formats[0][0]);
        guardian.append(field("Formato", format), button("Criar backup", () => {
          const encrypted = format.value === "sealed";
          if (!window.confirm(encrypted ? "Criar backup criptografado agora?" : "Criar uma cópia privada sem criptografia?")) return;
          exec("create", {encrypted, confirm: true}, "Backup criado");
        }, true));
      } else {
        guardian.append(el("p", "Integração desativada. Configure a CLI, o SHA-256 e um cofre privado no host.", "r5-muted"));
      }

      const core = card("Arquivo ZIP do Core");
      core.append(el("p", "Cópia consistente do Core sem criptografia, em um destino autorizado no host.", "r5-muted"));
      if (data.core_configured) {
        core.append(button("Criar ZIP do Core", () => {
          if (window.confirm("Criar uma cópia privada sem criptografia?")) {
            exec("core", {confirm: true}, "Arquivo ZIP criado");
          }
        }, true));
      } else {
        core.append(el("small", "Configure um destino privado no host para criar o ZIP."));
      }

      const recovery = card("Verificação e recuperação");
      if (!data.snapshots.length) recovery.append(el("p", "Nenhuma cópia registrada neste servidor.", "r5-muted"));
      for (const item of data.snapshots) {
        const row = el("div", undefined, "r5-row");
        row.append(el("strong", when(item.created_at)), el("small", (item.kind === "core" ? "ZIP do Core" : item.encrypted ? "Criptografado" : "Sem criptografia")));
        if (item.verified_at) row.append(el("small", "Verificado " + when(item.verified_at)));
        if (item.kind === "core" ? data.core_configured : data.configured) {
          row.append(button("Verificar", () => exec("verify", {id: item.id}, "Integridade verificada")),
            button("Restaurar cópia", () => {
              if (window.confirm("Preparar uma recuperação isolada no cofre? Os dados ativos serão preservados.")) {
                exec("restore", {id: item.id, confirm: true}, "Cópia de recuperação criada");
              }
            }));
        }
        recovery.append(row);
      }

      const schedule = card("Agendamento");
      schedule.append(el("p", "Opcional. Requer configurar a tarefa de execução no host. A hora é em UTC.", "r5-muted"));
      const enabled = choices([["off", "Manual"], ["on", "Automático"]], data.policy.enabled ? "on" : "off");
      const hour = el("input");
      hour.type = "number";
      hour.min = "0";
      hour.max = "23";
      hour.step = "1";
      hour.required = true;
      hour.value = String(data.policy.hour);
      const format = choices([["sealed", "Criptografado"], ["plain", "Sem criptografia"]],
        data.policy.encrypted ? "sealed" : "plain");
      schedule.append(field("Política", enabled), field("Hora UTC", hour), field("Formato", format));
      schedule.append(button("Salvar política", () => {
        if (!hour.reportValidity()) return;
        const automatic = enabled.value === "on";
        if (automatic && !window.confirm("Autorizar uma tentativa diária de backup neste horário?")) return;
        exec("policy", {enabled: automatic, hour: Number(hour.value), encrypted: format.value === "sealed", confirm: automatic}, "Política salva");
      }));

      const arca = card("Arca Offline");
      arca.append(el("p", "Guarde cópias criptografadas exportadas pelo Android. A senha e os documentos abertos permanecem no aplicativo.", "r5-muted"));
      if (data.arca_configured) {
        const input = el("input");
        input.type = "file";
        input.accept = ".arca,application/octet-stream";
        arca.append(field("Arquivo .arca até 2 MiB", input), button("Guardar uma versão", async () => {
          const file = input.files[0];
          if (!file || file.size > 2 * 1024 ** 2 || !file.name.toLowerCase().endsWith(".arca")) {
            message.textContent = "Selecione um arquivo .arca de até 2 MiB.";
            return;
          }
          try {
            await exec("arca_import", {bundle: await reader(file)}, "Cópia Arca armazenada");
          } catch (error) { message.textContent = error.message; }
        }));
        for (const item of data.arca) {
          const row = el("div", undefined, "r5-row");
          row.append(el("small", when(item.created_at)), button("Exportar cópia", () => {
            exec("arca_export", {id: item.id}, "Exportação da cópia preparada", true);
          }));
          arca.append(row);
        }
      } else {
        arca.append(el("small", "Configure um cofre privado no host para habilitar cópias."));
      }

      const status = card("Estado e atividade");
      const restic = data.restic?.state;
      status.append(el("p", restic ? "Restic · " +
        ({ok: "concluído", error: "falha", running: "em execução"}[restic] || "indisponível") +
        " · " + when(data.restic.timestamp) : "Estado local do Restic indisponível.", "r5-muted"));
      status.append(el("p", "Verifique se o cofre está em outro disco físico. Uma cópia no mesmo disco não protege de falha física.", "r5-muted"));
      const labels = {create: "Criar", core: "Criar ZIP", restore: "Restaurar", verify: "Verificar", policy: "Salvar política",
        arca_import: "Importar Arca", arca_export: "Exportar Arca"};
      for (const item of data.history.slice(0, 10)) {
        status.append(el("small", (labels[item.action] || "Operação") + " · " +
          (item.status === "ok" ? "Concluída" : "Falhou") + " · " + when(item.ts)));
      }
      content.replaceChildren(guardian, core, recovery, schedule, arca, status);
    };
    try {
      await refresh();
      message.textContent = "";
    } catch (error) {
      message.textContent = error.message || "Central de backups indisponível";
    }
  };
})();
