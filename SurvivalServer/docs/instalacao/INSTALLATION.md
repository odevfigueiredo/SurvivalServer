# Instalação

Se clonou o repositório ou baixou o código-fonte, entre na pasta [`SurvivalServer/`](../../) com `cd SurvivalServer`. Os comandos deste guia partem da pasta onde está `server.py`. Para os pacotes da [release](https://github.com/odevfigueiredo/SurvivalServer/releases/latest), siga o arquivo `COMO-INSTALAR.md` incluído.

Se já usava uma cópia do repositório, confira o [caminho dos dados antes de atualizar](../operacao/UPGRADE.md).

O Core requer Python 3.10+ e espaço para os arquivos gerenciados. Para testar, crie uma pasta vazia de dados em um disco com espaço disponível. No Windows, use `deployment/iniciar_windows.bat` ou Python no terminal. No Linux, use `bash deployment/iniciar_linux.sh` ou os comandos abaixo.

```bash
python server.py init
python server.py run
python server.py --help
```

O administrador cria as contas de leitura em **Contas**. Para acessar da LAN, use `run --lan` e siga [Networking](NETWORKING.md). Prévia PDF precisa de `pdftoppm`, `prlimit` e `/proc`. Arquivos externos por referência exigem Linux. Cada serviço opcional tem [dependências próprias](../operacao/SERVICES.md).

Use [Configurações](../portal/CONFIGURACOES.md) para ajustar o portal e siga o [guia do Android](ANDROID.md) para usar o APK na rede local.
