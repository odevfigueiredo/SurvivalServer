# Survival Server · Guia técnico

[← Apresentação](../../README.md) · [English](GUIDE.md)

A versão 0.6.0 inclui a [Ruby 5](portal/RUBY5.md) com atalhos personalizados, plugins e perfis de operação. Consulte o [índice de guias](README.md) para instalação, uso e manutenção.

## Índice

- [O que está disponível](#o-que-está-disponível)
- [Arquitetura](#arquitetura)
- [Instalação e primeiro acesso](#instalação-e-primeiro-acesso)
- [Android](#android)
- [Configurações](#configurações)
- [Operação e administração](#operação-e-administração)
- [Capturas](#capturas)
- [Desenvolvimento](#desenvolvimento)

## O que está disponível

| Componente | Funções |
| --- | --- |
| Core 0.6.0 | Autenticação, usuários, busca, filtros, upload, download por intervalos, grade e lista, prévias de imagem e PDF, backups ZIP do acervo gerenciado e configurações compartilhadas |
| Ruby 5 Modular | [Personalização](portal/PERSONALIZACAO.md), [descoberta](portal/DESCOBERTA.md), [plugins](desenvolvimento/PLUGIN_SDK.md), modos, [backups](operacao/BACKUP_RUBY5.md) e [timers](operacao/TIMERS.md) |
| Ruby Global 3.0 | Portal responsivo, filtros de serviços, favoritos locais, telemetria administrativa e catálogo ZIM com atalho para Kiwix |
| Ruby 4.0 | Central operacional, SMART quando disponível, energia, inventário, estado de tarefas, backups Restic, mensagens, checklist, suprimentos e favoritos de mapas |
| Survival Server | Validação do disco, automações Linux, HTTPS, scripts de manutenção, integração ntfy e serviços opcionais de mídia, arquivos e sincronização |
| Android | Conexão pela rede local, login com a conta do servidor e acesso à biblioteca e às configurações |

A biblioteca externa por referência e o renderizador de PDF usam Linux. O Core gerenciado e os fluxos familiares também funcionam no Windows. Jellyfin, Kavita, Navidrome, Swing Music, PiGallery2 e os demais produtos continuam tendo suas próprias contas, dependências e licenças. [Matriz de serviços](operacao/SERVICES.md).

## Arquitetura

```mermaid
flowchart LR
  Client[Computadores e celulares na LAN] --> Core[Core HTTP local]
  Client --> Nginx[Nginx HTTPS no servidor]
  Nginx --> Core
  Nginx --> Services[Aplicações nativas e Docker]
  Core --> Ruby[Páginas Ruby e APIs autenticadas]
  Ruby --> Snap[Snapshots de telemetria e operações]
  Timers[Timers systemd] --> Snap
  Timers --> Guard[Validação do disco]
  Guard --> Disk[Armazenamento externo]
  Core --> Disk
  Services --> Disk
  Disk --> Backup[ZIP gerenciado e Restic]
  Snap --> Ntfy[Publicador e servidor ntfy local]
  Ntfy --> Client
```

Veja os [fluxos de dados e permissões](desenvolvimento/ARQUITETURA.md).

## Instalação e primeiro acesso

Use Python **3.10+**. Se clonou o repositório, execute `cd SurvivalServer` na raiz para entrar na pasta de `server.py`. Para o Core, um computador capaz de executar Python e armazenamento suficiente para seus arquivos bastam. Para o servidor, use Linux com systemd e reserve espaço para mídias e backups. Um Raspberry Pi 4 com HD ou SSD externo é uma opção de implantação.

```bash
python server.py init
python server.py run
```

Abra `http://127.0.0.1:8765` no próprio host. Para acessar de outro dispositivo na mesma rede confiável, inicie com `python server.py run --lan` e consulte **Acesso na rede**. Para HTTPS no servidor, use o proxy local e um certificado confiável pelos clientes.

- [Instalação padrão no Windows e Linux](instalacao/INSTALLATION.md)
- [Raspberry Pi, alimentação e disco USB](instalacao/RASPBERRY_PI.md)
- [Infraestrutura do servidor e renderização de configuração](instalacao/SERVIDOR.md)
- [Rede local e hotspot](instalacao/NETWORKING.md) · [HTTPS](instalacao/HTTPS.md)

## Android

1. Atualize o Survival Server no Raspberry Pi e confirme que o portal abre em outro aparelho na mesma rede.
2. Instale o APK do Survival Server e conecte o Android ao Wi-Fi ou hotspot do Pi.
3. No app, informe o endereço que aparece em **Acesso na rede**. Use também a porta exibida e mantenha o protocolo do endereço.
4. Entre com a mesma conta que você usa no portal. Para alterar o endereço salvo, abra as opções de conexão do app. A engrenagem no portal abre as configurações da sua conta e, para administradores, as do servidor.

Prefira HTTPS com um certificado confiável pelo Android. Use HTTP somente na sua rede local confiável, pois as credenciais trafegam sem criptografia nesse modo. [Configurar HTTPS](instalacao/HTTPS.md) · [Guia do Android](instalacao/ANDROID.md) · [Código do app](../android).

## Configurações

Clique na engrenagem no topo do portal. Cada conta pode escolher a página inicial, usar grade ou lista como visualização inicial e trocar a própria senha. As preferências ficam no dispositivo. A troca de senha encerra as sessões existentes da conta.

Administradores também podem alterar o nome do portal, a quantidade de arquivos por página, as miniaturas, a duração de novas sessões, o limite de upload e os atalhos dos serviços do servidor. As alterações ficam no servidor e são carregadas pelos outros aparelhos. A tela reúne atalhos para contas, biblioteca, plano familiar, rede e operações.

A seção **Instalação ativa** mostra o estado de acesso, o armazenamento e as raízes externas. Para mudar a porta de escuta, o disco, o HTTPS ou os serviços do sistema, use a configuração da instalação no host. [Guia de configurações](portal/CONFIGURACOES.md) · [Implantação do servidor](instalacao/SERVIDOR.md).

## Operação e administração

- **Arquivos e conhecimento.** Publique raízes Linux revisadas em modo somente leitura e reindexe. Instale o Kiwix para abrir enciclopédias do catálogo. [Armazenamento](instalacao/STORAGE.md).
- **Mídia.** Acesse filmes pelo Jellyfin, música pelo Navidrome ou Swing Music e livros e quadrinhos pelo Kavita. [Serviços e limites](operacao/SERVICES.md).
- **Família e monitoramento.** Use o plano original e a central Ruby 4.0 para comunicação e preparação. O ntfy pode avisar sobre mudanças no servidor ou novas mensagens sem publicar o conteúdo delas. [Ruby e alertas](portal/RUBY_EDITION.md) · [Automações](operacao/AUTOMATION.md).
- **Proteção e manutenção.** Use uma rede confiável, mantenha cópias fora do disco principal e confirme a restauração em uma pasta separada. [Backup e restauração](operacao/BACKUP_RESTORE.md) · [Atualização e rollback](operacao/UPGRADE.md) · [Segurança](../../.github/SECURITY.md).
- **Sem internet.** Prepare mídias, ZIM, instaladores e imagens Docker antes de desconectar. [Operação offline](operacao/OFFLINE_OPERATION.md) · [Solução de problemas](operacao/TROUBLESHOOTING.md).

## Capturas

A [galeria](galeria/README.md) reúne as telas do [portal Ruby 5](galeria/README.md#ruby-5), do [aplicativo Android](galeria/README.md#android) e do [painel clássico](galeria/README.md#portal-clássico). As capturas usam dados de demonstração e ocultam os endereços e códigos QR.

## Desenvolvimento

`server.py` inicia o Core, `survival/` contém os módulos Python, `static/` o portal e `deployment/production/` os componentes operacionais e os modelos. `tests/` contém regressão e geração de capturas.

```bash
python -m unittest discover -s tests -p 'test_*.py'
python -m pip install -r survival/requirements-visual.txt playwright
python tests/capture_production.py docs/galeria/classico --channel msedge
python tests/check_visual_settings.py --channel msedge --screenshots docs/galeria/classico
```

[Contribuição](../../.github/CONTRIBUTING.md) · [Histórico](CHANGELOG.md) · [Roadmap](desenvolvimento/ROADMAP.md).

O repositório não declara uma licença geral. Os recursos de terceiros retêm suas licenças, incluindo o [gerador de QR MIT](../static/vendor/qrcode-LICENSE.txt) e as licenças dos projetos indicadas na [matriz de serviços](operacao/SERVICES.md).
