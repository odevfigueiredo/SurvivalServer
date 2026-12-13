# Automações e scripts

As definições originais ficam nos [modelos systemd](../../deployment/production/rootfs/etc/systemd/system/). Revise dependências antes de habilitar qualquer tarefa.

Para alterar os horários, intervalos e a inicialização no próprio portal, consulte [Timers do servidor](TIMERS.md).

| Tarefa | Frequência encontrada | Requisitos |
| --- | --- | --- |
| survival-ruby-status | A cada 20 s de inatividade | Python, findmnt, /proc e volume validado |
| survival-ruby4-ops | Inicial em 90 s, depois 60 s | snapshots e estado de unidades |
| survival-ruby4-smart | Inicial em 3 min, depois 30 min | smartctl, HD, ponte USB compatível |
| survival-ruby4-inventory | Diário às 04:15 | leitura do HD |
| survival-ruby4-backup e check | Diário às 03:00 e domingo às 05:00 | Restic, chave privada e HD |
| survival-kiwix-refresh | Inicial em 5 min, depois 5 min | Kiwix, ZIM e montagem |
| survival-ntfy-alerts | Inicial em 45 s, depois 60 s de inatividade | ntfy local, ACL, credencial privada |
| survival-backup | Domingo às 03:00 | root, tar e ferramentas Debian |
| survival-ruby4-ibge, survival-topografia-rj, survival-acervo | Sob demanda | rede para baixar e HD validado; fonte do acervo ausente |

| Script | Operação e dependências |
| --- | --- |
| survival-storage | status, check e logs. Confere UUID, ext4 e escrita com util-linux; falha com disco errado ou ausente. |
| survival-network | status, clients, logs, recovery, prepare, confirm ID, rollback ID. Usa NetworkManager, iw e busctl; checkpoints requerem root. |
| survival-control | Menu root de energia, Docker, backups, rede e firewall. Confirma reboot/poweroff. |
| survival-energy | status, domestico, portatil e emergencia. Usa systemctl e ferramentas do Pi; perfil fica em /etc/survival-nas/energy.conf. |
| survival-fan.sh, survival-power.py | Serviços root ligados ao GPIO e pinagem do Pi. |
| survival-docker-firewall.sh | Atua no DOCKER-USER com iptables/ip6tables. Valide em console de laboratório. |
| survival-kiwix-start, survival-kiwix-refresh | Requerem montagem válida e ferramentas Kiwix. Atualizar o índice pode reiniciar Kiwix. |
| survival-backup, survival-backup-retention | Backup privado da configuração e retenção. Use --dry-run para simular; --apply exclui cópias segundo a política. |
| survival-beets | Repassa argumentos ao Beets Docker, música em leitura e configuração gravável. |
| survival-baixar-mapas | inicial, mundo, rio, brasil e america-do-sul. Requer curl, espaço e HD; usa arquivos parciais. |
| survival-baixar-topografia-rj | Python, rede e HD. Publica estado de prontidão após validar tiles. |
| ops.py | collect, inventory e smart. Usa systemctl, verificador de volume e smartctl opcional. |
| integrity.py | criar ou verificar PASTA MANIFESTO.json. SHA-256 e caminhos sem links. |
| backup.sh, ibge.sh | backup/check do Restic e download de ZIP bruto IBGE com SHA-256. |
| alertas.py | Sem argumentos, publica mudanças; --test envia aos dois tópicos. Falhas de entrega são mantidas pendentes. |

## ntfy

Crie um publicador com escrita em survival-admin e survival-familia, e leitores com ACL apenas no tópico adequado. Use o modelo local de publisher.json sem senha com permissão 0600. O publicador lê apenas ID e data da mensagem familiar mais recente, sem consultar seu texto. [Configuração oficial](https://docs.ntfy.sh/config/).
