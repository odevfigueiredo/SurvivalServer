# Descoberta de serviços e atalhos

A página Aplicativos mantém os atalhos novos no banco do Core. A descoberta consulta o inventário do host sob demanda ou em intervalos definidos pelo administrador. Para instalar ou operar um serviço, continue usando o gerenciador que já controla o serviço.

## Fontes e alcance

| Fonte | Evidência coletada | Condições |
| --- | --- | --- |
| Docker Engine ou Podman | Containers ativos e parados, identidade do Compose, mapeamento de portas, estado e metadados web declarados | Requer o arquivo de inventário gerado pelo coletor opcional no Linux |
| systemd | Unidades carregadas de serviço e socket, incluindo inativas e com falhas | Requer systemd e acesso local de leitura |
| Interfaces do servidor | IPv4 locais e endereços de escuta. O endereço interno do container fica separado | Linux usa ip quando disponível. O Core também tem uma rotina de consulta de endereços do próprio host |
| Sockets Windows | Portas TCP em escuta, endpoints UDP e nome do processo quando acessível | Usa Windows PowerShell com Get-NetTCPConnection, Get-NetUDPEndpoint e Get-Process locais |
| Sockets Linux | TCP em escuta e UDP em espera. Nome do processo aparece quando o kernel permite que o usuário do Core o consulte | Requer ss. Portas sem metadados ficam sem URL |
| Nginx | Listeners, nomes e caminhos estáticos de blocos HTTP, proxy local simples e configuração TLS explícita | Lê a configuração disponível ao usuário do Core. A existência do arquivo não confirma que o servidor a carregou |
| Atalhos manuais | Endereço principal e alternativo, visibilidade, nome, categoria, ícone, ordem e preferências | Funciona no Linux e no Windows |

A confiança é **alta** quando há uma rota HTTP configurada, **média** quando o responsável pelo container declara o endereço ou o protocolo, e **baixa** quando há somente evidência da unidade, do container ou do socket. Confiança descreve a origem do endereço. A disponibilidade de uma página depende de firewall, ACL, caminho, autenticação, DNS e estado real do serviço.

Uma porta publicada no host e uma porta interna são campos diferentes. O sistema só sugere uma URL quando há uma rota web explícita ou metadados declarados. Um bind em loopback permanece identificado. Quando um proxy aponta para uma porta publicada local de um único container em execução, o catálogo associa os dois. Uma porta com múltiplos candidatos exige revisão manual. Uma sobreposição de bind entre containers em execução é um possível conflito. Uma rota TLS é inferida das opções do listener e nunca pelo número da porta.

O inventário não sonda dispositivos, não procura portas abertas em outros computadores e não acessa os endereços encontrados. A coleta do Core usa a configuração do sistema, estado do kernel e um arquivo opcional filtrado. Não percorre a biblioteca, compara hashes de mídias ou faz verificações SMART. O daemon Docker ou Podman pode usar seu próprio armazenamento durante a coleta opcional. Programe essa coleta manual para momentos em que o disco já esteja ativo se os dados do daemon estiverem no HD externo.

## Coleta automática

Em **Aplicativos → Descoberta e inventário**, marque **Descoberta automática**, escolha um intervalo de 2, 5, 15, 30 ou 60 minutos e clique em **Salvar frequência**. A configuração inicial é manual. Ao ativar, o Core agenda a primeira coleta e salva a frequência no SQLite. Ele continua enquanto o servidor estiver em execução, inclusive depois de fechar o navegador. Desmarque e salve para interromper novas coletas. O botão **Descobrir serviços** permite uma atualização imediata.

A busca por nome, IP ou porta filtra as sugestões e o inventário. Serviços sem interface web confirmada aparecem agrupados quando há muitos resultados. Somente administradores veem a lista de interfaces, os endereços internos dos containers e os detalhes das portas. Uma escuta em todas as interfaces pode corresponder a mais de um IPv4. Os IPs internos do Docker podem ser inacessíveis para o celular. Verifique o endereço publicado ou o proxy antes de salvar.

O Core suspende o agendamento em perfis que pausam tarefas pesadas e retoma a verificação ao trocar para um perfil compatível. Ele preserva o último inventário caso uma tentativa falhe com erro. A tela mostra a condição de cada fonte. Se uma fonte estiver indisponível, a coleta pode trazer dados parciais. O timer opcional de containers descrito abaixo tem frequência independente.

![Agendamento com endereços mascarados](../galeria/ruby5/agendamento.png)

## Como usar

1. Entre como administrador, abra **Aplicativos** e solicite a descoberta.
2. Confira a fonte, o endereço e a porta. Um registro sem endereço web pode continuar somente no inventário.
3. Para publicar um atalho, revise o endereço, o ícone e a visibilidade antes de salvar. As preferências de ocultar e favoritar são individuais.
4. Para limites de visibilidade, selecione usuários existentes. Administradores mantêm acesso para edição. A remoção de uma conta limpa seus favoritos e autorizações; uma conta criada depois com o mesmo nome não herda esses dados.
5. O botão de remover apaga o atalho. O serviço, o container e os dados permanecem. Se o atalho estava vinculado a um serviço detectado, a decisão de ignorá-lo é persistida. Revogue essa decisão se quiser revisar o serviço novamente.
6. Se a fonte fornecer outro endereço, aparece uma sugestão de atualização. O endereço manual permanece até a aprovação.

O endereço do atalho aceita HTTP ou HTTPS, com host, porta opcional e caminho. Credenciais e parâmetros de consulta não são aceitos. As contas também podem [personalizar nomes e ícones](PERSONALIZACAO.md). Um usuário com acesso à URL pode tentar abrir diretamente o serviço, portanto aplique as permissões e a autenticação no próprio serviço.

## Habilitar o inventário de containers no Linux

É uma operação opcional do administrador do host. O coletor tem **apenas leitura lógica** e faz chamadas GET determinadas pelo código. A conta que abre o socket do Docker ainda tem um privilégio equivalente ao de administrador do host. Use uma conta de operação já autorizada. Preserve o usuário do Core fora do grupo docker e não monte o socket no servidor, no navegador ou em plugins.

O exemplo supõe que o código esteja em um diretório acessível ao operador e que o grupo de serviço do Core seja **survival-server**. Ajuste esse nome de acordo com a unidade instalada. Execute os comandos em uma sessão administrativa autorizada e revise os caminhos antes de usar.

~~~bash
set -eu
install -d -o root -g survival-server -m 0750 /run/survival-ruby-discovery
temp="$(mktemp /run/survival-ruby-discovery/discovery.XXXXXXXX)"
trap 'rm -f -- "$temp"' EXIT
python3 /opt/survival-nas/apps/survival-server/survival/ruby_discovery.py \
  --docker-socket /run/docker.sock > "$temp"
chgrp survival-server "$temp"
chmod 0640 "$temp"
mv -f -- "$temp" /run/survival-ruby-discovery/discovery.json
~~~

No ambiente do Core, defina a variável abaixo. A ativação da alteração de ambiente segue o procedimento de manutenção do host.

~~~ini
SURVIVAL_DISCOVERY_FILE=/run/survival-ruby-discovery/discovery.json
~~~

Use um caminho absoluto em diretório local. O leitor rejeita links simbólicos, arquivos de outro proprietário, escrita por terceiros no arquivo ou nos diretórios ancestrais e arquivos acima do limite. O Coletor aceita o socket local do Podman com **--podman-socket /run/podman/podman.sock** e permite desabilitar a consulta Docker com **--docker-socket ''**. Para Podman rootless, use o socket do UID autorizado e publique um arquivo com proprietário e diretórios aceitos pelo Core. Versões e formatos compatíveis com a API Docker do Podman dependem da instalação e precisam ser validados no host.

O Core só aceita um inventário de containers com até 15 minutos. O arquivo em /run precisa ser gerado novamente após reiniciar. A instalação opcional a seguir mantém o arquivo atualizado.

### Timer opcional para Docker no Raspberry Pi OS ou Linux

O [serviço](../../deployment/discovery/survival-discovery.service) publica somente o inventário filtrado. O [timer](../../deployment/discovery/survival-discovery.timer) executa a cada cinco minutos mesmo quando o painel está fechado. Instale apenas no host que executa o Docker. O exemplo usa o grupo `survival-server`. Ajuste `Group=` ao grupo do Core antes da instalação, confirme o caminho do socket e revise os arquivos. O coletor usa uma cópia do script controlada por root e roda separado do processo HTTP.

A partir da pasta `SurvivalServer/`, em uma sessão administrativa autorizada, execute os comandos abaixo.

~~~sh
sudo install -d -o root -g root -m 0755 /usr/local/lib/survival-discovery
sudo install -o root -g root -m 0644 survival/ruby_discovery.py /usr/local/lib/survival-discovery/collector.py
sudo install -o root -g root -m 0644 deployment/discovery/survival-discovery.service deployment/discovery/survival-discovery.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl start survival-discovery.service
sudo systemctl enable --now survival-discovery.timer
systemctl list-timers survival-discovery.timer
~~~

O Core usa `SURVIVAL_DISCOVERY_FILE` se definido. Caso contrário, procura o arquivo recém-publicado em `/run/survival-ruby-discovery/discovery.json` e usa o caminho anterior em `/run/survival-ruby/discovery.json` quando o primeiro está ausente. Atualize a cópia do coletor junto com o Core. Para Podman, ajuste a condição do socket e os parâmetros da unidade conforme o exemplo de coleta manual.

O timer externo pode acordar o HD mesmo com o modo Standby ativo. Para desligá-lo, use `sudo systemctl disable --now survival-discovery.timer`. Desativar a descoberta no painel interrompe as coletas do Core. Cada agendamento tem controle próprio.

### Metadados opcionais em Compose

~~~yaml
services:
  biblioteca:
    labels:
      survival.name: "Biblioteca"
      survival.category: "Conhecimento"
      survival.url: "https://biblioteca.servidor.local/"
~~~

Se um container expõe uma porta direta conhecida, em vez de declarar a URL completa você pode usar **survival.scheme** com **http** ou **https** e **survival.internal-port** com a porta interna TCP. O sistema só sugere o endereço quando essa porta está publicada em um bind que pode ser usado no cliente. Labels **homepage.name**, **homepage.group** e **homepage.href** também são reconhecidas. Variáveis de ambiente, caminhos de mounts, argumentos, tokens e labels de widgets não fazem parte do inventário.

## API autenticada

| Método e ação em /api/v1/apps | Quem pode usar | Parâmetros |
| --- | --- | --- |
| GET / ou /snapshot | Conta autenticada | Sem parâmetros |
| POST /policy | Administrador | enabled booleano e interval_seconds igual a 120, 300, 900, 1800 ou 3600 |
| POST /scan | Administrador | Corpo JSON vazio |
| POST /save | Administrador | Campos do atalho. Use id para editar e service_id para associar a um serviço |
| POST /duplicate | Administrador | id e alterações opcionais |
| POST /remove | Administrador | id |
| POST /ignore ou /unignore | Administrador | service_id |
| POST /reorder | Administrador | Lista ids na ordem desejada |
| POST /favorite | Conta que vê o atalho | id e favorite booleano |
| POST /hide | Conta que vê o atalho | id e hidden booleano |

A API usa a sessão do Core e as operações POST exigem o token CSRF. Os detalhes brutos da descoberta são reservados a administradores. O banco usa uma migração aditiva e os atalhos acompanham o backup consistente do SQLite. Para regressar a uma versão antiga e manter essas definições, preserve a cópia do banco feita depois da migração, além do backup anterior à atualização.

## Referências e limites

- A documentação de [descoberta por labels do Homepage](https://gethomepage.dev/configs/docker/#automatic-service-discovery), sob GPL-3.0 no [commit consultado](https://github.com/gethomepage/homepage/tree/d563466fb49774966f0041f63b5fd51db807672f), fundamentou a leitura de metadados explícitos. O Core recebe apenas campos autorizados de um arquivo. Não reutiliza a implementação ou abre o socket.
- O [serviço Compose do CasaOS AppManagement](https://github.com/IceWhaleTech/CasaOS-AppManagement/blob/debfa317f0f996b91b43210e8d57799461388704/service/compose_app.go), sob Apache-2.0, distingue metadados da loja de apps sem gerenciamento do CasaOS. O Ruby mantém a distinção entre inventário e controle. Não reutiliza código ou marcas.
- A [referência de serviços Compose](https://docs.docker.com/reference/compose-file/services/#ports) documenta portas internas, publicadas e protocolo. A [API do Docker](https://docs.docker.com/reference/api/engine/version/v1.45/) fornece o inventário e as configurações dos containers parados. A coleta lê a API local, sem conexão a um daemon TCP.
- O inventário Nginx reconhece somente casos declarativos comuns. Includes arbitrários, templates com variáveis, configurações não legíveis e proxies diferentes requerem revisão. Os sockets não permitem inferir com segurança se um processo Python, Node.js ou Java fornece HTTP.
- Esta edição não habilita descoberta por LAN, aprovação automática, ações de start/stop/restart nem logs de serviços pelo navegador. As operações continuam no Portainer ou nos utilitários de host já configurados.
- Os testes automatizados usam fixtures Docker, Nginx, systemd e ss. A matriz ARM64, o funcionamento com o daemon instalado e o gasto de energia devem ser medidos no local. Nenhum serviço de produção foi consultado ou alterado na validação do módulo.
