# Registro de alterações

## 0.4.2 — Portal NAS e miniaturas

- Biblioteca em grade ou lista, com prévias de imagens de até 8 MiB e da primeira página de PDFs a até 320 px no Linux.
- Prévia PDF autenticada, limites de execução do Poppler e cache volátil de até 128 itens e 12 MiB. O catálogo e o download do original continuam disponíveis quando não há miniatura.
- Central de atalhos HTTPS locais com estado definido manualmente e visibilidade administrativa.
- Atualização por código sobre a base v0.4.1 integrada, com hashes de referência, snapshot privado do catálogo, preservação do código anterior e rollback. A instalação mantém o esquema SQLite e os índices das raízes existentes.

**Dependências e rollback.** Para miniaturas PDF, use Linux com `pdftoppm`, `prlimit` e `/proc`. Para reverter, pare o serviço e volte ao código anterior indicado pelo instalador. Preserve a configuração do serviço e o catálogo. Veja o [guia de atualização](docs/GUIA_DE_INSTALACAO.md#atualização-v042-e-prévias-no-portal).

**Validação.** No Windows, 43 testes passaram e 8 exclusivos de Linux ficaram pendentes. O Poppler nativo renderizou o PDF sintético a 320 px. No Edge, desktop e celular emulados passaram pela grade, lista, prévias e permissões de serviços com dados descartáveis. A miniatura real do Poppler foi fornecida ao teste de navegador por um renderizador substituto. As capturas usam máscaras opacas sobre endereços e QR. Os cinco hashes da base e a sintaxe Bash, Python e JavaScript foram conferidos. O fluxo Linux com `prlimit`, a instalação no Pi e o TLS real exigem validação no ambiente de destino.

## 0.4.1 — Biblioteca externa NAS

- Catálogo externo somente leitura no Linux, com raízes configuradas, referências sem cópia, SHA-256 incremental, busca por metadados e por texto em TXT e Markdown e transferências HTTP por intervalos.
- A biblioteca gerenciada, os uploads e as permissões existentes continuam disponíveis. Arquivos externos são visíveis a todos os usuários autenticados. Edite os originais no NAS e reindexe para atualizar o catálogo.
- Modo opcional de proxy HTTPS em loopback com validação de `Host` e `Origin`, cookies `Secure` e URL HTTPS para acesso e QR.
- Backup ZIP compatível com a versão anterior. Inclui somente dados gerenciados e omite referências, conteúdo externo e sessões. Faça backup separado das raízes e reindexe após a restauração.
- Modelos parametrizáveis de implantação e publicação em `deployment/`. A publicação exige confirmação `PUBLICAR` e acesso de leitura às raízes pelo usuário do serviço.

**Dependências.** O servidor continua usando Python 3.10+ e SQLite da biblioteca padrão. A indexação externa usa recursos Linux. Os modelos de implantação usam Bash e systemd. A publicação usa ferramentas POSIX de ACL. O modo HTTPS requer um proxy local e um certificado confiável nos clientes.

**Rollback.** Pare o serviço e preserve o código, a configuração e a pasta de dados. Se houve indexação, gere um backup gerenciado com a v0.4.1 e restaure-o em uma pasta validada antes de voltar ao código v0.4.0. Não abra a base contendo referências externas com a versão anterior. O [guia de instalação](docs/GUIA_DE_INSTALACAO.md#biblioteca-externa-no-nas) detalha o procedimento.

**Validação.** A suíte no Windows descobriu 41 casos, executou 34 com sucesso e pulou 7 exclusivos do catálogo externo Linux. Os testes portáveis cobriram regressão HTTP, migração, omissão de dados externos no ZIP e proxy simulado em loopback. O smoke de desktop e celular emulado passou no Edge. A sintaxe dos modelos foi verificada com `bash -n`. A execução no Pi, a publicação com ACL e o TLS real exigem validação em Linux.
