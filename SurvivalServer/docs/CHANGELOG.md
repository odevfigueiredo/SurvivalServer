# Registro de alterações

## 0.6.0 — Ruby 5 Modular Edition

- Cliente Android 1.1.0 com nova assinatura e instalação independente da versão 1.0.1.
- Tela de login renovada com sessão persistente opcional. Início com ícone de cabana e filtros recolhíveis em Apps no celular.
- Edição de timers do servidor via systemd, com acesso administrativo, pausa, retomada e restauração da agenda original.
- Textos e capturas atualizados para a nomenclatura Servidor. Credenciais temporárias nos testes e exclusão do diretório de chaves de acesso remoto do backup operacional.
- Dock responsivo, grade com favoritos e recursos locais, filtros por categoria, menu recolhível, busca por teclado, temas e widgets.
- Nova marca Refúgio no portal e no Android, com ícone adaptativo, fundo rubi sólido e símbolo transparente. Cinco fundos e 27 pictogramas locais.
- Seletor com 52 ícones Ruby de aplicativos e sistemas e 40 alternativas. Sugestão de ícone pelo nome do atalho.
- Menu lateral por grupos, painel de ações no celular e navegação por setas no dock. As transições respeitam a preferência por movimento reduzido.
- Nomes, ícones e imagens de fundo por conta. Envio opcional de PNG, JPEG e WebP pelo portal.
- Descoberta periódica de serviços locais, busca por IP e porta, identificação de processos no Windows e coletor opcional para containers no Linux.
- Registro de atalhos com favoritos e permissões por conta. Inventário por fontes locais com distinção de portas e revisão humana.
- Hub de plugins declarativos pela rede local ou GitHub com manifesto, compatibilidade, SHA-256, autorização e rollback.
- Perfis com prévia, concorrência controlada e monitoramento com cache. Standby pausa o polling da nova home.
- Central com backups consistentes do Core, Backup Guardian, comprovantes Restic e cópias cifradas do Arca.
- SDK, workflows e galeria com dados demonstrativos. [Escopo, auditoria e migração](portal/RUBY5.md).

## 0.5.0 — Configurações e aplicativo Android

- Engrenagem para ajustar as preferências do dispositivo e trocar a senha da própria conta.
- Painel administrativo para editar o nome do portal, a biblioteca, os limites de envio, a duração de novas sessões e os atalhos do Servidor.
- Cliente Android com conexão pelo endereço do servidor, autenticação com a conta existente e acesso às configurações e à biblioteca.
- Exportações autenticadas do manifesto e dos favoritos de mapas, disponíveis também no aplicativo.
- APK Android 1.0.1 assinado, com o ícone original e capturas das abas principais. Pacotes do Core para Windows, Linux e Raspberry Pi.

## Recuperação da produção — API 0.4.2

- Reconcilia a interface ativa no Raspberry Pi com os controles de segurança do Git. Inclui os atalhos ntfy e Kiwix da instalação.
- Recupera o publicador ntfy, o código Survival Maps, scripts operacionais, unidades systemd, proxies Nginx e cinco composições Docker parametrizáveis.
- Recupera favoritos legados da conta original, regrava a galeria com capturas sintéticas e publica a documentação em português e inglês.
- Registra componentes ausentes e a validação na [auditoria de produção](desenvolvimento/PRODUCTION_RECOVERY.md).

## Ruby 4.0 — Operações e central familiar

- Painel administrativo com saúde do HD, SMART, energia, alertas no portal, transferências e inventário. Modelos de coleta, backup Restic, verificação SHA-256 e ingestão de cartografia bruta do IBGE.
- Quadro familiar com confirmação de segurança, checklist e suprimentos. Favoritos de mapas ficam vinculados à conta. O Plano Familiar anterior continua disponível.
- Galeria atualizada após validar a etapa final no Edge. As oito capturas usam dados sintéticos e máscaras opacas em endereços e QR.

## Ruby 3.0 — Catálogo ZIM

- Visual Ruby consolidado e filtros por categoria nos serviços do Servidor. Catálogo ZIM disponível para leitores e administradores a partir de um snapshot da coleta.
- A busca ignora arquivos parciais, links e arquivos menores que o cabeçalho esperado. A coleta é limitada a 2.000 ZIMs e 30.000 entradas.

## Ruby Global 2.0 — Tema do portal

- Tema Ruby no login, navegação, módulos e diálogos. Busca na lista de serviços do Servidor. O patch altera apenas CSS e JavaScript Ruby.

## Ruby Edition 1.0 — Painel e telemetria

- Painel escuro com ícones locais, busca, filtros, favoritos e recentes por navegador e conta. Telemetria administrativa de HD, RAM, temperatura e portas, com coleta em intervalos de cerca de 20 segundos.

Os quatro deltas foram aplicados em sequência sobre o servidor 0.4.2. A versão da API permanece em **0.4.2**. Os comandos, dependências e procedimentos de rollback estão no [guia das etapas Ruby](../deployment/ruby/README.md). A validação usou cópias descartáveis, navegador em loopback e simulações de tarefas Linux. Os serviços de produção e o Raspberry Pi exigem validação no ambiente de destino.

## 0.4.2 — Portal do Servidor e miniaturas

- Biblioteca em grade ou lista, com prévias de imagens de até 8 MiB e da primeira página de PDFs a até 320 px no Linux.
- Prévia PDF autenticada, limites de execução do Poppler e cache volátil de até 128 itens e 12 MiB. O catálogo e o download do original continuam disponíveis quando não há miniatura.
- Central de atalhos HTTPS locais com estado definido manualmente e visibilidade administrativa.
- Atualização por código sobre a base v0.4.1 integrada, com hashes de referência, snapshot privado do catálogo, preservação do código anterior e rollback. A instalação mantém o esquema SQLite e os índices das raízes existentes.

**Dependências e rollback.** Para miniaturas PDF, use Linux com `pdftoppm`, `prlimit` e `/proc`. Para reverter, pare o serviço e volte ao código anterior indicado pelo instalador. Preserve a configuração do serviço e o catálogo. Veja o [guia de atualização](instalacao/GUIA_DE_INSTALACAO.md#atualização-v042-e-prévias-no-portal).

**Validação.** No Windows, 43 testes passaram e 8 exclusivos de Linux ficaram pendentes. O Poppler nativo renderizou o PDF sintético a 320 px. No Edge, desktop e celular emulados passaram pela grade, lista, prévias e permissões de serviços com dados descartáveis. A miniatura real do Poppler foi fornecida ao teste de navegador por um renderizador substituto. As capturas usam máscaras opacas sobre endereços e QR. Os cinco hashes da base e a sintaxe Bash, Python e JavaScript foram conferidos. O fluxo Linux com `prlimit`, a instalação no Pi e o TLS real exigem validação no ambiente de destino.

## 0.4.1 — Biblioteca externa do servidor

- Catálogo externo somente leitura no Linux, com raízes configuradas, referências sem cópia, SHA-256 incremental, busca por metadados e por texto em TXT e Markdown e transferências HTTP por intervalos.
- A biblioteca gerenciada, os uploads e as permissões existentes continuam disponíveis. Arquivos externos são visíveis a todos os usuários autenticados. Edite os originais no Servidor e reindexe para atualizar o catálogo.
- Modo opcional de proxy HTTPS em loopback com validação de `Host` e `Origin`, cookies `Secure` e URL HTTPS para acesso e QR.
- Backup ZIP compatível com a versão anterior. Inclui somente dados gerenciados e omite referências, conteúdo externo e sessões. Faça backup separado das raízes e reindexe após a restauração.
- Modelos parametrizáveis de implantação e publicação em `deployment/`. A publicação exige confirmação `PUBLICAR` e acesso de leitura às raízes pelo usuário do serviço.

**Dependências.** O servidor continua usando Python 3.10+ e SQLite da biblioteca padrão. A indexação externa usa recursos Linux. Os modelos de implantação usam Bash e systemd. A publicação usa ferramentas POSIX de ACL. O modo HTTPS requer um proxy local e um certificado confiável nos clientes.

**Rollback.** Pare o serviço e preserve o código, a configuração e a pasta de dados. Se houve indexação, gere um backup gerenciado com a v0.4.1 e restaure-o em uma pasta validada antes de voltar ao código v0.4.0. Não abra a base contendo referências externas com a versão anterior. O [guia de instalação](instalacao/GUIA_DE_INSTALACAO.md#biblioteca-externa-no-servidor) detalha o procedimento.

**Validação.** A suíte no Windows descobriu 41 casos, executou 34 com sucesso e pulou 7 exclusivos do catálogo externo Linux. Os testes portáveis cobriram regressão HTTP, migração, omissão de dados externos no ZIP e proxy simulado em loopback. O smoke de desktop e celular emulado passou no Edge. A sintaxe dos modelos foi verificada com `bash -n`. A execução no Pi, a publicação com ACL e o TLS real exigem validação em Linux.
