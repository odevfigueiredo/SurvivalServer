<p align="center"><img src="static/ruby-icons/home.webp" width="120" alt="Ícone original do Survival Server"></p>

# Survival Server

[Baixar v0.5.0](https://github.com/odevfigueiredo/SurvivalServer/releases/tag/v0.5.0) · [English](README.en.md) · [Instalação](docs/INSTALLATION.md) · [Android](#android) · [Auditoria de produção](docs/PRODUCTION_RECOVERY.md)

**Biblioteca, comunicação familiar e administração local com ou sem internet.** O Survival Server reúne arquivos essenciais, enciclopédias, mapas, mídia e canais de comunicação em uma rede sob seu controle. O Core funciona sozinho. O Survival NAS acrescenta a infraestrutura Linux e os serviços opcionais. Ruby organiza o portal e apresenta os dados recolhidos no NAS.

## Ruby 5 Modular Edition

Esta branch de desenvolvimento acrescenta uma central de aplicativos, descoberta local, Survival Hub de plugins, modos operacionais e backups. O download público acima corresponde ao Core 0.5.0 da versão publicada. Para testar a Ruby 5, execute o código desta branch em uma instância de laboratório.

![Início da Ruby 5 em desktop com dados demonstrativos](screenshots/ruby5/inicio-1920.png)

| Aplicativos | Survival Hub | Modos |
| --- | --- | --- |
| [![Grade de aplicativos](screenshots/ruby5/apps-1366.png)](screenshots/ruby5/apps-1366.png) | [![Hub de plugins](screenshots/ruby5/hub-desktop.png)](screenshots/ruby5/hub-desktop.png) | [![Prévia do modo Standby](screenshots/ruby5/previa-standby.png)](screenshots/ruby5/previa-standby.png) |

| Início no celular | Aplicativos no celular | Revisão de plugin offline |
| --- | --- | --- |
| [![Início em 390 px](screenshots/ruby5/inicio-390.png)](screenshots/ruby5/inicio-390.png) | [![Aplicativos em 390 px](screenshots/ruby5/apps-390.png)](screenshots/ruby5/apps-390.png) | [![Revisão de pacote em 390 px](screenshots/ruby5/plugin-review.png)](screenshots/ruby5/plugin-review.png) |

As capturas usam banco temporário e dados de demonstração. Endereços privados, credenciais e QR de produção ficam fora da galeria.

[Auditoria, instalação e migração da Ruby 5](docs/RUBY5.md) · [Pesquisa e matriz](docs/RUBY5_PESQUISA.md) · [Testes e medições](docs/RUBY5_VALIDACAO.md) · [Descoberta](docs/DESCOBERTA.md) · [SDK de plugins](docs/PLUGIN_SDK.md) · [Backups](docs/BACKUP_RUBY5.md)

### Ruby 5 no aplicativo Android

Capturas do APK 1.0.1 no emulador Android 15 conectado ao portal de demonstração.

<p>
  <a href="screenshots/ruby5/android-inicio.png"><img width="18%" src="screenshots/ruby5/android-inicio.png" alt="Início no Android"></a>
  <a href="screenshots/ruby5/android-apps.png"><img width="18%" src="screenshots/ruby5/android-apps.png" alt="Aplicativos no Android"></a>
  <a href="screenshots/ruby5/android-hub.png"><img width="18%" src="screenshots/ruby5/android-hub.png" alt="Survival Hub no Android"></a>
  <a href="screenshots/ruby5/android-modos.png"><img width="18%" src="screenshots/ruby5/android-modos.png" alt="Modos operacionais no Android"></a>
  <a href="screenshots/ruby5/android-ajustes.png"><img width="18%" src="screenshots/ruby5/android-ajustes.png" alt="Ajustes no Android"></a>
</p>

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
| Core 0.5.0 | Autenticação, usuários, busca, filtros, upload, download por intervalos, grade e lista, prévias de imagem e PDF, backups ZIP do acervo gerenciado e configurações compartilhadas |
| Ruby 5 Modular | Grade personalizável, busca global, registro de atalhos, descoberta assistida, Hub declarativo, modos e central de backups |
| Ruby Global 3.0 | Portal responsivo, filtros de serviços, favoritos locais, telemetria administrativa e catálogo ZIM com atalho para Kiwix |
| Ruby 4.0 | Central operacional, SMART quando disponível, energia, inventário, estado de tarefas, backups Restic, mensagens, checklist, suprimentos e favoritos de mapas |
| Survival NAS | Validação do disco, automações Linux, HTTPS, scripts de manutenção, integração ntfy e serviços opcionais de mídia, arquivos e sincronização |
| Android | Conexão pela rede local, login com a conta do servidor e acesso à biblioteca e às configurações |

A biblioteca externa por referência e o renderizador de PDF usam Linux. O Core gerenciado e os fluxos familiares também funcionam no Windows. Jellyfin, Kavita, Navidrome, Swing Music, PiGallery2 e os demais produtos continuam tendo suas próprias contas, dependências e licenças. [Matriz de serviços](docs/SERVICES.md).

## Arquitetura

```mermaid
flowchart LR
  Client[Computadores e celulares na LAN] --> Core[Core HTTP local]
  Client --> Nginx[Nginx HTTPS no NAS]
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

Veja os [fluxos de dados e permissões](docs/ARCHITECTURE.md).

## Instalação e primeiro acesso

Use Python **3.10+**. Para o Core, um computador capaz de executar Python e armazenamento suficiente para seus arquivos bastam. Para o NAS, use Linux com systemd e reserve espaço para mídias e backups. Um Raspberry Pi 4 com HD ou SSD externo é uma opção de implantação.

```bash
python server.py init
python server.py run
```

Abra `http://127.0.0.1:8765` no próprio host. Para acessar de outro dispositivo na mesma rede confiável, inicie com `python server.py run --lan` e consulte **Acesso na rede**. Para HTTPS no NAS, use o proxy local e um certificado confiável pelos clientes.

- [Instalação padrão no Windows e Linux](docs/INSTALLATION.md)
- [Raspberry Pi, alimentação e disco USB](docs/RASPBERRY_PI.md)
- [Infraestrutura NAS e renderização de configuração](docs/NAS_DEPLOYMENT.md)
- [Rede local e hotspot](docs/NETWORKING.md) · [HTTPS](docs/HTTPS.md)

## Android

1. Atualize o Survival Server no Raspberry Pi e confirme que o portal abre em outro aparelho na mesma rede.
2. Instale o APK do Survival Server e conecte o Android ao Wi-Fi ou hotspot do Pi.
3. No app, informe o endereço que aparece em **Acesso na rede**. Use também a porta exibida e mantenha o protocolo do endereço.
4. Entre com a mesma conta que você usa no portal. Para alterar o endereço salvo, abra as opções de conexão do app. A engrenagem no portal e a aba **Ajustes** no celular abrem as configurações da sua conta e, para administradores, as do servidor.

Prefira HTTPS com um certificado confiável pelo Android. Use HTTP somente na sua rede local confiável, pois as credenciais trafegam sem criptografia nesse modo. [Configurar HTTPS](docs/HTTPS.md) · [Guia do Android](docs/ANDROID.md) · [Código do app](android/).

## Configurações

Clique na engrenagem no topo do portal. Cada conta pode escolher a página inicial, usar grade ou lista como visualização inicial e trocar a própria senha. As preferências ficam no dispositivo. A troca de senha encerra as sessões existentes da conta.

Administradores também podem alterar o nome do portal, a quantidade de arquivos por página, as miniaturas, a duração de novas sessões, o limite de upload e os atalhos dos serviços NAS. As alterações ficam no servidor e são carregadas pelos outros aparelhos. A tela reúne atalhos para contas, biblioteca, plano familiar, rede e operações.

A seção **Instalação ativa** mostra o estado de acesso, o armazenamento e as raízes externas. Para mudar a porta de escuta, o disco, o HTTPS ou os serviços do sistema, use a configuração da instalação no host. [Guia de configurações](docs/CONFIGURACOES.md) · [Implantação NAS](docs/NAS_DEPLOYMENT.md).

## Operação e administração

- **Arquivos e conhecimento.** Publique raízes Linux revisadas em modo somente leitura e reindexe. Instale o Kiwix para abrir enciclopédias do catálogo. [Armazenamento](docs/STORAGE.md).
- **Mídia.** Acesse filmes pelo Jellyfin, música pelo Navidrome ou Swing Music e livros e quadrinhos pelo Kavita. [Serviços e limites](docs/SERVICES.md).
- **Família e monitoramento.** Use o plano original e a central Ruby 4.0 para comunicação e preparação. O ntfy pode avisar sobre mudanças no NAS ou novas mensagens sem publicar o conteúdo delas. [Ruby e alertas](docs/RUBY_EDITION.md) · [Automações](docs/AUTOMATION.md).
- **Proteção e manutenção.** Use uma rede confiável, mantenha cópias fora do disco principal e confirme a restauração em uma pasta separada. [Backup e restauração](docs/BACKUP_RESTORE.md) · [Atualização e rollback](docs/UPGRADE.md) · [Segurança](SECURITY.md).
- **Sem internet.** Prepare mídias, ZIM, instaladores e imagens Docker antes de desconectar. [Operação offline](docs/OFFLINE_OPERATION.md) · [Solução de problemas](docs/TROUBLESHOOTING.md).

## Capturas

As imagens a seguir registram a interface publicada na v0.5.0 e o painel Ruby clássico. A galeria Ruby 5 aparece no início deste documento.

As capturas do portal foram geradas no Edge com dados fictícios e endereços e códigos QR ocultados.

| Desktop | Desktop |
| --- | --- |
| [![Biblioteca em grade](screenshots/desktop/05-biblioteca-grade.png)](screenshots/desktop/05-biblioteca-grade.png) | [![Central operacional](screenshots/desktop/08-operacoes.png)](screenshots/desktop/08-operacoes.png) |
| [![Portal NAS](screenshots/desktop/03-servicos-nas.png)](screenshots/desktop/03-servicos-nas.png) | [![Central familiar](screenshots/desktop/11-central-familiar.png)](screenshots/desktop/11-central-familiar.png) |

[Login](screenshots/desktop/01-login.png) · [Catálogo ZIM](screenshots/desktop/04-catalogo-zim.png) · [Lista](screenshots/desktop/06-biblioteca-lista.png) · [Gestão de arquivos](screenshots/desktop/07-gerenciar-arquivos.png) · [Backups e inventário](screenshots/desktop/09-backups-e-inventario.png) · [Contas](screenshots/desktop/10-contas.png) · [Acesso local](screenshots/desktop/12-acesso-local.png)

| Painel no celular | Família no celular |
| --- | --- |
| <img src="screenshots/mobile/02-dashboard.png" width="240" alt="Painel no celular"> | <img src="screenshots/mobile/11-central-familiar.png" width="240" alt="Central familiar no celular"> |

[Login](screenshots/mobile/01-login.png) · [Biblioteca](screenshots/mobile/05-biblioteca-grade.png) · [Acesso local](screenshots/mobile/12-acesso-local.png)

### Configurações

| Portal no computador | Preferências no celular | Administração no celular |
| --- | --- | --- |
| [![Configurações no computador](screenshots/desktop/13-configuracoes.png)](screenshots/desktop/13-configuracoes.png) | <img src="screenshots/mobile/13-configuracoes.png" width="240" alt="Preferências no navegador móvel"> | <img src="screenshots/mobile/14-configuracoes-servidor.png" width="240" alt="Configurações do servidor no navegador móvel"> |

### Aplicativo Android

As capturas mostram o APK 1.0.1 em um emulador Android 15, conectado a um servidor de demonstração. Endereços e códigos QR foram ocultados.

| Conexão | Login | Configurações do servidor | Configurações do app |
| --- | --- | --- | --- |
| <img src="screenshots/android/01-conexao.png" width="190" alt="Tela de conexão do aplicativo Survival Server"> | <img src="screenshots/android/02-login.png" width="190" alt="Login do portal no aplicativo Android"> | <img src="screenshots/android/03-configuracoes-servidor.png" width="190" alt="Configurações do servidor no Android"> | <img src="screenshots/android/04-configuracoes-app.png" width="190" alt="Configurações de conexão no Android com endereço ocultado"> |

| Início | Serviços do NAS | Biblioteca | Central familiar |
| --- | --- | --- | --- |
| <img src="screenshots/android/05-inicio.png" width="190" alt="Painel inicial do Ruby no Android"> | <img src="screenshots/android/06-servicos-nas.png" width="190" alt="Atalhos dos serviços do NAS no Android"> | <img src="screenshots/android/07-biblioteca.png" width="190" alt="Biblioteca de arquivos no Android"> | <img src="screenshots/android/08-central-familiar.png" width="190" alt="Central familiar no Android"> |

| Operações | Contas | Acesso na rede |
| --- | --- | --- |
| <img src="screenshots/android/09-operacoes.png" width="190" alt="Central operacional do Ruby no Android"> | <img src="screenshots/android/10-contas.png" width="190" alt="Gerenciamento de contas no Android"> | <img src="screenshots/android/11-acesso-na-rede.png" width="190" alt="Acesso na rede no Android com endereços e QR ocultados"> |

## Desenvolvimento

`server.py` contém o Core, `static/` o portal recuperado e `deployment/production/` os componentes operacionais e os modelos. `tests/` contém regressão e geração de capturas.

```bash
python -m unittest discover -s tests -p 'test_*.py'
python -m pip install playwright
python tests/capture_production.py screenshots --channel msedge
python tests/check_visual_settings.py --channel msedge --screenshots screenshots
```

[Contribuição](CONTRIBUTING.md) · [Histórico](CHANGELOG.md) · [Roadmap](docs/ROADMAP.md).

O repositório não declara uma licença geral. Os recursos de terceiros retêm suas licenças, incluindo o [gerador de QR MIT](static/vendor/qrcode-LICENSE.txt) e as licenças dos projetos indicadas na [matriz de serviços](docs/SERVICES.md).
