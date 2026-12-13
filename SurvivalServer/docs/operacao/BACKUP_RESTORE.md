# Backup e restauração

| Fluxo | Conteúdo | Recuperação |
| --- | --- | --- |
| Core ZIP | Objetos gerenciados, contas e plano original; sem sessões e referências externas | Restaure em dados descartáveis e reindexe as raízes |
| Restic | Configurações selecionadas e cópias consistentes de `server.sqlite3` e do banco familiar quando presente | `backup.sh check` verifica o repositório e restaura uma cópia temporária do catálogo |
| Backup administrativo | Arquivos de sistema, unidades e serviços e inventário de pacotes, com SHA-256 | Revise os arquivos individuais antes de restaurar; o tar contém dados sensíveis |

O backup administrativo inclui as unidades do systemd e o auxiliar dos timers, quando instalado. A pasta de chaves do serviço de acesso remoto fica fora dessa cópia. As configurações de rede e de outros serviços ainda podem conter informações privadas. Guarde a cópia em local protegido e fora do repositório.

```bash
python server.py backup /caminho/backup.zip
python server.py --data /caminho/restore-validation restore /caminho/backup.zip --yes
python server.py --data /caminho/restore-validation doctor
```

O Restic exige repositório privado, arquivo de senha fora do Git, HD validado e espaço livre. Um backup no mesmo disco compartilha o risco de falha do disco. Preserve cópia em outro dispositivo e guarde a senha separadamente. A retenção do backup administrativo é uma tarefa separada, com `--dry-run` para inspeção.
