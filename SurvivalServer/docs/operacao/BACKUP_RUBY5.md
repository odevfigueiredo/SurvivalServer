# Backups na Ruby 5

A central de backups é limitada a administradores. Ela reúne o Backup Guardian, o estado local do Restic e as cópias criptografadas do Arca Offline. O Core funciona normalmente sem esses recursos.

| Recurso | Escopo |
| --- | --- |
| ZIP do Core | Exportação consistente sem criptografia para um destino autorizado. Funciona sem o Backup Guardian. |
| Backup Guardian | Cópia consistente do catálogo do Core, contas, ajustes e objetos gerenciados. Referências da biblioteca externa e sessões são excluídas pelo Core. |
| Restic | Leitura do registro local. Os scripts, destinos e timers existentes continuam independentes. |
| Arca Offline | Armazenamento opaco de arquivos criptografados exportados pelo Android. Cada conta administrativa vê as próprias cópias na interface. |

O Backup Guardian roda em outro processo, sob a conta do servidor. O adaptador chama os comandos documentados da CLI 0.3.0 com argumentos fixos. Para criptografia, a chave entra no processo por senha via entrada padrão. O navegador não recebe a chave. A CLI permanece em um projeto independente e precisa ser revisada pelo operador. O processo separado oferece isolamento da sessão web e do interpretador principal. Para isolamento adicional de arquivos e rede no Linux, aplique as restrições do serviço systemd e permissões do usuário no host.

## Configurar o Backup Guardian

1. Obtenha uma cópia revisada de [Backup Guardian](https://github.com/odevfigueiredo/BackupGuardian), fixe a revisão e mantenha a CLI fora da árvore de dados e do cofre. Calcule o SHA-256 do arquivo recebido com `sha256sum -- /caminho/backup_guardian.py` no Linux ou `Get-FileHash -LiteralPath 'C:\caminho\backup_guardian.py'` no Windows. Revise a origem e o conteúdo antes de aceitar o hash.
2. Crie um diretório de destino vazio e privado, preferencialmente em outro disco físico. No Linux, o diretório deve pertencer à conta do portal, com modo `0700`, e o portal não pode rodar como root. No Windows, restrinja as ACLs à conta local utilizada pelo portal. Em systemd, adicione somente o cofre autorizado a `ReadWritePaths=` e vincule a unidade ao ponto de montagem. Garanta que a conta do portal não possa gravar no diretório que fica sob a montagem quando o disco estiver ausente.
3. Defina as variáveis de ambiente no host antes de iniciar o servidor. Use caminhos absolutos e sem links simbólicos.

| Variável | Valor esperado |
| --- | --- |
| `SURVIVAL_GUARDIAN_CLI` | Caminho do `backup_guardian.py` revisado. |
| `SURVIVAL_GUARDIAN_SHA256` | SHA-256 hexadecimal da CLI instalada. |
| `SURVIVAL_GUARDIAN_VAULT` | Diretório privado já existente, separado dos dados ativos e do código. |
| `SURVIVAL_GUARDIAN_SCRATCH` | Opcional. Diretório temporário autorizado, fora dos dados e do cofre. Use mídia local protegida e com espaço suficiente. |
| `SURVIVAL_GUARDIAN_KEY_FILE` | Opcional. Arquivo de senha UTF-8 com uma linha de pelo menos 12 caracteres, fora dos dados e do cofre. No Linux, use modo `0400` ou `0600`, com propriedade da conta do serviço. |
| `SURVIVAL_CORE_BACKUP_VAULT` | Opcional. Diretório privado já existente para ZIPs do Core, sujeito às mesmas restrições do cofre. |
| `SURVIVAL_RUBY_RESTIC_STATUS` | Opcional. Caminho para o pequeno `backup.json` local produzido pelo Restic. Preferir o armazenamento do sistema. |

Para usar o formato criptografado, instale `cryptography` no mesmo ambiente Python do Survival Server. O [guia oficial do Backup Guardian](https://github.com/odevfigueiredo/BackupGuardian#preparar-a-criptografia-para-uso-offline) detalha como preparar wheels para uma instalação sem internet. Guarde a senha em mídia independente e teste uma recuperação. O formato `BGUARD1` admite no máximo 64 GiB menos 32 bytes por arquivo. O ZIP intermediário é gravado e removido em um diretório temporário privado. Discos sem criptografia podem conservar blocos de arquivos temporários após a remoção. Para materiais sensíveis, use um volume temporário criptografado. A criptografia do ZIP não muda as políticas do Restic.

## Criar e restaurar uma cópia

Abra **Backups** na Ruby 5. Use **Criar ZIP do Core** se configurou um destino para a cópia direta. Para usar o Backup Guardian, selecione o formato e confirme **Criar backup**. Snapshots comuns são cópias sem criptografia e permanecem no cofre. A alternativa criptografada salva apenas o arquivo `.bgc` no diretório publicado. Use **Verificar** para testar a cópia. Use **Restaurar cópia** para preparar dados em uma nova pasta `recovery/<identificador>/dados` dentro do cofre. A recuperação verifica hashes e a estrutura do catálogo e não muda o banco ativo. A pasta recuperada contém dados privados, mesmo quando o backup de origem foi criptografado.

Para recuperar sem depender do registro da Ruby 5, execute o Backup Guardian diretamente com a CLI da mesma versão. Escolha caminhos privados e destinos inexistentes.

```sh
# Snapshot comum
python backup_guardian.py verify /cofre/snapshots/IDENTIFICADOR
python backup_guardian.py restore /cofre/snapshots/IDENTIFICADOR /destino/arquivos-recuperados
python server.py --data /destino/core-recuperado restore /destino/arquivos-recuperados/survival-core.zip --yes

# Exportação criptografada
python backup_guardian.py unseal /cofre/sealed/IDENTIFICADOR.bgc /destino/coreserver.zip
python server.py --data /destino/core-recuperado restore /destino/coreserver.zip --yes
python server.py --data /destino/core-recuperado doctor
```

Para adotar uma recuperação, verifique a cópia em uma instância local separada. Depois, siga o [guia de restauração do Core](BACKUP_RESTORE.md) durante uma janela de manutenção. Preserve as raízes externas originais e reindexe-as após a restauração. A central não restaura dados de outros aplicativos nem copia bancos ativos diretamente.

## Ativar agendamento

O comportamento inicial é manual. Salve **Automático**, a hora UTC e o formato na central e confirme a política. Configure separadamente um agendador do host para chamar o comando abaixo dentro da hora autorizada, com o mesmo ambiente e a mesma conta sem privilégios do portal.

```sh
python -m survival.ruby_backup --data /dados-do-core --due
```

A política exige que a conta autora ainda seja administradora, respeita a regra de backup do modo atual e permite uma tentativa por dia UTC. Para tentar novamente após uma falha, use o backup manual. Duas operações que gravam o cofre não rodam em paralelo. Desativar a política impede novas execuções agendadas sem cancelar uma operação em andamento. Nenhuma tarefa é criada pelo portal. O arquivo `ruby-backups.sqlite3` guarda histórico, inventário e política fora do backup do Core, para que restaurar o catálogo não reative agendamentos. Preserve o registro separadamente se precisar manter o histórico de cópias e faça uma cópia consistente em vez de copiar o SQLite enquanto é gravado.

A escolha e a retenção do destino permanecem a cargo do operador. A central não apaga cópias publicadas. O navegador usa uma chamada de duração potencialmente longa, que pode estourar o prazo do proxy conforme o tamanho da operação. Verifique o histórico antes de repetir. Para acervos grandes, use o agendador ou a CLI. Garanta margem de espaço para o ZIP, os dados restaurados e os temporários. Uma cópia no mesmo disco físico não protege contra falha desse disco.

## Arca Offline

No [Arca Offline](https://github.com/odevfigueiredo/ArcaOffline), exporte um arquivo `.arca` e faça a importação manual pela central. O produto aceita até 20 versões de até 2 MiB por conta nesta interface, identifica a estrutura do cabeçalho `ARCAOF01` e verifica o SHA-256 no retorno. O armazenamento não recebe a senha e não verifica a autenticação criptográfica do conteúdo. Teste a restauração no Android com a senha original. Guarde cópias maiores diretamente em mídia privada e independente. O pareamento temporário continua sendo iniciado no próprio aplicativo e a aplicação não embute a interface do Arca.

## Verificação

A suíte do módulo executa a autorização, estado inativo, concorrência, falha de integridade, política e integração com o cache Restic. A verificação integrada com o Backup Guardian real fica disponível após definir `SURVIVAL_TEST_GUARDIAN_CLI` e, opcionalmente, `SURVIVAL_TEST_ARCA_FILE` para arquivos de teste aprovados.

```sh
python -m unittest discover -s tests -p 'test_ruby_backup.py' -v
```

A validação da Ruby 5 executou dez testes no Windows com o Backup Guardian 0.3.0, Python 3.12, `cryptography` 47.0.0 e o exemplo binário do Arca Offline. Incluiu criação, restauração, adulteração, senha incorreta e agendamento de execução única em pastas temporárias. As integrações do Raspberry Pi real, os serviços systemd de produção e o desempenho para grandes volumes não foram testados.
