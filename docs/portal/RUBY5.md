# Survival Server · Ruby 5 Modular Edition

A Ruby 5 organiza o portal existente em Início, Aplicativos, Survival Hub, Modos e Configurações. A API histórica do Core continua identificada como 0.5.0. Esta edição está na branch `feature/ruby-5-modular`. A tag pública `v0.5.0` continua vinculada à versão anterior.

## Auditoria do ponto de partida

A branch partiu de `ee735a4`, com `main` limpa e alinhada à referência local de `origin/main`. Um bundle Git com o histórico da branch foi verificado antes da migração de código. A [auditoria de recuperação](../desenvolvimento/PRODUCTION_RECOVERY.md) fornece evidências históricas da instalação no Raspberry Pi. O inventário atual do Pi, as versões das imagens dos serviços, os dispositivos USB e o estado efetivo dos timers ainda dependem de verificação local no equipamento. Um atalho preexistente mostra uma configuração do portal e pode apontar para um serviço já removido.

| Área auditada | Situação e decisão |
| --- | --- |
| Core | `server.py` concentra HTTP, autenticação, permissões, configurações, arquivos, backups e SQLite. As rotas anteriores foram mantidas. As rotas Ruby novas têm prefixo `/api/v1`. |
| Persistência | As migrações novas acrescentam tabelas, índices e gatilhos em SQLite. A exclusão de contas revoga os vínculos de aparência, atalhos e plugins. O acervo gerenciado, o catálogo externo e as configurações anteriores continuam com seus formatos. |
| Ruby Global e Ruby 4 | O painel Ruby clássico continua acessível em Aplicativos. Biblioteca ZIM, plano familiar, operações Ruby 4, inventário e recuperação continuam nas telas de origem. Os scripts históricos em `deployment/ruby/` são referências de versões anteriores. |
| Serviços e rede | O portal anterior tinha portas convencionais com ajustes de visibilidade. A central nova distingue atalhos configurados, propostas e evidência coletada. Proxy Nginx, certificados, montagem e systemd são configurados no host. |
| Segurança | A API local usa sessão, controle de acesso, verificação de origem e CSRF existentes. A descoberta e o Hub validam entradas antes de persistir. A interface renderiza texto declarativo sem injetar HTML comunitário. |
| Energia | Os coletores legados podem executar `statvfs`, testar portas ou listar pastas. Os perfis novos controlam operações da Ruby e preservam as políticas independentes e timers do Servidor. Nenhuma redução de spin-up nos coletores legados foi medida. |
| Backups | ZIP consistente do Core, rotina histórica Restic e snapshots Guardian têm escopos diferentes. A central mostra as opções que foram configuradas e oferece recuperação isolada. |
| Android | O aplicativo mantém o cliente WebView e as regras de acesso HTTP privado e HTTPS confiável. A nova navegação vem do endereço do portal. Um plugin declarativo fica disponível sem novo APK. |
| Produção | Os serviços encontrados no resgate histórico constam da [matriz](../operacao/SERVICES.md). Jellyfin, Immich, BookOrbit, Musonic, Beszel, Survival AI, Vaultwarden e outros só devem ser confirmados com coleta autorizada na instalação real. |

## Como testar e migrar

1. Prepare uma pasta de dados independente. Em uma cópia do código da branch, execute `python server.py --data <pasta-de-laboratorio> init` e `python server.py --data <pasta-de-laboratorio> run`. A porta padrão é 8765 em loopback. Use `--port` caso já esteja ocupada.
2. Entre, configure aparência, atalhos, modos e instale o pacote de exemplo seguindo o [SDK](../desenvolvimento/PLUGIN_SDK.md). Cadastro de atalhos e instalação por pacote funcionam sem internet.
3. Antes de migrar uma instalação real, guarde a revisão atual e um ZIP consistente do Core. Preserve à parte as configurações locais, biblioteca externa, dados Ruby familiares, as unidades específicas da instalação e o cofre de backups. A recuperação do ZIP protege o banco do Core e objetos gerenciados. [Backup e restauração](../operacao/BACKUP_RESTORE.md) · [Central Ruby 5](../operacao/BACKUP_RUBY5.md).
4. Renderize a árvore com `deployment/production/render.py` em uma pasta de staging. Revise o resultado e confira o usuário do serviço, seus caminhos graváveis, o proxy HTTPS e as permissões antes de qualquer implantação autorizada. Os scripts de instalação das versões históricas têm pré-condições próprias.
5. Restaure o ZIP de pré-migração em uma instância isolada e confira login, downloads, biblioteca, favoritos e atalhos. Para rollback, volte à revisão anterior com a cópia anterior do banco, conforme a janela de manutenção. Faça uma cópia do estado atual antes de trocar bancos para preservar alterações posteriores.

## Modos e standby

| Perfil | Frequência do painel | Novas tarefas pesadas | Consulta HTTPS do Hub |
| --- | --- | --- | --- |
| Equilibrado, Desempenho, Manutenção | 15 s | Permitidas | Permitida sob demanda |
| Standby | Manual | Pausadas | Permitida sob demanda |
| Ultraeconômico, Emergência | Manual | Pausadas | Limitado ao pacote local |
| Multimídia | 60 s | Pausadas | Permitida sob demanda |
| Sobrevivência offline, Privacidade | 120 s | Permitidas | Limitado ao pacote local |
| Personalizado | 0 para manual ou 15 a 300 s | Definidas pelo operador | Definida pelo operador |

A troca prévia e confirmada é transacional, usa revisão para resolver concorrência e registra quem fez a alteração. Reverter recupera as regras anteriores. O intervalo aplica-se ao painel inicial visível e autenticado. As tarefas pesadas controladas são descoberta, verificação de integridade e operações de backup administradas pelo portal. Operações já iniciadas podem concluir. Agendamento Guardian é uma política separada, opt-in, com runner configurado no host. Os perfis não administram frequência de CPU, Docker, serviços, firewall, suspensão ou rotas do Pi.

O dashboard combina arquivos de coleta existentes com contadores do kernel Linux coletados sob demanda. Cache de RAM, CPU, swap, uptime e temperatura fica em memória. Para mostrar I/O do disco, o administrador pode definir `SURVIVAL_RUBY_DISK_ID=/dev/disk/by-id/<id-do-disco>`. O dispositivo deve ser visível ao serviço. O código lê os contadores em sysfs sem abrir o disco. Um disco ocioso pode estar girando ou em standby. O widget informa somente o I/O observado. Para capacidade e comprovante de backup, a tela lê a coleta existente e exibe a idade da leitura.

O modo Standby elimina o polling do novo painel. Carregar manualmente a interface ainda pode consultar o banco, e uma instalação que guarda o SQLite no HD externo pode acordá-lo. Para medir consumo e repouso no Pi, compare períodos com carga equivalente e registre fontes, tempo em repouso, contagem de despertares e energia medida. SMART e identificação de spin-down dependem do suporte do adaptador USB e da configuração existente do hd-idle.

## Limites e compatibilidade

- **Meta de uso**. Python 3.10+ no Windows ou Linux. A [descoberta manual ou periódica](DESCOBERTA.md) consulta as portas locais no Windows e no Linux. Linux acrescenta systemd, rotas Nginx acessíveis e o coletor Docker/Podman opcional. Nenhuma varredura de outras máquinas da LAN é realizada. A descoberta depende das permissões e fontes acessíveis.
- **Plugins**. Páginas declarativas, URL pública GitHub com commit fixado, pacote offline, aprovação por hash, assinatura opcional, ACL, exportação, atualização manual e reversão de uma revisão. Runtime de containers, catálogos remotos, widgets de terceiros, dependências e ações privilegiadas exigem uma etapa própria de isolamento.
- **Aparência**. Sete temas do painel novo e preferências por conta. Há tamanho de ícone, ordem, grade/lista, densidade, acento, fundos locais e widgets em dois tamanhos. Cada conta pode [personalizar atalhos e enviar imagens](PERSONALIZACAO.md). As telas históricas mantêm o visual anterior.
- **Serviços**. Atalhos e descoberta leem metadados e registram aprovações. Controle de processos, atualização de outros serviços, firewall e ações de armazenamento permanecem com as ferramentas do host. A descoberta não dá privilégios de Portainer nem de administrador.
- **Backups**. ZIP Core e Guardian operam com destinos autorizados. Restic fornece estado coletado. Backups coordenados de bancos de terceiros, volumes Docker, unidade do sistema, TLS e configurações privadas precisam de estratégia por serviço. O restaurador do portal usa uma área nova.
- **Rede e notificações**. Acesso e QR do Core, histórico administrativo, diagnóstico sanitizado para exportação, coleta do Servidor e ntfy existente. Regras de notificação, alertas externos, configuração Wi-Fi/Tailscale e diagnóstico de rotas são independentes desta edição.
- **Apps companheiros e conteúdo offline**. A central recebe arquivos Arca cifrados por conta. Pareamento Arca, plugin Android dedicado e serviços de IA local ficam fora desta entrega. Kiwix, catálogo ZIM, mapas e acervo existentes continuam disponíveis conforme as respectivas instalações.

## Referências e guias

[Pesquisa e matriz](../desenvolvimento/RUBY5_PESQUISA.md) · [Validação e medições](../desenvolvimento/RUBY5_VALIDACAO.md) · [Descoberta](DESCOBERTA.md) · [SDK e operação offline](../desenvolvimento/PLUGIN_SDK.md) · [Backups](../operacao/BACKUP_RUBY5.md) · [Android](../instalacao/ANDROID.md) · [Roadmap](../desenvolvimento/ROADMAP.md)
