# Instalação

O Core requer Python 3.10+ e espaço para os arquivos gerenciados. Para testar, crie uma pasta vazia de dados em um disco com espaço disponível. No Windows, use `deployment/iniciar_windows.bat` ou Python no terminal. No Linux, use `bash deployment/iniciar_linux.sh` ou os comandos abaixo.

```bash
python server.py init
python server.py run
python server.py --help
```

O administrador cria as contas de leitura em **Contas**. Para acessar da LAN, use `run --lan` e siga [Networking](NETWORKING.md). Prévia PDF precisa de `pdftoppm`, `prlimit` e `/proc`. Arquivos externos por referência exigem Linux. Cada serviço opcional tem [dependências próprias](../operacao/SERVICES.md).

Use [Configurações](../portal/CONFIGURACOES.md) para ajustar o portal e siga o [guia do Android](ANDROID.md) para usar o APK na rede local.
