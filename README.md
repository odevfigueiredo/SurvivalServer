<p align="center">
  <img src="SurvivalServer/static/ruby-icons/home.webp" width="76" alt="Survival Server" />
</p>

<h1 align="center">Survival Server</h1>

<p align="center">Reúna arquivos, enciclopédias e serviços da família na sua rede local.</p>

<p align="center">
  <a href="https://github.com/odevfigueiredo/SurvivalServer/releases/tag/v0.6.0">Versão 0.6.0</a> ·
  <a href="SurvivalServer/docs/GUIA.md">Guia técnico</a> ·
  <a href="SurvivalServer/docs/instalacao/INSTALLATION.md">Instalação</a> ·
  <a href="SurvivalServer/docs/README.en.md">English</a>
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

A pasta [`SurvivalServer/`](SurvivalServer/) reúne o projeto. Entre nela com `cd SurvivalServer` para executar os comandos dos guias.

| Caminho | Conteúdo |
| --- | --- |
| [`server.py`](SurvivalServer/server.py) | Inicialização do servidor e API |
| [`survival/`](SurvivalServer/survival/) | Módulos Python, dependências e guias de exemplo |
| [`static/`](SurvivalServer/static/) | Portal web, ícones e fundos |
| [`android/`](SurvivalServer/android/) | Aplicativo Android |
| [`deployment/`](SurvivalServer/deployment/) | Iniciadores para Windows e Linux, serviços e automações |
| [`sdk/`](SurvivalServer/sdk/) | Ferramentas e exemplo de plugin |
| [`tests/`](SurvivalServer/tests/) | Testes automatizados e captura de telas |
| [`docs/`](SurvivalServer/docs/README.md) | Guias, histórico e [galeria](SurvivalServer/docs/galeria/README.md) |

A pasta [`.github/`](.github/) fica na raiz e contém os testes automáticos e as orientações para contribuir.

</details>

> Use uma rede confiável. Mantenha cópias dos dados fora do disco principal.

[Segurança](.github/SECURITY.md) · [Recuperação](SurvivalServer/docs/desenvolvimento/PRODUCTION_RECOVERY.md) · [Contribuição](.github/CONTRIBUTING.md)

<p align="center">
  <a href="SurvivalServer/docs/galeria/ruby5/SurvivalServer-D-Painel.webp"><img src="SurvivalServer/docs/galeria/ruby5/SurvivalServer-D-Painel.webp" width="100%" alt="Survival Server Ruby 5 em computador e celular, com atalhos, modos de operação, login e aplicativos para a rede local" /></a>
</p>
