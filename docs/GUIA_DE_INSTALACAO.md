# Survival Server — Guia de instalação e operação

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
3. Dê dois cliques em **`iniciar_windows.bat`** e crie uma senha de administrador de pelo menos 10 caracteres. Crie também uma senha diferente para a conta de leitura `familia`.
4. O terminal imprimirá o endereço de acesso local, por exemplo **`http://192.168.1.10:8765`**.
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
chmod +x iniciar_linux.sh
./iniciar_linux.sh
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

No Raspberry Pi Imager, escolha seu modelo, selecione **Raspberry Pi OS Lite** (64 bits quando disponível para o modelo) e grave **no microSD**. Antes de gravar, defina o usuário, o nome do equipamento e habilite SSH para administrar sem monitor. Conecte o Pi ao roteador por Ethernet ou configure o Wi-Fi no Imager. [Instalação sem monitor no Raspberry Pi](https://www.raspberrypi.com/documentation/computers/getting-started.html#headless-remote-setup)

Use a fonte indicada para seu modelo e conecte o HD em USB 3 quando disponível. Um HD de 3,5 polegadas normalmente usa gabinete com fonte própria. Para discos de 2,5 polegadas alimentados por USB, um gabinete ou hub alimentado ajuda se o HD desconectar ou reiniciar sob carga. No Pi 5, uma fonte de 3 A limita a corrente disponível para os periféricos USB. [Alimentação dos periféricos no Raspberry Pi](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#power-supply)

### 2. Identifique e monte o HD pelo UUID

Entre no Pi usando `ssh operador@survivalpi.local` ou o IPv4 mostrado no roteador. Conecte o HD e confira os discos pelo tamanho, modelo e número de série. Anote o **UUID da partição do HD**, na linha que tem `FSTYPE` preenchido. As partições montadas em `/` e `/boot/firmware` pertencem ao sistema. [Armazenamento externo no Raspberry Pi](https://www.raspberrypi.com/documentation/computers/configuration.html#external-storage)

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

No Windows, abra o PowerShell na pasta do projeto. O pacote abaixo copia o programa e os recursos do portal da sua versão local. Ajuste o destino do `scp` ao nome ou IP do Pi.

```powershell
$pacoteSurvival = Join-Path $env:TEMP 'survivalserver-app.tar'
tar.exe -cf "$pacoteSurvival" server.py static exemplos
if ($LASTEXITCODE -eq 0) { scp "$pacoteSurvival" operador@survivalpi.local:survivalserver-app.tar }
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

## Segurança e limitações

- O aplicativo usa HTTP, **não HTTPS**. Em uma rede local, outras pessoas que consigam observar o tráfego podem visualizar logins e arquivos. Use apenas redes privadas confiáveis, com WPA2/WPA3. Não compartilhe informações confidenciais, senhas pessoais, cartões ou prontuários.
- **Não abra a porta 8765 na internet**, não configure port forwarding e não coloque o servidor em uma DMZ.
- Este é um protótipo para uso familiar em rede local, **não foi auditado profissionalmente** e utiliza a biblioteca `http.server`, que a documentação Python não recomenda para servidores públicos/produção.
- A senha `familia` pode ser compartilhada com os leitores, porém prefira usuários distintos quando necessário.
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
