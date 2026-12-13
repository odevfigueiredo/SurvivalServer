# Implantação do servidor

Na raiz do repositório, execute `cd SurvivalServer`. O diretório `deployment/production/rootfs` contém modelos derivados da instalação. O renderizador grava um diretório novo para revisão. Ele inclui o Core e seus arquivos estáticos.

```bash
cp deployment/production/config.example.json /tmp/survival-config.json
python3 deployment/production/render.py /tmp/survival-config.json /tmp/survival-stage
```

Troque os exemplos de hosts, sub-redes, UUID, contas, IDs, caminhos de dados e certificados. A raiz do HD e a raiz das aplicações devem ser caminhos absolutos. Os nomes de subpastas da mídia reproduzem o layout original. Ajuste os modelos correspondentes se o acervo usar outra estrutura. Reveja as ACLs e confirme que o serviço nunca escreve no diretório do HD desmontado.

Parta do staging para copiar seletivamente o Core, os scripts e apenas as unidades dos serviços desejados. Compare cada destino com o arquivo existente e guarde cópias antes da troca. Prepare as configurações locais de programas que o resgate não contém e valide em uma instalação isolada. [Serviços](../operacao/SERVICES.md) · [HTTPS](HTTPS.md) · [Automações](../operacao/AUTOMATION.md).

Para o Survival Maps, forneça `--maps-assets /caminho/para/assets` para validar e incluir os mesmos recursos locais do resgate pelo manifesto SHA-256. Prepare separadamente os arquivos PMTiles e tiles de terreno. As unidades de downloads, GPIO e firewall são opcionais e requerem revisão nas respectivas plataformas.

## Conferência em um host de laboratório

Execute os comandos abaixo depois de provisionar os certificados de teste, as dependências e os arquivos de configuração selecionados. Use os caminhos reais do laboratório e o arquivo YAML renderizado.

```bash
systemd-analyze verify /etc/systemd/system/survival-server.service
nginx -t
docker compose -f /opt/survival-nas/stacks/jellyfin/compose.yaml config --quiet
```

Valide a montagem antes de inicializar o Core no Servidor. Para conferir o health no proxy, use o nome presente no certificado e nas origens permitidas. Verifique autenticação e uma cópia de backup em dados descartáveis antes de habilitar timers.

Para administrar agendamentos no portal, consulte [Timers do servidor](../operacao/TIMERS.md).
