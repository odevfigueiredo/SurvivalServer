<p align="center"><img src="static/ruby-icons/home.webp" width="120" alt="Original Survival Server icon"></p>

# Survival Server

[Download v0.5.0](https://github.com/odevfigueiredo/SurvivalServer/releases/tag/v0.5.0) · [Português](README.md) · [Production recovery](docs/PRODUCTION_RECOVERY.md)

Survival Server puts a digital library, a family workspace and local infrastructure tools on your own network. Core **0.5.0** serves managed files, search, accounts, authenticated previews, HTTP Range, ZIP backups and shared portal settings. Ruby Global provides the dashboard and ZIM catalog. Ruby 4.0 adds operational snapshots, household messages and checklists, inventory and Restic status.

## Ruby 5 Modular Edition

This development branch adds app shortcuts, local discovery, the Survival Hub, operational profiles and a backup center. The published v0.5.0 packages still contain the prior portal. Test Ruby 5 from this branch in a separate instance.

![Ruby 5 dashboard with demonstration data](screenshots/ruby5/inicio-1920.png)

[Migration and compatibility (Português)](docs/RUBY5.md) · [Validation report (Português)](docs/RUBY5_VALIDACAO.md) · [Discovery (Português)](docs/DESCOBERTA.md) · [Plugin SDK](docs/PLUGIN_SDK.en.md) · [Backup center (Português)](docs/BACKUP_RUBY5.md)

| App shortcuts | Survival Hub | Mobile navigation |
| --- | --- | --- |
| [![App shortcuts](screenshots/ruby5/apps-1366.png)](screenshots/ruby5/apps-1366.png) | [![Plugin Hub](screenshots/ruby5/hub-desktop.png)](screenshots/ruby5/hub-desktop.png) | [![Mobile portal](screenshots/ruby5/inicio-390.png)](screenshots/ruby5/inicio-390.png) |

## Start locally

Python 3.10+ is sufficient for the managed library on Linux and Windows.

```bash
python server.py init
python server.py run
```

Open `http://127.0.0.1:8765` on the host. Use `run --lan` for a trusted LAN, or configure the Nginx HTTPS proxy. Referenced external roots and the Poppler PDF renderer require Linux. The NAS stack is optional.

## Settings and Android

Select the gear at the top of the portal or the Settings tab on mobile to change the starting page, library view and your password. Administrators can also set the server name, page size, previews, session duration, upload limit and NAS shortcuts. See the [settings and Android installation instructions](README.md#android).

The Android app connects to the running server on your Wi-Fi or hotspot and uses your existing account. Use the address and port shown in the portal under **Acesso na rede**. HTTPS requires a certificate trusted by the device.

[![Portal settings](screenshots/desktop/13-configuracoes.png)](screenshots/desktop/13-configuracoes.png)

[Ruby 5 on Android](README.md#ruby-5-no-aplicativo-android) · [Screenshots from the published portal](README.md#aplicativo-android)

## Deploy and operate

| Guide | Coverage |
| --- | --- |
| [Installation](docs/INSTALLATION.md) | Windows, Linux and first use |
| [NAS deployment](docs/NAS_DEPLOYMENT.md) | Raspberry Pi, disk, systemd, Nginx, supplementary services and staging |
| [Services](docs/SERVICES.md) | Local media, Kiwix, Docker, ntfy, Samba and licensing |
| [Recovery and backup](docs/BACKUP_RESTORE.md) | Managed ZIP, encrypted Restic and independent copies |
| [Offline operation](docs/OFFLINE_OPERATION.md) | Local networks, downloaded content and dependencies |

Commands for development and screenshot regeneration are in [CONTRIBUTING.md](CONTRIBUTING.md). The screenshots show the recovered portal with demonstration data and masked addresses. A general license is not declared in the repository. Third-party components retain their licenses.
