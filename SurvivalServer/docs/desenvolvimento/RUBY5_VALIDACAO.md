# Validação da Ruby 5

A validação usa dados de demonstração. Nenhuma instância de produção foi usada como alvo. O relatório separa Windows, ambientes Linux virtuais e Android emulado, porque eles reproduzem partes diferentes da instalação.

## Portal, acesso e migração

Os 122 casos passaram entre Windows e Linux. No Windows com Python 3.12, 114 passaram e oito exigiram Linux. Esses oito passaram na VM Ubuntu 24.04 x86-64 com Poppler e prlimit, junto de quatro testes compartilhados. Os dois testes de documentação verificam os links locais e a presença de todas as capturas no índice da galeria.

A execução no Windows incluiu assinatura Ed25519 com OpenSSL, a CLI real do Backup Guardian e um arquivo Arca de exemplo.

- **Playwright no Edge**. Login, navegação, leitura, atalhos e favoritos, temas, busca por teclado, prévia e reversão de perfil. A simulação bloqueia origens externas e verifica a ausência de overflow horizontal nas telas principais em 1920 × 1080, 1366 × 768, 768 × 1024, 390 × 844 e 320 × 720.
- **Regressão do Core**. Biblioteca com paginação, busca por conteúdo, download, upload com falha parcial, contas, alteração e revogação de senha, plano familiar, catálogo ZIM, painel clássico e permissões. As capturas de rede de laboratório usam endereço de exemplo e mascaramento do campo de endereço e do QR.
- **Acessibilidade**. Testes de foco, rótulo, identidade de leitor e navegação por teclado. O axe-core 4.10.3 verificou as regras automatizáveis WCAG 2 A/AA e 2.1 A/AA no login, Início, Aplicativos, Hub, Modos e Configurações em 1366 × 768, sem violações nessas telas. O resultado não substitui avaliação manual completa com leitor de tela.
- **Migração de dados**. Criação de esquema aditivo com banco prévio, verificação de persistência, ACL por conta, revogação após exclusão e teste de alteração concorrente de perfil. Rollback de plugin verificado por restauração transacional da revisão anterior. O rollback do Core usa uma cópia anterior validada.
- **Antes e depois**. [Painel clássico](../galeria/classico/desktop/02-dashboard.png) · [Início Ruby 5](../galeria/ruby5/inicio-1920.png) · [Tablet](../galeria/ruby5/inicio-768.png) · [Celular](../galeria/ruby5/inicio-390.png) · [320 px](../galeria/ruby5/inicio-320.png). A alteração visual destaca os atalhos, reduz o número de blocos no Início e distribui as operações em telas próprias.

A galeria contém 70 capturas. O reconhecimento de texto local não detectou endereços IPv4 nas imagens. A revisão também verificou os links e a ausência de campos de texto nos metadados PNG.

### Capturas complementares

| Fluxo | Evidências |
| --- | --- |
| Aplicativos | [Tela grande](../galeria/ruby5/apps-1920.png) · [Tablet](../galeria/ruby5/apps-768.png) · [Celular compacto](../galeria/ruby5/apps-320.png) |
| Conta de leitura | [Início](../galeria/ruby5/inicio-390-leitor.png) · [Apps](../galeria/ruby5/apps-390-leitor.png) |
| Ações e atalhos | [Menu em 1920 px](../galeria/ruby5/acoes-1920.png) · [Menu em 1366 px](../galeria/ruby5/acoes-1366.png) · [Editor](../galeria/ruby5/editor-atalho.png) · [Atalho personalizado](../galeria/ruby5/personalizado-390.png) |
| Preferências | [Ajustes](../galeria/ruby5/configuracoes.png) · [Tema claro](../galeria/ruby5/tema-claro.png) · [Ícones no desktop](../galeria/ruby5/icones-1920.png) · [Ícones no celular](../galeria/ruby5/icones-390.png) |
| Ferramentas | [Busca](../galeria/ruby5/busca.png) · [Descoberta](../galeria/ruby5/descoberta.png) · [Modos](../galeria/ruby5/modos.png) · [Backups](../galeria/ruby5/backups.png) |

## Acesso e timers

Os testes HTTP conferiram o cookie com e sem persistência, o encerramento da sessão e as permissões. O Edge exercitou os três modos de Apps no celular e a edição, pausa e retomada de uma agenda em 390 e 1366 px. As [capturas dos timers](../galeria/ruby5/timers-1366.png) usam dados de teste.

Em uma VM isolada Ubuntu 24.04 x86-64, um cliente sem privilégios usou o socket local para ajustar timers do systemd. Os serviços de destino executaram apenas uma operação vazia. A leitura funcionou com as dez unidades e também com as nove de produção sem o timer opcional. O painel respeitou o fuso do host mesmo quando o processo web tinha um fuso diferente. A validação incluiu mudanças de nome e horários, pausa, retomada, inicialização automática e restauração. A suíte também verificou rejeição de nomes e tempos inválidos, conflitos de edição e reversão em caso de falha. [Instalação no servidor](../operacao/TIMERS.md).

## Personalização e atualização automática

O Edge verificou a cor primária `#750327` na tela de login, no menu lateral, no dock e no botão de salvar a aparência com o tema claro. O Edge verificou a abertura e o fechamento do menu lateral, o retorno do foco no celular, as setas do dock e a preferência de movimento reduzido. No seletor, o teste contou 52 ícones Ruby e 40 originais, alternou entre as duas coleções e conferiu a sugestão de ícone para Immich. [Menu móvel](../galeria/ruby5/menu-390.png) · [Ações](../galeria/ruby5/acoes-390.png) · [Seletor](../galeria/ruby5/icones-1366.png).

O teste visual de 1920 px com administrador e os de 390 e 320 px com leitor exercitaram o envio de imagens, o nome por conta, o catálogo de ícones, a busca por nome original e personalizado, a persistência após recarga e a restauração do padrão. Na tela de 320 px, o teste saiu da conta, entrou com outro usuário e voltou à conta original para conferir o isolamento. Com o suporte a imagens desativado, a edição de nome, os ícones do catálogo e os cinco fundos locais continuaram disponíveis. As capturas usam somente dados temporários, com endereços de exemplo mascarados. [Atalho no celular](../galeria/ruby5/personalizar-390.png) · [Fundos](../galeria/ruby5/fundos.png) · [Frequência de descoberta](../galeria/ruby5/agendamento.png).

A suíte cobriu isolamento por conta, revogação de acesso, limpeza após exclusão, arquivos inválidos, dimensões, animação, metadados, políticas de frequência e preservação de um atalho após mudança de porta. Os testes de resposta 413 para arquivo e imagem foram repetidos três vezes no Windows. A consulta aos listeners locais do Windows retornou processos e portas. A coleta Linux, os endereços de containers e a atualização periódica usaram exemplos controlados nesta revisão. O timer opcional ainda precisa ser validado no host Linux.

## Descoberta e isolamento

- Em Windows, verificação HTTP de login, CSRF, papéis, associação de atalhos, favorito por conta, preservação de campos manuais, proposta de mudança de porta e remoção com registro de intenção. A interface informa quando as fontes Linux não estão disponíveis.
- Nas VMs Ubuntu 24.04.5, systemd e `ss` reais identificaram uma unidade transitória e um socket local sem presumir URL web. O renderizador gerou 128 arquivos, e as rotas Nginx em staging passaram no parser. No Windows, Git Bash verificou a sintaxe de 24 scripts de implantação e inicialização.
- Docker e Podman foram verificados por fixtures no motor de descoberta. A validação com daemon e serviços reais do Servidor ainda é necessária. O Core não acessa o socket. [Método de descoberta](../portal/DESCOBERTA.md).

## Plugins e backups

- O Hub passou por importação offline, rejeição de pacote malformado, autorização de hash e permissões, restauração de revisão, exportação byte a byte, ACL e remoção. A verificação Ed25519 usa OpenSSL real quando disponível. A URL compatível foi exercitada com fixtures. O teste HTTPS real resolveu commits e recusou repositórios públicos que não contêm manifesto.
- O adaptador executou a CLI Backup Guardian 0.3.0, incluindo cópia simples, cifrada, integridade e recuperação isolada. A suíte usa a dependência opcional `cryptography` para as provas de exportação. Uma amostra .arca do projeto irmão passou por importação e exportação opaca. ZIP do Core também pode ser criado, validado e restaurado para pasta isolada sem Guardian.
- O pacote [offline de exemplo](../../sdk/example/checklist.survivalplugin) pode ser validado com `python sdk/plugin.py verify sdk/example/checklist.survivalplugin`. Ele tem SHA-256 `d7cdba44fc9d5fe6239fbf21468d3f735b8f3130f6ed52c4c6a71b866237cab2`.

## Android

O APK de depuração com a marca em S passou por `assembleDebug` e `lintDebug`. A comparação de SHA-256 confirmou que o recurso `ic_survival.webp` dentro do APK é idêntico ao `home.webp` do portal. A validação desta revisão usou o emulador Android 15. O Raspberry Pi físico ainda precisa de uma verificação local.

A API do Core respondeu no host por loopback usando ADB reverse, e o app manteve o consentimento HTTP e o login. A validação abriu Início, Apps, Plugins, Modos e Ajustes. As sete capturas, incluindo as telas de conexão e login, em [galeria do Android](../galeria/README.md#android) exibem uma conta e uma instância de demonstração. O APK de distribuição permanece inalterado. Com **Manter conectado** marcado, a sessão foi preservada após encerrar o processo e reabrir o aplicativo. O teste pode ser repetido com `tests/check_android_ruby5.py` em um AVD descartável.

## Linux ARM64 e medidas

**Linux x86-64 em QEMU.** 100 testes na cópia usada na VM, 93 aprovados e sete pulados. Descoberta ao vivo e staging passaram. **Linux ARM64 em QEMU.** Descoberta, renderização e rotas em staging passaram. A primeira suíte com 100 testes reportou uma falha, 11 erros e sete pulos. O diagnóstico reproduziu um timeout de login em 4 s e mediu 4,95–5,33 s para uma derivação PBKDF2 de produção no emulador TCG. Uma repetição isolada de 42 testes, incluindo os 12 que falharam antes, passou com prazos de teste maiores, mantendo a derivação de produção intacta. O runner nativo configurado ainda precisa executar a suíte. O Raspberry Pi físico, disco USB, hd-idle e consumo elétrico ficaram fora do ensaio.

O benchmark compara `ee735a4` e uma cópia da Ruby 5 em VMs Ubuntu com rede restrita. Usa a mesma biblioteca SQLite fictícia de 50 registros, login fora da medição, 10 requisições de aquecimento e 60 leituras autenticadas de `/api/files?page=1&page_size=50` por execução. A ordem A-B-B-A reduz o efeito de aquecimento. Os intervalos são os dois valores de cada revisão.

| VM e versão | Mediana | p95 | VmRSS |
| --- | --- | --- | --- |
| x86-64 base | 49,2–51,1 ms | 60,1–60,2 ms | 26.848–26.852 KiB |
| x86-64 Ruby 5 | 54,8–56,0 ms | 61,9–66,1 ms | 24.848–24.904 KiB |
| ARM64 base | 71,7–71,9 ms | 78,9–79,6 ms | 25.448–25.460 KiB |
| ARM64 Ruby 5 | 78,6–79,2 ms | 92,2–97,8 ms | 23.472 KiB |

Nesse ensaio, a Ruby 5 usou menos memória residente e apresentou maior latência. A cópia testada em VM antecede pequenos ajustes finais na interface e no diagnóstico. Essas amostras não medem I/O no disco USB, energia ou carga com vários clientes. Para repetir, execute `python tests/benchmark_ruby5.py <checkout-base> <checkout-ruby5>` no convidado Linux.

## Comandos de verificação

Execute na pasta `SurvivalServer/` do repositório.

~~~sh
python -m pip install -r survival/requirements-visual.txt playwright
python -m unittest discover -s tests -p "test_*.py"
python tests/check_visual_ruby5.py --channel msedge --screenshots docs/galeria/ruby5
python tests/check_visual_hub.py --channel msedge --screenshots docs/galeria/ruby5
~~~

Os workflows acrescentam navegador, pacote offline, build de depuração Android e ARM64. A execução local dos testes não publica os resultados no GitHub.
