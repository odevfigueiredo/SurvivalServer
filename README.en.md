# Survival Server

[Português](README.md) · [Production recovery](docs/PRODUCTION_RECOVERY.md)

Survival Server puts a digital library, a family workspace and local infrastructure tools on your own network. The Core serves managed files, search, accounts, authenticated previews, HTTP Range and ZIP backups. The recovered deployment reports **0.4.2**. Ruby Global provides the dashboard and ZIM catalog. Ruby 4.0 adds operational snapshots, household messages and checklists, inventory and Restic status.

![Recovered dashboard](screenshots/desktop/02-dashboard.png)

## Start locally

Python 3.10+ is sufficient for the managed library on Linux and Windows.

```bash
python server.py init
python server.py run
```

Open `http://127.0.0.1:8765` on the host. Use `run --lan` for a trusted LAN, or configure the Nginx HTTPS proxy. Referenced external roots and the Poppler PDF renderer require Linux. The NAS stack is optional.

## Deploy and operate

| Guide | Coverage |
| --- | --- |
| [Installation](docs/INSTALLATION.md) | Windows, Linux and first use |
| [NAS deployment](docs/NAS_DEPLOYMENT.md) | Raspberry Pi, disk, systemd, Nginx, supplementary services and staging |
| [Services](docs/SERVICES.md) | Local media, Kiwix, Docker, ntfy, Samba and licensing |
| [Recovery and backup](docs/BACKUP_RESTORE.md) | Managed ZIP, encrypted Restic and independent copies |
| [Offline operation](docs/OFFLINE_OPERATION.md) | Local networks, downloaded content and dependencies |

Commands for development and screenshot regeneration are in [CONTRIBUTING.md](CONTRIBUTING.md). The screenshots show the recovered portal with demonstration data and masked addresses. A general license is not declared in the repository. Third-party components retain their licenses.
