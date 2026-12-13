# Pesquisa técnica da Ruby 5

Consulta em 11 de dezembro de 2026. A análise usou a documentação de instalação e segurança, READMEs, árvores Git, definições de aplicativos e pontos de entrada nos repositórios públicos. No Edge com Playwright, verificamos as páginas públicas de umbrelOS, CasaOS, Homarr, Glance, NOMAD, IIAB e RACHEL em 1366 × 768. Esse exame cobre a composição e as demonstrações publicadas. Os painéis autenticados e o consumo energético em hardware das referências ficaram fora da medição.

## Matriz de decisões

| Referência | Interface e fluxo | Arquitetura, recursos e ARM64 | Rede e segurança | Decisão Ruby 5 |
| --- | --- | --- | --- | --- |
| [umbrelOS](https://umbrel.com/umbrelos) · [apps](https://apps.umbrel.com/) | Grade com ícones grandes, dock e navegação curta. Abrir um app é fácil, enquanto operar vários apps exige passar pelo catálogo e pelas telas de detalhe. | Sistema operacional com ciclo de aplicativos e Compose. Há imagem para Raspberry Pi 4/5. Consumo depende das imagens e processos instalados. | Serviços locais podem funcionar após instalação. A loja oficial e lojas comunitárias consultam origens externas. O modelo de containers amplia a responsabilidade de suporte e isolamento. | Grade e navegação curta. Aprovação explícita de manifesto e versão. Evitar importar YAML de execução comunitário. |
| [CasaOS](https://casaos.io/) · [AppManagement](https://github.com/IceWhaleTech/CasaOS-AppManagement/tree/debfa317f0f996b91b43210e8d57799461388704) | Lista de apps e armazenamento, status rápido e edição de atalhos. Volume de informações aumenta com o número de widgets. | Interface Vue e serviços Go para Linux e Docker. ARM64 é oferecido. Compose e metadados descrevem serviços instalados. | Catálogo e imagens pedem conexão durante a instalação convencional. Gerenciar volumes e containers exige privilégios no host. | Coletor separado e inventário mínimo. Editor com URL, categoria e ícone. |
| [Home Assistant](https://developers.home-assistant.io/) · [guia de apps](https://contributors.home-assistant.io/apps/) | Separação de integrações, apps, configuração e supervisão. Oferece configuração detalhada em troca de um fluxo de administração maior. | Core Python, frontend e Supervisor independentes. Apps por arquitetura e plataforma, com opções explícitas de configuração, rede e permissões. Supervisor tem requisitos próprios de implantação. | Integrações locais funcionam sem nuvem quando o dispositivo oferece acesso local. A existência de manifesto e permissões declaradas exige um mecanismo real de aplicação. | Schema versionado, compatibilidade e separação de módulos. Ativar apenas o tipo declarativo cujo acesso pode ser imposto pelo servidor. |
| [Homarr](https://homarr.dev/) · [código](https://github.com/homarr-labs/homarr/tree/23c8161310f4a80f181372abc7f19216b0ed136b) | Editor visual, grade e ícones por serviço. Painéis muito personalizados podem exigir ajustes em telas menores. | Aplicação com integrações e persistência e imagens para ARM64. O custo dos widgets depende da frequência e das integrações. | Painel e serviços locais podem operar por LAN. Integrações podem ter segredos próprios e dependência externa. Ícones de marcas exigem revisão individual. | Reordenar atalhos por arraste e teclado. Manter o catálogo de ícones local. |
| [Homepage](https://gethomepage.dev/configs/docker/) | Grade, estado de serviço, widgets e agrupamento. Administração via arquivos oferece previsibilidade e requer editar configuração. | Aplicação com imagem multiarch. Lê labels Docker para descoberta e propõe proxy de socket. | Disponibilidade e widgets dependem de fontes externas ou locais. Conceder socket direto amplia acesso ao host. | Leia labels por uma coleta administrativa separada. Preserve aliases e campos manuais ao reconciliar. |
| [Glance](https://github.com/glanceapp/glance/tree/2f28f8882da91fd3300aff77366346109e0968f4) | Dashboard de alta densidade com boa hierarquia. Configuração textual mantém a operação simples, com pouco suporte a edição visual. | Binário Go, implantação ARM64 e cache por widget. A frequência dos widgets determina o custo de requisições. | Pode servir recursos locais. Alguns widgets fazem chamadas externas por definição. | Usar poucas métricas e somente cache/contadores locais. Controlar atualização pela página ativa. |
| [YunoHost](https://yunohost.org/) · [catálogo](https://apps.yunohost.org/) | Ferramentas separadas para instalação, permissões, backup e recuperação. A administração tem mais etapas e explicita impactos. | Administração de Linux/Debian com empacotamento das aplicações, compatibilidade ARM por pacote e backups dependentes do app. | Catálogo classifica pacotes. Scripts de instalação e migração precisam de alta confiança e revisão. Disponibilidade offline depende das dependências. | Distinguir aprovação, instalação, desativação e reversão. Limitar rollback ao pacote declarado. |
| [Project N.O.M.A.D.](https://www.projectnomad.us/) · [código](https://github.com/Crosstalk-Solutions/project-nomad/tree/f0786a0fa5daf3f3fd6a8e9ee6d49f2bed0a836f) | Conhecimento, mapas, educação e IA agrupados por ferramentas. Download de acervo é uma tarefa separada. | Orquestra ferramentas e conteúdo local. CPU, RAM, espaço e disponibilidade ARM64 dependem do módulo. IA expande os requisitos. | Operação offline após preparação de imagens e acervo. Proveniência e espaço precisam ser avaliados para cada pacote. | Preservar ZIM e Survival Maps. IA local como integração futura sob demanda. |
| [Internet-in-a-Box](https://internet-in-a-box.org/) · [código](https://github.com/iiab/iiab/tree/ea9e120a30c757a770c3551e81a9a368d8d81b02) | Portal de conteúdos e serviços para LAN sem internet. A interface de administração separa preparação e uso. | Ansible, ARM/Raspberry Pi, módulos e hotspot conforme configuração. Conteúdo tende a dominar I/O e armazenamento. | Distribuição por LAN com preparação prévia. Cada função acrescenta serviços e portas que precisam de gestão. | Separar operação offline de instalação offline. Manter hotspot sob administração explícita. |
| [RACHEL](https://rachel.worldpossible.org/) · [RACHEL5](https://github.com/worldpossible/RACHEL5/tree/0f91ec3c45e7664105ef466f4913569580fb3864) | Portal de navegação com recursos por módulo; boa organização para dispositivos compartilhados. | Coleções pré-carregadas e hardware variável. Verificação ARM64 depende da edição e do conteúdo. | Bom uso sem internet após preparar módulos. Direitos de redistribuição variam por conteúdo. | Páginas declarativas locais. Preservar catálogos por idioma/tema e licenciamento individual. |

As comparações de recursos acima são qualitativas. Cada linha descreve dependências e a relação com rede e consumo de recursos. Nenhuma cifra de CPU, RAM ou energia é atribuída aos projetos sem reprodução no mesmo equipamento.

### Referências complementares

- **PrepperPi e PrepperDisk** inspiram a preparação e distribuição de conteúdo com a rede indisponível. A consulta ao produto comercial serviu para entender o fluxo de acesso, sem incorporar arquivos do produto. [PrepperPi](https://github.com/jmarler/prepperpi) · [PrepperDisk](https://www.prepperdisk.com/)
- **Portainer e Podman** cobrem o ciclo de vida de containers, que continua fora da interface de atalhos. O coletor usa somente projeção de metadados e campos de portas. [Portainer](https://github.com/portainer/portainer) · [Podman](https://github.com/podman-container-tools/podman)
- **Restic e ntfy** permanecem integrações independentes. A interface lê o comprovante de execução local do Restic e a instalação de produção já contém publicador ntfy. [Restic](https://github.com/restic/restic) · [ntfy](https://github.com/binwiederhier/ntfy)
- **Ícones**. Foram usados apenas os SVGs Lucide selecionados da revisão registrada abaixo. O sprite tem sua [licença](../../static/vendor/lucide-LICENSE.txt). Phosphor e Tabler foram comparados como bibliotecas lineares. Dashboard Icons e selfh.st Icons incluem marcas cuja redistribuição depende dos titulares. Os ícones históricos do Survival Server permanecem locais. [Lucide](https://lucide.dev/) · [Phosphor](https://github.com/phosphor-icons/core) · [Tabler](https://github.com/tabler/tabler-icons) · [Dashboard Icons](https://github.com/homarr-labs/dashboard-icons) · [selfh.st Icons](https://selfh.st/icons/)

### Projetos do proprietário

| Projeto | Evidência | Integração |
| --- | --- | --- |
| BackupGuardian | CLI Python com snapshots, verificação e exportação AES-GCM via dependência opcional | Adaptador de processo independente. A cópia do CLI é configurada no host e fixada por SHA-256. |
| ArcaOffline | APK e arquivos criptografados de backup | Depósito opaco por conta com SHA-256 e download do original. Pareamento e acesso temporário permanecem no aplicativo. |
| WikiAIOffline | Projeto de consulta offline e IA local | Pode ser cadastrado por URL após instalação independente. Runtime modular e consumo no Pi precisam de avaliação separada. |
| SignalSOS | Ferramentas de comunicação local | Mantém integração documentada. Uso em conjunto com a central familiar requer configuração. |
| FitPlanner | Repositório público encontrado sob a grafia `fitplanner` | Candidato a atalho manual. Uma integração específica requer que a aplicação ofereça uma origem própria compatível. |
| VaultOS | Consulta pública retornou HTTP 404 | Funcionalidade e licença não verificadas. |
| Centavento | Fora da auditoria pública | Nenhum código ou dado incorporado. |

O GitHub não informou licença reconhecida para os cinco projetos públicos do proprietário. Nenhuma licença geral foi aplicada ao Survival Server. O adaptador do Backup Guardian usa uma instalação separada autorizada pelo operador.

## Revisões e manutenção

O horário de atualização e a licença detectada vêm dos metadados do GitHub. A ausência de identificação exige ler os avisos específicos do ativo antes de redistribuir. `NOASSERTION` também pede verificação dos arquivos de licença.


| Repositório | Revisão publicada | Última atualização indicada | Licença detectada |
| --- | --- | --- | --- |
| getumbrel/umbrel | [c7f382f5](https://github.com/getumbrel/umbrel/tree/c7f382f5456fc5580cdc2660427b9c25acb83a0d) | 2026-12-08 | NOASSERTION |
| getumbrel/umbrel-apps | [40ace7b6](https://github.com/getumbrel/umbrel-apps/tree/40ace7b618df18bea8e199cf356b6a528e4c79d5) | 2026-12-11 | Sem identificação |
| getumbrel/umbrel-community-app-store | [1b147ae7](https://github.com/getumbrel/umbrel-community-app-store/tree/1b147ae7209f42ef37917a94af2d99cf5b77cc7d) | 2024-04-08 | Sem identificação |
| IceWhaleTech/CasaOS | [e099dd6b](https://github.com/IceWhaleTech/CasaOS/tree/e099dd6b4982a264663df2536a55bfea2ae5448a) | 2026-11-17 | Apache-2.0 |
| IceWhaleTech/CasaOS-UI | [400a22c1](https://github.com/IceWhaleTech/CasaOS-UI/tree/400a22c120e9f14b6e5c2276f9b79253acf95f35) | 2026-10-12 | Apache-2.0 |
| IceWhaleTech/CasaOS-AppManagement | [debfa317](https://github.com/IceWhaleTech/CasaOS-AppManagement/tree/debfa317f0f996b91b43210e8d57799461388704) | 2026-09-28 | Apache-2.0 |
| IceWhaleTech/CasaOS-AppStore | [00d7a654](https://github.com/IceWhaleTech/CasaOS-AppStore/tree/00d7a65411ac33e7105883c4b9fa78704527e8cf) | 2026-12-11 | Apache-2.0 |
| home-assistant/core | [eff54406](https://github.com/home-assistant/core/tree/eff54406339ae5fac8a1fa023b3dd3f5582bb492) | 2026-12-11 | Apache-2.0 |
| home-assistant/frontend | [10932997](https://github.com/home-assistant/frontend/tree/10932997d2d13996deb98242b2252616ff95a754) | 2026-12-11 | Apache-2.0 |
| home-assistant/supervisor | [fdf6e2b0](https://github.com/home-assistant/supervisor/tree/fdf6e2b0cdc0dcf30803a728899495cff892306c) | 2026-12-11 | Apache-2.0 |
| home-assistant/apps | [719a97d2](https://github.com/home-assistant/apps/tree/719a97d27efc0ab92a757f3d6639a1b61b1d6c7f) | 2026-12-09 | Apache-2.0 |
| home-assistant/apps-example | [78c68643](https://github.com/home-assistant/apps-example/tree/78c6864328ad291730785b07a9979d2540676c44) | 2026-11-23 | Apache-2.0 |
| homarr-labs/homarr | [23c81613](https://github.com/homarr-labs/homarr/tree/23c8161310f4a80f181372abc7f19216b0ed136b) | 2026-12-11 | Apache-2.0 |
| homarr-labs/dashboard-icons | [a3b1928c](https://github.com/homarr-labs/dashboard-icons/tree/a3b1928ca23eb004d33577c7473474aeb0d58bef) | 2026-12-02 | Apache-2.0 |
| gethomepage/homepage | [d563466f](https://github.com/gethomepage/homepage/tree/d563466fb49774966f0041f63b5fd51db807672f) | 2026-12-11 | GPL-3.0 |
| glanceapp/glance | [2f28f888](https://github.com/glanceapp/glance/tree/2f28f8882da91fd3300aff77366346109e0968f4) | 2026-12-09 | AGPL-3.0 |
| YunoHost/yunohost | [b2a4aa86](https://github.com/YunoHost/yunohost/tree/b2a4aa867b1d1e952e0152c050a97d059a4ba830) | 2026-12-09 | AGPL-3.0 |
| YunoHost/yunohost-admin | [e9152505](https://github.com/YunoHost/yunohost-admin/tree/e9152505d7727cc22547a774a81b52d0676d7687) | 2026-11-19 | AGPL-3.0 |
| YunoHost/apps | [5ac706ac](https://github.com/YunoHost/apps/tree/5ac706ac80e8edf489c9447a8c58c4021139d1fa) | 2026-12-09 | GPL-3.0 |
| Crosstalk-Solutions/project-nomad | [f0786a0f](https://github.com/Crosstalk-Solutions/project-nomad/tree/f0786a0fa5daf3f3fd6a8e9ee6d49f2bed0a836f) | 2026-12-10 | Apache-2.0 |
| iiab/iiab | [ea9e120a](https://github.com/iiab/iiab/tree/ea9e120a30c757a770c3551e81a9a368d8d81b02) | 2026-12-09 | GPL-2.0 |
| worldpossible/RACHEL5 | [0f91ec3c](https://github.com/worldpossible/RACHEL5/tree/0f91ec3c45e7664105ef466f4913569580fb3864) | 2025-02-05 | Sem identificação |
| jmarler/prepperpi | [998a8f1c](https://github.com/jmarler/prepperpi/tree/998a8f1c0beed00975b539c16acfeddd90f61c3a) | 2026-09-17 | MIT-0 |
| portainer/portainer | [042636a7](https://github.com/portainer/portainer/tree/042636a7360d06789f30cac713a5377fb46d4434) | 2026-12-10 | Zlib |
| restic/restic | [57c046da](https://github.com/restic/restic/tree/57c046da833dc5e0f2215ade845ea54155c82b2c) | 2026-12-08 | BSD-2-Clause |
| binwiederhier/ntfy | [8669d8f5](https://github.com/binwiederhier/ntfy/tree/8669d8f55d00c2c3b1681c69cafedc5367f610cc) | 2026-12-08 | Apache-2.0 |
| podman-container-tools/podman | [a8cb53cd](https://github.com/podman-container-tools/podman/tree/a8cb53cd23783e49307cc3965ec12248a44d8fa0) | 2026-12-10 | Apache-2.0 |
| lucide-icons/lucide | [a0a9aa6f](https://github.com/lucide-icons/lucide/tree/a0a9aa6f81ba6d9edce3d93eef9ca1326d24b3a0) | 2026-12-11 | ISC + MIT em ícones derivados do Feather |
| phosphor-icons/core | [2b75f3ad](https://github.com/phosphor-icons/core/tree/2b75f3ad12b420c9504ef05df8d2564a28f8500e) | 2026-01-06 | MIT |
| tabler/tabler-icons | [39628b9e](https://github.com/tabler/tabler-icons/tree/39628b9e7bed71aa7a75afb565faeadc6ce9c272) | 2026-12-10 | MIT |
| odevfigueiredo/ArcaOffline | [bbe4ad7a](https://github.com/odevfigueiredo/ArcaOffline/tree/bbe4ad7a6979d7112874a097cfe56085643cef1f) | 2026-12-04 | Sem identificação |
| odevfigueiredo/BackupGuardian | [4a8e9573](https://github.com/odevfigueiredo/BackupGuardian/tree/4a8e9573809f026c6cc68e6cf7e3d77fe8586d68) | 2026-12-04 | Sem identificação |
| odevfigueiredo/WikiAIOffline | [5c0bc928](https://github.com/odevfigueiredo/WikiAIOffline/tree/5c0bc92803ced604062b7afd8229ce9b2f9ac907) | 2026-12-04 | Sem identificação |
| odevfigueiredo/SignalSOS | [771d09bf](https://github.com/odevfigueiredo/SignalSOS/tree/771d09bfb7857d48194a144178355330bccd98db) | 2026-12-04 | Sem identificação |
| odevfigueiredo/fitplanner | [3df9ba83](https://github.com/odevfigueiredo/fitplanner/tree/3df9ba83531b85f01f84328551810173c9f94f3b) | 2026-12-04 | Sem identificação |
| odevfigueiredo/VaultOS | — | Inacessível | Sem identificação |
