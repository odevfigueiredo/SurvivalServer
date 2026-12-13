<p align="center"><img src="../static/ruby-icons/home.webp" width="136" alt="Survival Server logo"></p>

# Survival Server

[Download v0.5.0](https://github.com/odevfigueiredo/SurvivalServer/releases/tag/v0.5.0) · [Português](../README.md) · [Gallery](galeria/README.md) · [All guides](README.md) · [Production recovery](desenvolvimento/PRODUCTION_RECOVERY.md)

Survival Server puts a digital library, a family workspace and local infrastructure tools on your own network. Core **0.5.0** serves managed files, search, accounts, authenticated previews, HTTP Range, ZIP backups and shared portal settings. Ruby Global provides the dashboard and ZIM catalog. Ruby 4.0 adds operational snapshots, household messages and checklists, inventory and Restic status.

## Ruby 5 Modular Edition

This development branch adds app shortcuts, local discovery, the Survival Hub, operational profiles and a backup center. The published v0.5.0 packages still contain the prior portal. Test Ruby 5 from this branch in a separate instance.

The launcher groups favorites and built-in resources around a responsive dock. App shortcuts can be filtered by category. The Refúgio logo combines a tent, a pine tree and two server bays in a single S. [Solid ruby logo](../static/brand/survival-server.png) · [Transparent mark](../static/brand/simbolo.svg) · [Visual identity and ImageGen prompts](portal/IDENTIDADE_VISUAL.md).

The [icon picker](galeria/ruby5/icones-1366.png) includes [52 Ruby icons](galeria/ruby5/icones-ruby.png), 40 alternative designs and the portal symbols. [Mobile navigation](galeria/ruby5/menu-390.png) · [Shortcut actions](galeria/ruby5/acoes-390.png).

The cabin opens Home. On phones, tap the filter button beside search to reveal the app categories and favorites. Use **Ajustes → Aparência → Aplicativos no celular** to choose a minimal view, a summary, or always-visible filters. The [login screen](galeria/android/android-login.png) offers a persistent session on trusted devices without saving the password.

Administrators can [manage timers](operacao/TIMERS.md) hosted on a Linux server with systemd. Editing requires the optional local helper. [Timer list](galeria/ruby5/timers-1366.png) · [Edit on mobile](galeria/ruby5/timer-editar-390.png)

![Ruby 5 dashboard with demonstration data](galeria/ruby5/inicio-1920.png)

[Migration and compatibility (Português)](portal/RUBY5.md) · [Validation report (Português)](desenvolvimento/RUBY5_VALIDACAO.md) · [Discovery (Português)](portal/DESCOBERTA.md) · [Plugin SDK](desenvolvimento/PLUGIN_SDK.en.md) · [Backup center (Português)](operacao/BACKUP_RUBY5.md)

| App shortcuts | Survival Hub | Mobile navigation |
| --- | --- | --- |
| [![App shortcuts](galeria/ruby5/apps-1366.png)](galeria/ruby5/apps-1366.png) | [![Plugin Hub](galeria/ruby5/hub-desktop.png)](galeria/ruby5/hub-desktop.png) | [![Mobile portal](galeria/ruby5/inicio-390.png)](galeria/ruby5/inicio-390.png) |

Choose **Personalizar para mim** from a shortcut’s menu to change the name and icon for your account. Settings offers five backgrounds and personal images. Install `survival/requirements-visual.txt` in the server’s Python environment to enable uploads. [Shortcut editor](galeria/ruby5/personalizar-390.png) · [Wallpaper gallery](galeria/ruby5/fundos.png).

Administrators can enable a [scheduled local inventory](galeria/ruby5/agendamento.png) and filter by service, IP or port. The server reads local metadata and keeps existing shortcuts until an administrator approves an update. Docker and Podman require the separate optional collector.

## Start locally

Python 3.10+ is sufficient for the managed library on Linux and Windows.

```bash
python server.py init
python server.py run
```

Open `http://127.0.0.1:8765` on the host. Use `run --lan` for a trusted LAN, or configure the Nginx HTTPS proxy. Referenced external roots and the Poppler PDF renderer require Linux. The server stack is optional.

## Settings and Android

Select the gear at the top of the portal or the Settings tab on mobile to change the starting page, library view and your password. Administrators can also set the server name, page size, previews, session duration, upload limit and server shortcuts. See [portal settings](portal/CONFIGURACOES.md) and [Android installation](instalacao/ANDROID.md).

The Android app connects to the running server on your Wi-Fi or hotspot and uses your existing account. Use the address and port shown in the portal under **Acesso na rede**. HTTPS requires a certificate trusted by the device.

[![Portal settings](galeria/classico/desktop/13-configuracoes.png)](galeria/classico/desktop/13-configuracoes.png)

[Ruby 5 on Android](galeria/README.md#android) · [Classic portal](galeria/README.md#portal-clássico)

## Deploy and operate

| Guide | Coverage |
| --- | --- |
| [Installation](instalacao/INSTALLATION.md) | Windows, Linux and first use |
| [Server deployment](instalacao/SERVIDOR.md) | Raspberry Pi, disk, systemd, Nginx, supplementary services and staging |
| [Services](operacao/SERVICES.md) | Local media, Kiwix, Docker, ntfy, Samba and licensing |
| [Recovery and backup](operacao/BACKUP_RESTORE.md) | Managed ZIP, encrypted Restic and independent copies |
| [Offline operation](operacao/OFFLINE_OPERATION.md) | Local networks, downloaded content and dependencies |

Commands for development and screenshot regeneration are in [CONTRIBUTING.md](../.github/CONTRIBUTING.md). The screenshots show the recovered portal with demonstration data and masked addresses. A general license is not declared in the repository. Third-party components retain their licenses.
