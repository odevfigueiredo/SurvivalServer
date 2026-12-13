# Atualizações Ruby para Survival Server

A série Ruby complementa o portal do servidor 0.4.2. A API de saúde continua reportando **0.4.2**. Os pacotes nesta pasta contêm os deltas legíveis e podem ser reaplicados em cópias descartáveis para conferência.

| Etapa | Conteúdo | Base exigida |
| --- | --- | --- |
| [01 · Ruby Edition](01-edition/) | Painel, ícones locais, busca, filtros, favoritos, recentes e telemetria administrativa | Servidor 0.4.2 |
| [02 · Ruby Global](02-global/) | Tema nos módulos, formulários, login e busca nos serviços do Servidor | Ruby Edition |
| [03 · Catálogo](03-catalog/) | Visual consolidado, categorias nos serviços e lista de ZIMs autenticada | Ruby Global |
| [04 · Operações](04-operations/) | Saúde do Servidor, backups Restic, inventário, verificação, cartografia e central familiar | Ruby 3.0 |

## Preparar o código e reverter

Execute este comando para preparar uma etapa sobre uma **cópia descartável** da revisão anterior. A saída deve ser um diretório novo fora da base.

```bash
python3 deployment/ruby/prepare.py 1 /tmp/portal-base-042 /tmp/ruby-01
```

Use os números 2, 3 e 4 para as próximas etapas. Entre etapas, sobreponha os arquivos gerados a uma nova cópia descartável da etapa anterior. O preparador é reaplicável sobre a própria etapa. Ele valida os pontos de integração, serve ícones por uma lista explícita de tipos e preserva `static/app.js`. Os instaladores de cada pasta chamam o mesmo preparador. O checkout integrado já contém a quarta etapa e pode ser usado pelo comando de inicialização normal. Para tirar uma instalação da versão 0.4.1, use primeiro o atualizador do servidor com o código da revisão `516e4ac`, cuja aplicação ainda corresponde à 0.4.2 sem Ruby. Prepare então as quatro etapas em separado. Leve à instalação as saídas acumuladas, incluindo `ruby_family.py`, `ruby-collector.py`, `static/ruby.css`, `static/ruby.js` e `static/ruby-icons/`. O atualizador 0.4.2 tem uma lista de arquivos própria e rejeita uma fonte que já contém Ruby.

Antes de planejar uma implantação, conserve uma cópia do código anterior, do banco, da configuração e dos serviços. Para reverter, use a revisão anterior do código, conserve os bancos e restaure a configuração de serviço correspondente. O rollback do portal pode deixar o banco familiar guardado para uma reinstalação posterior.

## Coleta e catálogo ZIM

O coletor usa Linux, Python 3.10+, utilitários de rede locais e uma montagem por UUID. Use este exemplo em arquivo de configuração **fora do Git** e preencha o UUID do HD inspecionado no host.

```ini
SURVIVAL_RUBY_NAS_ROOT=/srv/survival
SURVIVAL_RUBY_DISK_UUID=
```

Preencha opcionalmente `SURVIVAL_RUBY_INTERFACE` para exibir o IPv4 somente no painel administrativo. Para progresso de blocos, configure `SURVIVAL_RUBY_TERRAIN_DIR` com a subpasta sob `Mapas Offline` e informe o total esperado em `SURVIVAL_RUBY_TERRAIN_TOTAL`. Sem esse total, a telemetria de `.part` exibe os bytes já alocados.

O modelo da [unidade de coleta](01-edition/system/survival-ruby-status.service.example) escreve em `/run/survival-ruby/status.json` e o [timer](01-edition/system/survival-ruby-status.timer.example) coleta em intervalos de cerca de 20 segundos. A interface usa snapshots recentes. O comando de diagnóstico da etapa 03 lê o snapshot atual. A lista de ZIMs ignora links, `.part` e arquivos com menos de 80 bytes, com limite de 2.000 arquivos e 30.000 entradas examinadas. O botão Atualizar acervo busca o snapshot disponível. A atualização do índice do Kiwix é uma tarefa separada e opcional no Servidor. Se a instalação já oferece a unidade `survival-kiwix-refresh.service`, ela pode ser integrada por quem administra o servidor após a validação da montagem.

## Operações e backups

Os modelos em `04-operations/system` dependem da configuração local. Os painéis exibem resultados das coletas e tarefas. As ações do navegador consultam esses resultados e alteram apenas dados da central familiar.

- **Coleta operacional.** Aponte `SURVIVAL_STORAGE_CHECK` para o caminho absoluto de um verificador de montagem que aceite `check`. Opcionalmente, configure `SURVIVAL_RUBY_MONITORED_UNITS` com nomes de unidades separados por espaço e `SURVIVAL_RUBY_ENERGY_CONFIG` com um arquivo que declare `PROFILE`. Os alertas ficam no portal, sem notificações push.
- **SMART e inventário.** Execute em Linux com o HD validado. O SMART depende de `smartctl` e de uma interface SATA ou USB compatível. O inventário exclui a pasta de sistema e limita a varredura. `integrity.py criar|verificar PASTA MANIFESTO.json` calcula SHA-256 no HD e guarda o manifesto fora da pasta examinada.
- **Restic.** Configure `SURVIVAL_RUBY_BACKUP_ROOT` e `SURVIVAL_RUBY_DATA_DIR` com caminhos absolutos, e `RESTIC_PASSWORD_FILE` com um arquivo local protegido. `backup.sh backup` copia os bancos SQLite e opcionalmente os arquivos de configuração explicitados como argumentos. `backup.sh check` verifica uma amostra do repositório e recupera os bancos em uma pasta temporária para validar a estrutura. Guarde a senha e uma cópia do backup fora do HD principal. O backup no mesmo HD compartilha o risco de falha física e cobre apenas os bancos e arquivos selecionados.
- **Cartografia.** `ibge.sh` prepara um ZIP bruto do IBGE BC25 para QGIS ou processamento posterior, com verificação do ZIP e SHA-256. A publicação no Survival Maps exige conversão e configuração próprias. O pacote cartográfico fica no HD.
- **Automação.** Os [modelos systemd](04-operations/system/) são exemplos para a configuração do Servidor. Opções de frequência da referência incluem coleta a cada 60 s, SMART a cada 30 min, inventário diário, backup diário e verificação semanal. Configure uma unidade para cada comando e a conta que o executará. Ajuste `ReadWritePaths` para os diretórios autorizados. Para tarefas dependentes do HD, configure a unidade de montagem correspondente e mantenha o verificador. Execute IBGE sob demanda com uma conta que tenha escrita apenas no diretório do acervo necessário.

Exemplos para adaptar os modelos em Linux, com dependências e permissões revisadas pelo administrador do host.

| Trabalho | Comando da unidade |
| --- | --- |
| Status operacional | `/usr/bin/python3 @RUBY4_DIR@/ops.py collect` |
| SMART | `/usr/bin/python3 @RUBY4_DIR@/ops.py smart` |
| Inventário | `/usr/bin/python3 @RUBY4_DIR@/ops.py inventory` |
| Backup | `/bin/bash @RUBY4_DIR@/backup.sh backup` |
| Verificação | `/bin/bash @RUBY4_DIR@/backup.sh check` |
| IBGE sob demanda | `/bin/bash @RUBY4_DIR@/ibge.sh` |

## Central familiar

O quadro de mensagens, checklist, estoque e cópias de favoritos ficam em `ruby-family.sqlite3`, na pasta de dados. O plano original continua no banco principal. Toda conta conectada pode consultar o quadro, confirmar segurança, enviar mensagens e gerenciar seu próprio JSON de favoritos. Somente administradores podem editar checklist e estoque ou limpar o quadro. As mensagens são compartilhadas, sem criptografia de ponta a ponta. O backup ZIP do portal cobre o catálogo gerenciado e o plano original. Preserve o banco familiar separadamente ou use o fluxo Restic acima.

## Verificação local

A tela de teste da etapa 02 é gerada sob demanda. Na pasta `SurvivalServer/` do repositório, execute `python deployment/ruby/02-global/tests/build_fixture.py` para recriar `fixture.html` ao lado do gerador.

```bash
python -m unittest discover -s tests -p `test_*.py`
python -m unittest discover -s deployment/ruby/03-catalog/tests
python tests/check_visual_ruby.py --channel msedge
```

O teste visual usa loopback, contas temporárias e snapshots sintéticos. O gerador de capturas aplica máscaras nos dados de rede e no QR. As tarefas do Servidor exigem uma validação adicional no Linux de destino.

