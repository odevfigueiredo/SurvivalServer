<p align="center">
  <img src="static/ruby-icons/home.webp" width="76" alt="Survival Server" />
</p>

<h1 align="center">Survival Server</h1>

<p align="center">Reúna arquivos, enciclopédias e serviços da família na sua rede local.</p>

<p align="center">
  <a href="https://github.com/odevfigueiredo/SurvivalServer/releases/tag/v0.5.0">Versão 0.5.0</a> ·
  <a href="docs/README.md">Guia técnico</a> ·
  <a href="docs/instalacao/INSTALLATION.md">Instalação</a> ·
  <a href="docs/README.en.md">English</a>
</p>

<p align="center">
  <a href="https://github.com/odevfigueiredo/SurvivalServer/actions/workflows/python-ci-survivalserver.yml"><img src="https://github.com/odevfigueiredo/SurvivalServer/actions/workflows/python-ci-survivalserver.yml/badge.svg?branch=main" alt="Testes da branch main" /></a>
</p>

## Componentes

- **Core** organiza a biblioteca, a busca e as contas de acesso no Linux e no Windows.
- **Ruby** reúne o catálogo, os avisos da família e o estado dos serviços em um painel.
- **Servidor** acrescenta armazenamento e serviços opcionais no Linux, inclusive no Raspberry Pi.

<details>
<summary><strong>Estrutura do projeto</strong></summary>

| Caminho | Conteúdo |
| --- | --- |
| [`server.py`](server.py) | Inicialização do servidor e API |
| [`survival/`](survival/) | Módulos Python, dependências e guias de exemplo |
| [`static/`](static/) | Portal web, ícones e fundos |
| [`android/`](android/) | Aplicativo Android |
| [`deployment/`](deployment/) | Iniciadores para Windows e Linux, serviços e automações |
| [`sdk/`](sdk/) | Ferramentas e exemplo de plugin |
| [`tests/`](tests/) | Testes automatizados e captura de telas |
| [`docs/`](docs/README.md) | Guias, histórico e [galeria](docs/galeria/README.md) |
| [`.github/`](.github/) | Integração contínua, segurança e contribuição |

</details>

> Use uma rede confiável. Mantenha cópias dos dados fora do disco principal.

[Segurança](.github/SECURITY.md) · [Recuperação](docs/desenvolvimento/PRODUCTION_RECOVERY.md) · [Contribuição](.github/CONTRIBUTING.md)

<p align="center">
  <a href="docs/galeria/ruby5/inicio-1920.png"><img src="docs/galeria/ruby5/inicio-1920.png" width="88%" alt="Início do Survival Server Ruby 5 com atalhos e estado do servidor" /></a>
</p>
