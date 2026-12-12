# Validação da Ruby 5

A validação usa dados de demonstração. Nenhuma instância de produção foi usada como alvo. O relatório separa Windows, ambientes Linux virtuais e Android emulado, porque eles reproduzem partes diferentes da instalação.

## Portal, acesso e migração

No Windows com Python 3.12, 97 de 105 testes passaram. Os oito restantes exigem recursos Linux. A execução incluiu assinatura Ed25519 com OpenSSL, a CLI real do Backup Guardian e um arquivo Arca de exemplo.

- **Playwright no Edge**. Login, navegação, leitura, atalhos e favoritos, temas, busca por teclado, prévia e reversão de perfil. A simulação bloqueia origens externas e verifica a ausência de overflow horizontal nas telas principais em 1920 × 1080, 1366 × 768, 768 × 1024, 390 × 844 e 320 × 720.
- **Regressão do Core**. Biblioteca com paginação, busca por conteúdo, download, upload com falha parcial, contas, alteração e revogação de senha, plano familiar, catálogo ZIM, painel clássico e permissões. As capturas de rede de laboratório usam endereço de exemplo e mascaramento do campo de endereço e do QR.
- **Acessibilidade**. Testes de foco, rótulo, identidade de leitor e navegação por teclado. O axe-core 4.10.3 verificou as regras automatizáveis WCAG 2 A/AA e 2.1 A/AA no login, Início, Aplicativos, Hub, Modos e Configurações em 1366 × 768, sem violações nessas telas. O resultado não substitui avaliação manual completa com leitor de tela.
- **Migração de dados**. Criação de esquema aditivo com banco prévio, verificação de persistência, ACL por conta, revogação após exclusão e teste de alteração concorrente de perfil. Rollback de plugin verificado por restauração transacional da revisão anterior. O rollback do Core usa uma cópia anterior validada.
- **Antes e depois**. [Painel clássico](../screenshots/desktop/02-dashboard.png) · [Início Ruby 5](../screenshots/ruby5/inicio-1920.png) · [Tablet](../screenshots/ruby5/inicio-768.png) · [Celular](../screenshots/ruby5/inicio-390.png) · [320 px](../screenshots/ruby5/inicio-320.png). A alteração visual destaca os atalhos, reduz o número de blocos no Início e distribui as operações em telas próprias.

## Descoberta e isolamento

- Em Windows, verificação HTTP de login, CSRF, papéis, associação de atalhos, favorito por conta, preservação de campos manuais, proposta de mudança de porta e remoção com registro de intenção. A interface informa quando as fontes Linux não estão disponíveis.
- Nas VMs Ubuntu 24.04.5, systemd e `ss` reais identificaram uma unidade transitória e um socket local sem presumir URL web. O renderizador gerou 128 arquivos, e as rotas Nginx em staging passaram no parser. No Windows, Git Bash verificou a sintaxe de 24 scripts de implantação e inicialização.
- Docker e Podman foram verificados por fixtures no motor de descoberta. A validação com daemon e serviços reais do NAS ainda é necessária. O Core não acessa o socket. [Método de descoberta](DESCOBERTA.md).

## Plugins e backups

- O Hub passou por importação offline, rejeição de pacote malformado, autorização de hash e permissões, restauração de revisão, exportação byte a byte, ACL e remoção. A verificação Ed25519 usa OpenSSL real quando disponível. A URL compatível foi exercitada com fixtures. O teste HTTPS real resolveu commits e recusou repositórios públicos que não contêm manifesto.
- O adaptador executou a CLI Backup Guardian 0.3.0, incluindo cópia simples, cifrada, integridade e recuperação isolada. A suíte usa a dependência opcional `cryptography` para as provas de exportação. Uma amostra .arca do projeto irmão passou por importação e exportação opaca. ZIP do Core também pode ser criado, validado e restaurado para pasta isolada sem Guardian.
- O pacote [offline de exemplo](../sdk/example/checklist.survivalplugin) pode ser validado com `python sdk/plugin.py verify sdk/example/checklist.survivalplugin`. Ele tem SHA-256 `d7cdba44fc9d5fe6239fbf21468d3f735b8f3130f6ed52c4c6a71b866237cab2`.

## Android

O APK publicado 1.0.1 abriu a Ruby 5 no emulador Android 15. A API do Core respondeu no host por loopback usando ADB reverse, e o app manteve o consentimento HTTP e o login. A validação abriu Início, Apps, Plugins, Modos e Ajustes. As cinco capturas em [screenshots/ruby5](../screenshots/ruby5/) exibem uma conta e uma instância de demonstração. Nenhum novo APK foi assinado ou distribuído. O teste pode ser repetido com `tests/check_android_ruby5.py` em um AVD descartável.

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

~~~sh
python -m unittest discover -s tests -p "test_*.py"
python tests/check_visual_ruby5.py --channel msedge --screenshots screenshots/ruby5
python tests/check_visual_hub.py --channel msedge --screenshots screenshots/ruby5
~~~

Os workflows acrescentam navegador, pacote offline, build de depuração Android e ARM64. A execução local dos testes não publica os resultados no GitHub.
