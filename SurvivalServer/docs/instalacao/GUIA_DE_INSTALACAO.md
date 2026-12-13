# Survival Server — Guia de instalação e operação

Se estiver usando o código-fonte do GitHub, abra a pasta `SurvivalServer/` dentro do repositório. Ela contém `server.py` e os iniciadores em `deployment/`. Os exemplos usam essa pasta como ponto de partida.

## O que é

Servidor de biblioteca e arquivos para **rede local sem internet**, acessível pelo navegador de vários dispositivos. Não é um APK: o servidor roda em **Windows, Linux ou Raspberry Pi**, e os celulares usam o navegador Android/iOS conectado ao mesmo Wi-Fi local.

### Incluído

- Portal responsivo em português, tema escuro/vermelho, sem CDN e sem depender de serviços externos.
- Login por senha: administrador (`admin`) e leitor (`familia`, opcional).
- Upload de arquivos, importação no computador, download e visualização de PDFs, imagens, áudio e vídeos compatíveis.
- Pesquisa por nome, descrição e pelo texto de `.txt`, `.md`, `.csv`, `.json`, `.log`.
- Biblioteca organizada em categorias: Documentos, Manuais, Mapas, Vídeos, Wikipédia/ZIM, Guias, Outros.
- Streaming HTTP com suporte a requisições `Range` para mídias.
- SQLite local, senhas com PBKDF2-HMAC-SHA256, proteção CSRF, limite de tentativas de login.
- Backup completo em ZIP, restauração segura e validação SHA-256 dos arquivos.
- Arquivos de exemplo de planejamento familiar.

**Não incluído nesta versão:** hospedagem na internet, HTTPS automático, leitura de artigos ZIM dentro do próprio portal, IA, GPS, modo mesh, sincronização entre servidores, criptografia dos backups. Não é substituto do Arca Offline para documentos sensíveis.

## Requisitos

- Python 3.10 ou mais recente.
- Um PC, notebook ou Raspberry Pi ligado, com armazenamento suficiente.
- Roteador Wi-Fi local ou ponto de acesso que permita comunicação entre dispositivos. O roteador **não precisa estar conectado à internet**.
- Navegador Chrome, Firefox, Edge ou similar no celular ou PC.

## Windows 10/11

1. Instale o Python pelo site oficial antes da emergência: https://www.python.org/downloads/windows/
2. Extraia o ZIP do projeto.
3. Dê dois cliques em **`deployment/iniciar_windows.bat`** e crie uma senha de administrador de pelo menos 10 caracteres. Crie também uma senha diferente para a conta de leitura `familia`.
4. O terminal mostrará o endereço local. Use o endereço indicado pela sua instalação.
5. Conecte os celulares ao **mesmo Wi-Fi** do computador e abra o endereço pelo navegador. Na aba **Acesso na rede**, o portal também mostra a URL e um QR para compartilhar com outros aparelhos.
6. Se o firewall do Windows solicitar autorização, permita **apenas em redes Privadas**, não em redes Públicas.

Se preferir executar manualmente no terminal dentro da pasta do projeto:

```powershell
python server.py init
python server.py run --lan
```

## Linux ou Raspberry Pi OS

Para manter o acervo em um disco USB, siga a seção [Raspberry Pi com HD externo](#raspberry-pi-com-hd-externo).

```bash
cd /caminho/SurvivalServer
chmod +x deployment/iniciar_linux.sh
./deployment/iniciar_linux.sh
```

Também é possível executar:

```bash
python3 server.py init
python3 server.py run --lan
```

A porta padrão é **8765**. Para outra porta:

```bash
python3 server.py run --lan --port 9123
```

### Sobre o Wi-Fi sem internet

Você pode utilizar um roteador doméstico ligado apenas à energia elétrica (sem cabo de internet), um roteador de viagem ou um ponto de acesso local no computador. Se usar hotspot de celular, valide que os clientes conseguem trocar dados entre si: alguns modelos isolam dispositivos.

No Linux com NetworkManager, algumas placas Wi-Fi compatíveis com modo AP podem criar um hotspot com `nmcli`. Como a sintaxe varia entre versões/placas, configure e teste isso enquanto há internet disponível. Não é necessário ter internet para que aparelhos conectados ao mesmo AP acessem o servidor.

## Raspberry Pi com HD externo

Esta instalação deixa o **Raspberry Pi OS no microSD**, o programa em `/opt/survivalserver` e o banco, o plano familiar e os arquivos em `/mnt/survival/servidor/dados_survival`, no HD USB. Os exemplos usam `survivalpi` como nome do Pi e `operador` como usuário Linux. Substitua pelos nomes que você configurar.

### 1. Prepare o Pi e a alimentação

No Raspberry Pi Imager, escolha seu modelo, selecione **Raspberry Pi OS Lite** (64 bits quando disponível para o modelo) e grave **no microSD**. Antes de gravar, defina o usuário, o nome do equipamento e habilite acesso remoto para administrar sem monitor. Conecte o Pi ao roteador por Ethernet ou configure o Wi-Fi no Imager. [Instalação sem monitor no Raspberry Pi](https://www.raspberrypi.com/documentation/computers/getting-started.html#headless-remote-setup)

Use a fonte indicada para seu modelo e conecte o HD em USB 3 quando disponível. Um HD de 3,5 polegadas normalmente usa gabinete com fonte própria. Para discos de 2,5 polegadas alimentados por USB, um gabinete ou hub alimentado ajuda se o HD desconectar ou reiniciar sob carga. No Pi 5, uma fonte de 3 A limita a corrente disponível para os periféricos USB. [Alimentação dos periféricos no Raspberry Pi](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#power-supply)

### 2. Identifique e monte o HD pelo UUID

Abra o terminal no Pi. Conecte o HD e confira os discos pelo tamanho, modelo e número de série. Anote o **UUID da partição do HD** na linha que tem `FSTYPE` preenchido. As partições montadas em `/` e `/boot/firmware` pertencem ao sistema. [Armazenamento externo no Raspberry Pi](https://www.raspberrypi.com/documentation/computers/configuration.html#external-storage)

```bash
lsblk -o NAME,SIZE,FSTYPE,UUID,MODEL,SERIAL,TRAN,MOUNTPOINTS
```

- **HD que já tem uma partição ext4:** reaproveite a partição. Crie nela uma pasta exclusiva para o servidor.
- **HD novo e vazio:** prepare uma tabela **GPT** e uma partição **ext4** com o GParted em um computador Linux. Confirme modelo, capacidade e número de série do disco antes de aplicar. Criar a tabela de partições apaga as partições existentes. [Manual do GParted](https://gparted.org/display-doc.php?name=help-manual#device-create-partition-table)
- **HD NTFS, exFAT ou FAT com arquivos:** se quiser dedicar o HD ao servidor em ext4, copie os dados para outra mídia e confira a cópia antes de formatar. Você também pode preservar esse disco como fonte de importação e usar outro volume ext4 para a instalação.

Com a partição ext4 identificada, crie o ponto de montagem vazio. Se o sistema já montou a partição em outro caminho, feche os arquivos abertos nela e desmonte esse caminho primeiro. Guarde uma cópia de `/etc/fstab` antes de editar. [Montagem por UUID no Raspberry Pi](https://www.raspberrypi.com/documentation/computers/configuration.html#external-storage)

```bash
sudo mkdir -p /mnt/survival
sudo cp -a /etc/fstab "/etc/fstab.antes-survival-$(date +%Y%m%d-%H%M%S)"
sudo nano /etc/fstab
```

Adicione esta linha com o UUID real, mantendo as linhas existentes. `nofail` permite que o Pi inicialize mesmo se o HD estiver ausente. O serviço da etapa 4 tem sua própria exigência de montagem. [Opções de montagem do systemd](https://www.freedesktop.org/software/systemd/man/latest/systemd.mount.html#fstab)

```fstab
UUID=COLE-O-UUID-DA-PARTICAO /mnt/survival ext4 defaults,nofail,x-systemd.device-timeout=30s,x-systemd.device-bound 0 2
```

Valide o arquivo e monte somente o HD. Em `findmnt`, confira o UUID esperado e a opção `rw` antes de criar a pasta de dados. [Manual do findmnt](https://manpages.debian.org/bookworm/util-linux/findmnt.8.en.html)

```bash
sudo findmnt --verify --verbose
sudo systemctl daemon-reload
sudo mount /mnt/survival
findmnt -no SOURCE,UUID,FSTYPE,OPTIONS --mountpoint /mnt/survival
df -h /mnt/survival
mountpoint -q /mnt/survival && sudo install -d -o "$(id -un)" -g "$(id -gn)" -m 0750 /mnt/survival/servidor
```

Mantenha `/mnt/survival` sem arquivos no microSD quando o HD estiver desmontado. Use a subpasta `servidor/dados_survival` com `--data`, pois o programa também grava um arquivo de coordenação no diretório pai e pode substituir a subpasta em uma restauração.

### 3. Copie o programa e faça o primeiro teste

No Windows, abra o PowerShell na pasta do projeto para criar um pacote com o programa e os recursos do portal. Copie o pacote resultante para a pasta pessoal no Pi usando o método de transferência da sua rede.

```powershell
$pacoteSurvival = Join-Path $env:TEMP 'survivalserver-app.tar'
tar.exe -cf "$pacoteSurvival" --exclude=__pycache__ server.py survival static
if ($LASTEXITCODE -eq 0) { Write-Output $pacoteSurvival }
```

No Pi, confirme que `python3` é 3.10 ou superior. Se o comando estiver ausente, instale `python3` via APT durante a preparação. O SurvivalServer usa a biblioteca padrão do Python.

```bash
python3 --version
sudo install -d -o "$(id -un)" -g "$(id -gn)" -m 0755 /opt/survivalserver
tar -xf ~/survivalserver-app.tar -C /opt/survivalserver
```

Em instalação nova, execute `init` uma vez, com o HD montado, para criar a senha do administrador e a conta de leitura opcional. Para migrar um servidor existente, pare o servidor de origem e copie a pasta inteira `dados_survival` para `/mnt/survival/servidor/` ou restaure um ZIP compatível no mesmo destino. Nesse caso, use `doctor` para conferir a cópia e comece pelo comando `run`.

```bash
cd /opt/survivalserver
mountpoint -q /mnt/survival && python3 server.py --data /mnt/survival/servidor/dados_survival init
mountpoint -q /mnt/survival && python3 server.py --data /mnt/survival/servidor/dados_survival run --lan
```

Em outro aparelho no mesmo roteador, abra `http://IP_DO_PI:8765`, entre e confira **Acesso na rede**. Faça um upload pequeno e baixe o arquivo. No Pi, dê `Ctrl+C` para concluir o teste antes de ativar o serviço automático.

### 4. Ative a inicialização automática

Crie `/etc/systemd/system/survivalserver.service` com `sudo nano /etc/systemd/system/survivalserver.service`. Troque `operador` pelo usuário Linux que inicializou a pasta de dados. A unidade `mnt-survival.mount` corresponde ao caminho `/mnt/survival`. A dependência e as verificações abaixo exigem a montagem do HD em modo gravável antes de iniciar. [Manual de unidades do systemd](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html)

```ini
[Unit]
Description=SurvivalServer na rede local
RequiresMountsFor=/mnt/survival
BindsTo=mnt-survival.mount
After=network.target
ConditionPathIsMountPoint=/mnt/survival
ConditionPathIsReadWrite=/mnt/survival

[Service]
User=operador
WorkingDirectory=/opt/survivalserver
ExecStart=/usr/bin/python3 /opt/survivalserver/server.py --data /mnt/survival/servidor/dados_survival run --lan
Restart=on-failure
RestartSec=5s
KillSignal=SIGINT

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemd-analyze verify /etc/systemd/system/survivalserver.service
sudo systemctl daemon-reload
sudo systemctl enable --now survivalserver.service
systemctl status survivalserver.service --no-pager
```

Reinicie com o HD conectado e confira a montagem, o estado do serviço e o acesso pelo celular. Também teste com a internet do roteador desligada, mantendo a rede local ligada. Se o serviço falhar, consulte `journalctl -u survivalserver.service -b -n 50` e `findmnt --mountpoint /mnt/survival`. Se o HD for conectado depois da inicialização, monte-o com `sudo mount /mnt/survival` e inicie o serviço com `sudo systemctl start survivalserver.service`.

### 5. Importe e proteja um acervo grande

- Use `import-file` para arquivos grandes. O comando copia o arquivo para o acervo, então confira o espaço extra mesmo quando o original já estiver no HD. Para uma coleção ZIM, use `--category 'Wikipedia/ZIM'`.
- O ZIP do SurvivalServer tem limite de **200 GiB descompactados**, incluindo o banco. Para um acervo maior, pare o serviço e outras operações do SurvivalServer antes de copiar a pasta inteira `dados_survival` para **outro disco físico**. Confira a cópia com `doctor` apontando `--data` para ela antes de reiniciar o serviço. Guarde o original até terminar a conferência.
- Para retirar o HD, pare o serviço, encerre os comandos de importação ou backup e execute `sudo umount /mnt/survival`. Retire o cabo depois que a desmontagem terminar. [Desmontagem de armazenamento externo](https://www.raspberrypi.com/documentation/computers/configuration.html#unmount-a-storage-device)

Exemplo de importação e verificação da instalação, executado no Pi:

```bash
cd /opt/survivalserver
mountpoint -q /mnt/survival && python3 server.py --data /mnt/survival/servidor/dados_survival import-file "$HOME/Wikipedia_pt.zim" --category 'Wikipedia/ZIM'
mountpoint -q /mnt/survival && python3 server.py --data /mnt/survival/servidor/dados_survival doctor
```

## Utilização

Entre como `admin` para adicionar e excluir arquivos. Entre como `familia` (se configurada) para buscar e baixar.

Administradores podem criar contas de leitura ou de administração na aba **Contas**. A troca de senha e a exclusão encerram as sessões daquela conta em todos os aparelhos. A troca da própria senha exige um novo login.

### Importar um ZIM grande

Arquivos Wikipédia em ZIM podem ocupar gigabytes. Importar diretamente do armazenamento do servidor evita o limite de upload do navegador:

```bash
python server.py import-file "/caminho/Wikipedia_pt.zim" --category "Wikipedia/ZIM" --description "Enciclopédia offline"
```

No Windows:

```powershell
python server.py import-file "D:\\Enciclopedias\\Wikipedia_pt.zim" --category "Wikipedia/ZIM"
```

Para **navegar nos artigos ZIM diretamente no navegador**, instale o utilitário independente **Kiwix-serve** e execute `kiwix-serve --port=8080 /pasta/dos/arquivos_zim`. A partir de outro celular na rede, acesse `http://IP_DO_SERVIDOR:8080`. O Survival Server apenas armazena e oferece os arquivos ZIM para download, não interpreta seu conteúdo internamente.

Referência: https://kiwix-tools.readthedocs.io/en/latest/kiwix-serve.html

### Backups e conferência

Com o terminal aberto **em outra janela** (ou com o servidor parado):

```bash
python server.py verify
python server.py backup
```

O `backup` salva um ZIP com o banco e os arquivos do catálogo. O ZIP deve ficar fora da pasta de dados. Durante a cópia, as consultas continuam disponíveis e as gravações aguardam. **Esse ZIP não é criptografado.** Use o Backup Guardian para proteger uma cópia em outro dispositivo.

Restauração com servidor **desligado**:

```bash
python server.py restore /caminho/SurvivalServer_Backup_2026XXXX.zip --yes
```

A restauração confere os arquivos contra o catálogo antes da troca e preserva uma pasta anterior com o sufixo `.anterior_...`, quando houver dados existentes. Em uma instalação nova, pode ser executada antes de `init`.

### Novos usuários

```bash
python server.py add-user joao --role leitor
python server.py add-user supervisora --role admin
```

### Armazenamento em SSD externo

É possível selecionar uma pasta de dados externa **com o parâmetro global antes do subcomando**:

```bash
python server.py --data /media/ssd/survival init
python server.py --data /media/ssd/survival run --lan
```

As ações `backup`, `verify`, `import-file` e `restore` também aceitam `--data` antes do subcomando.

## Biblioteca externa no Servidor

A partir da v0.4.1, o catálogo externo no **Linux** lista arquivos que já estão no Servidor, preservando seu local de origem. A biblioteca gerenciada e os uploads continuam disponíveis. O catálogo mostra o tamanho lógico dos arquivos, incluindo os externos.

### Configuração e atualização do índice

1. Confirme que o volume pretendido está montado antes de editar o catálogo. Se o HD estiver ausente e ainda existir um diretório vazio no ponto de montagem, o sistema pode interpretar a árvore vazia como remoção dos arquivos. Monte o volume antes de rodar `scan-external`.
2. Use `deployment/external-config.example.json` para montar um JSON de configuração local fora do repositório. Cada raiz precisa ser um caminho absoluto e receber uma categoria existente na biblioteca. Selecione somente pastas revisadas. **Qualquer usuário autenticado, inclusive leitor, pode acessar os arquivos e metadados que você publicar.**
3. Garanta que a conta do serviço possa atravessar os diretórios e ler os arquivos publicados. Mantenha os arquivos de origem e sua edição sob outra conta. Conclua as cópias antes de indexar e antes de liberar a pasta para leitura pelo portal.
4. Rode a varredura com os mesmos dados, configuração e usuário usados pelo serviço. Aguardar pelo menos 120 segundos desde a última alteração de conteúdo ou permissões evita que os arquivos recentes sejam ignorados. A primeira varredura lê cada arquivo elegível por inteiro. Varreduras seguintes recalculam o SHA-256 dos arquivos alterados.

Execute os exemplos na pasta de `server.py` e ajuste os caminhos à sua instalação.

```bash
python3 server.py --data /var/lib/survivalserver/dados_survival --external-config /etc/survivalserver/external.json scan-external
python3 server.py --data /var/lib/survivalserver/dados_survival --external-config /etc/survivalserver/external.json run --lan
```

A varredura imprime as contagens `added`, `updated`, `unchanged`, `removed` e `skipped`. Serão pesquisáveis os nomes e caminhos relativos e até 100 KB de conteúdo por arquivo TXT ou Markdown. A leitura de ZIM e a extração de texto de PDFs continuam fora do catálogo. Atualize o índice manualmente ao publicar ou remover arquivos. Para alterar a lista de raízes, pare o serviço durante a mudança, faça a varredura com o novo JSON e reinicie com o mesmo JSON. Uma raiz removida da lista sai do catálogo sem apagar os arquivos originais.

### Modelos para uma instalação com systemd

Os scripts requerem Bash, Python 3.10+, systemd e as ferramentas de linha de comando GNU. O primeiro exige `curl` e uma instalação ativa da v0.4.0. O segundo exige `getfacl`, `setfacl` e um volume com suporte a ACL. Prepare uma pasta de backup existente e privada, pertencente a `root`, com espaço livre para os dados gerenciados. Execute em uma janela de manutenção, com cópias e alterações suspensas nas árvores que serão publicadas.

```text
bash deployment/deploy-nas.sh SOURCE_DIR APP_DIR DATA_DIR BACKUP_DIR [HTTPS_PUBLIC_URL ...]
bash deployment/index-nas.sh APP_DIR DATA_DIR BACKUP_DIR ROOTS_JSON
```

Substitua os argumentos pelos caminhos absolutos reais e execute com `sudo`. `SOURCE_DIR` aponta para o código v0.4.1, `APP_DIR` para o código instalado e `DATA_DIR` para a pasta que contém `server.sqlite3`. `ROOTS_JSON` é o arquivo local com as raízes revisadas.

- `SURVIVAL_SERVICE`, `SURVIVAL_SERVICE_USER` e `SURVIVAL_EXTERNAL_CONFIG` ajustam a unidade existente, o usuário não privilegiado e o caminho local da configuração. Os padrões são `survival-server.service`, `survivalserver` e `/etc/survival-server-external.json`. Para a unidade criada na seção do Pi, informe `SURVIVAL_SERVICE=survivalserver.service` e o usuário que você configurou.
- `SURVIVAL_STORAGE_CHECK` permite apontar para um verificador local do volume. O script chama esse executável absoluto com o argumento `check`. Confira a montagem antes de iniciar a manutenção.
- A implantação começa com a lista de raízes vazia, salva o ZIP gerenciado e preserva o código anterior. Pode usar `SURVIVAL_PORT`, `SURVIVAL_MAX_UPLOAD_MB` e, com HTTPS, `SURVIVAL_TLS_CA`. O teste com proxy usa a primeira origem HTTPS e requer que ela também responda pelo loopback. Valide as demais origens configuradas no navegador. Sem proxy, `SURVIVAL_BIND=0.0.0.0` habilita HTTP na LAN confiável. A escuta padrão dos modelos é `127.0.0.1`.
- A primeira publicação exige `PUBLICAR`, salva as ACLs e configura a conta do serviço para leitura dos arquivos publicados. As máscaras existentes são preservadas. Se impedirem a leitura, revise as ACLs antes de tentar novamente. A publicação inicial indexa sem o intervalo de 120 segundos porque a aplicação das ACLs altera os metadados. Mantenha as árvores sem gravação durante toda essa etapa. O script tenta restaurar as ACLs, a configuração e o catálogo anterior se a publicação falhar. As cópias privadas são preservadas para conferência manual.

### HTTPS por proxy local

O HTTPS é opcional e termina em um proxy já configurado, com certificado reconhecido pelos clientes. Use uma origem que inclua a porta quando ela for diferente de 443. O proxy deve encaminhar para o loopback, preservar o `Host` da requisição e sobrescrever `X-Real-IP` com o endereço da conexão. Em Nginx, use `proxy_set_header Host $http_host` e `proxy_set_header X-Real-IP $remote_addr`. Use um host dedicado ao portal, pois os cookies de navegador são compartilhados entre portas do mesmo host. Evite disponibilizar o backend a processos locais não confiáveis.

```bash
python3 server.py --data /var/lib/survivalserver/dados_survival \
  --external-config /etc/survivalserver/external.json \
  run --host 127.0.0.1 --port 8765 --public-url https://survival.example:8443
```

Repita `--public-url` se houver mais de uma origem permitida. O portal anuncia o endereço HTTPS da sessão na tela **Acesso na rede** e usa cookies `Secure` nesse modo.

### Backup e retorno à v0.4.0

O backup nativo inclui o SQLite e o acervo gerenciado, sem os itens externos. Faça uma cópia independente das raízes do Servidor. Para restaurar o acervo gerenciado, pare o serviço, restaure em uma pasta validada e reindexe a partir da configuração local. Confira o catálogo e os hashes com `doctor` usando `--external-config`.

Para voltar à v0.4.0 depois de indexar, pare o serviço, preserve a pasta de dados atual e gere um ZIP gerenciado com a v0.4.1. Restaure o ZIP em outra pasta e verifique os dados com `doctor` antes de iniciar a versão anterior nessa pasta. Preserve a configuração anterior do serviço. O banco com referências externas deve ficar reservado à v0.4.1.

### Atualização v0.4.2 e prévias no portal

Esta atualização troca o código de uma instalação v0.4.1 e mantém o catálogo e as raízes existentes. A grade pode mostrar a primeira página de PDFs e as imagens compatíveis de até 8 MiB. A lista evita os downloads automáticos de miniaturas. O servidor oferece miniaturas PDF no Linux com `pdftoppm` do pacote `poppler-utils`, `prlimit` do `util-linux` e acesso a `/proc`. Sem esses componentes, o catálogo, a abertura e os downloads continuam disponíveis.

Os atalhos da tela **Atalhos do Servidor** usam HTTPS e o hostname da sessão. Em **Configurações**, o administrador define a visibilidade e as portas dos atalhos. Confira as portas reais no seu proxy antes de usar os atalhos. Os serviços exigem sua própria autenticação e os atalhos administrativos aparecem somente para administradores do SurvivalServer.

```text
bash deployment/upgrade-042.sh SOURCE_DIR APP_DIR DATA_DIR BACKUP_DIR [HTTPS_PUBLIC_URL]
```

Use os caminhos absolutos da instalação e uma pasta de backup privada de `root`. O modelo usa `SURVIVAL_SERVICE`, `SURVIVAL_SERVICE_USER`, `SURVIVAL_EXTERNAL_CONFIG`, `SURVIVAL_PORT`, `SURVIVAL_TLS_CA` e `SURVIVAL_STORAGE_CHECK` da etapa anterior. Informe a origem HTTPS quando a unidade existente estiver atrás do proxy. A verificação usa `/api/health` e exige `401` em `/api/stats` sem sessão. O modelo preserva a unidade e o drop-in existentes.

`deployment/baseline-041.sha256` fixa os cinco arquivos da base integrada `09a4891` em seus bytes Git com finais de linha LF. Essa base inclui a revisão e a higienização da v0.4.1. Se um hash divergir, identifique a diferença antes de atualizar. Uma cópia antiga do pacote histórico ou uma transferência que converta finais de linha pode divergir. A atualização guarda um snapshot SQLite privado, sem criptografia, e a pasta de código anterior. Em caso de reversão, volte ao código v0.4.1 com o serviço parado. Conserve o catálogo atual, pois a v0.4.2 não altera seu esquema nem reindexa as raízes.

O teste visual opcional usa Playwright e uma instalação temporária em loopback. Para capturar o portal no Edge, execute `python tests/check_visual_servidor.py --channel msedge --screenshots CAMINHO`. Os campos de endereço, links externos e QR ficam cobertos nos PNGs gerados.

## Segurança e limitações

- O acesso direto usa HTTP. Na rede local, quem conseguir observar o tráfego pode visualizar logins e arquivos. Use redes privadas confiáveis com WPA2/WPA3. A opção HTTPS exige o proxy local descrito acima.
- **Não abra a porta 8765 na internet**, não configure port forwarding e não coloque o servidor em uma DMZ.
- Este é um protótipo para uso familiar em rede local, **não foi auditado profissionalmente** e utiliza a biblioteca `http.server`, que a documentação Python não recomenda para servidores públicos/produção.
- Crie uma conta individual para cada leitor e mantenha a conta administrativa separada.
- O servidor precisa estar **ligado** e conectado à rede local para os aparelhos acessarem seus arquivos. Planeje bateria e energia para o roteador e para o servidor.
- O site não precisa de internet, não contém anúncios, analytics ou bibliotecas externas.
- Arquivos ZIP de backup são cópias comuns e podem ser lidos por quem obtiver acesso a eles.
- Antes de depender do sistema para uma emergência, **teste sem internet, com o modo avião e em mais de um aparelho**. Use também versões impressas de informações críticas.

## Testes

```bash
python -m unittest discover -s tests -v
```

O servidor e o portal são exemplos funcionais e pontos de partida para o Codex. Não prometem segurança absoluta, redundância automática ou alta disponibilidade.

## Alternativa: usar um Android como servidor com Termux

Opcionalmente, o aplicativo Termux pode executar Python no próprio Android, mas instale o Termux e o Python **antes** de ficar sem internet.

```bash
pkg install python
termux-setup-storage
cd ~/storage/downloads/SurvivalServer
python server.py init
python server.py run --lan
```

Se o diretório extraído tiver outro nome, ajuste o caminho. Ao rodar no Android, o próprio celular pode abrir `http://127.0.0.1:8765` no navegador. Para outros dispositivos acessarem, conecte-os à mesma rede Wi-Fi/hotspot e teste o endereço IP do aparelho. Restrições de hotspot, permissão de rede e economia de bateria variam por aparelho. O Termux pode ser encerrado pelo Android em segundo plano; mantenha a sessão ativa e faça testes reais.
