<p align="center">
  <img src="../static/ruby-icons/home.webp" width="76" alt="Survival Server" />
</p>

<h1 align="center">Survival Server</h1>

<p align="center">Bring files, encyclopedias and household services together on your local network.</p>

<p align="center">
  <a href="https://github.com/odevfigueiredo/SurvivalServer/releases/tag/v0.6.0">Release 0.6.0</a> ·
  <a href="GUIDE.md">Technical guide</a> ·
  <a href="instalacao/INSTALLATION.md">Installation</a> ·
  <a href="../../README.md">Português</a>
</p>

<p align="center">
  <a href="https://github.com/odevfigueiredo/SurvivalServer/actions/workflows/python-ci-survivalserver.yml"><img src="https://github.com/odevfigueiredo/SurvivalServer/actions/workflows/python-ci-survivalserver.yml/badge.svg?branch=main" alt="Test results for main" /></a>
</p>

## Components

- **Core** manages the library, search and user accounts on Linux and Windows.
- **Ruby** brings the catalog, household messages and service status into one dashboard.
- **Server** adds storage and optional services on Linux, including Raspberry Pi.

<details>
<summary><strong>Project structure</strong></summary>

The project lives in [`SurvivalServer/`](../). Run `cd SurvivalServer` from the repository root before following the guides.

| Path | Contents |
| --- | --- |
| [`server.py`](../server.py) | Server entry point and API |
| [`survival/`](../survival/) | Python modules, dependencies and starter guides |
| [`static/`](../static/) | Web portal, icons and wallpapers |
| [`android/`](../android/) | Android client |
| [`deployment/`](../deployment/) | Windows and Linux launchers, services and automation |
| [`sdk/`](../sdk/) | Plugin tools and example |
| [`tests/`](../tests/) | Automated tests and screenshot scripts |
| [`docs/`](README.md) | Guides, changelog and [gallery](galeria/README.md) |

The [`.github/`](../../.github/) folder at the repository root contains the test workflows and contribution guidelines.

</details>

> Use a trusted network. Keep independent backups off the primary drive.

[Security](../../.github/SECURITY.md) · [Recovery](desenvolvimento/PRODUCTION_RECOVERY.md) · [Contributing](../../.github/CONTRIBUTING.md)

<p align="center">
  <a href="galeria/ruby5/inicio-1920.png"><img src="galeria/ruby5/inicio-1920.png" width="88%" alt="Ruby 5 home screen with shortcuts and server status" /></a>
</p>
