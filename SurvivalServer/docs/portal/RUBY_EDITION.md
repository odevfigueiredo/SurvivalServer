# Ruby Edition e Ruby 4

O dashboard recuperado mantém a identificação visual **RUBY 3.0**. As centrais operacional e familiar exibem **Ruby 4.0**. O monitoramento usa arquivos JSON em `/run` produzidos por tarefas locais. Sem coleta recente, a interface informa indisponibilidade. A verificação de portas indica escuta TCP; a saúde interna é validada em cada serviço.

| Rota | Acesso |
| --- | --- |
| `/api/ruby-status` | Admin, snapshot de até 120 s |
| `/api/ruby4-ops` | Admin, snapshot de até 900 s |
| `/api/ruby-zim` | Leitores e admin |
| `/api/ruby4-family` | Leitores e admin; CSRF para escrita |

Em **Plano familiar**, as contas autenticadas podem enviar mensagens, confirmar segurança, consultar o quadro e salvar seus favoritos. O administrador mantém o checklist e os suprimentos. As mensagens são compartilhadas sem criptografia de ponta a ponta. Os favoritos são isolados por conta. O tópico familiar do ntfy informa que há atividade sem revelar as mensagens. [Backups da central](../operacao/BACKUP_RESTORE.md).
