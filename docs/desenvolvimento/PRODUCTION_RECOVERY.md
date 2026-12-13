# Recuperação da produção

Auditoria em 28 de novembro de 2026. A pasta de recuperação estava vazia. O pacote original continha **977 arquivos regulares** em **rootfs** e **inventario**. O manifesto registrava 955 itens incluídos, 263 exclusões e zero avisos. A extração para uma área temporária rejeitou caminhos absolutos, travessia, duplicatas e entradas anormalmente grandes. Nenhum executável do pacote foi rodado durante a extração.

## Base e comparação

| Fonte | Evidência |
| --- | --- |
| GitHub main | d06e5c3, ancestral da integração |
| Base da recuperação | f65e9ff, integração servidor/Ruby versionada |
| Árvore de desenvolvimento no inventário | ae1f029, com alterações locais registradas |
| Instalação ativa | Sem revisão Git recuperável. APP_VERSION confirma 0.4.2 |
| Health capturado no pacote | “Endereco Host nao autorizado”. O teste em laboratório verificou health 200 com origem válida. |

A comparação SHA-256, com finais LF normalizados em texto, encontrou **23 recursos do Core idênticos e 10 divergentes**. As diferenças concentram-se nos módulos server, external_library, preview, ruby-collector e ruby_family, e nos assets app.js, index.html, portal.css, ruby.js e ruby.css. Os cinco assets divergentes foram incorporados do Pi. Os ícones e os componentes de rede, contas e QR tinham o mesmo conteúdo. O dashboard instalado exibe Ruby 3.0 e as centrais operacional e familiar exibem Ruby 4.0.

No backend, foram preservadas as verificações do Git de caminhos externos, estabilidade de arquivos, limpeza de sessões e metadados externos em ZIP, imagem PNG, autorização de proxy e isolamento de favoritos. As rotas e parâmetros do Core foram comparados com a instalação. Favoritos legados são recuperados quando a auditoria não registra exclusão da conta; outros casos exigem verificação privada de titularidade. O coletor foi recuperado com UUID e interface configuráveis e os limites de catálogo já revisados no Git.

## Componentes recuperados

- **Core e Ruby.** Biblioteca gerenciada, referências externas Linux, Range, grade e lista, busca, prévia autenticada, atalhos, catálogo ZIM, RAM, temperatura, disco, energia, SMART condicional, central familiar e estado das rotinas.
- **Infraestrutura.** 14 scripts em usr/local, quatro scripts Ruby 4, publicador ntfy, 37 arquivos de unidades e drop-ins, 12 proxies Nginx e cinco composições Docker. O arquivo bruto preserva a evidência de cada componente. [Mapa de scripts e timers](../operacao/AUTOMATION.md) · [Matriz de serviços](../operacao/SERVICES.md).
- **Survival Maps.** O código próprio e as atribuições foram preservados. O renderizador pode incluir os recursos locais de terceiros por SHA-256. MapLibre, PMTiles, fontes, sprites e conteúdos baixados mantêm suas licenças e vêm de fontes separadas. Os mapas de conteúdo não estavam no pacote.
- **Ambiente.** O inventário confirma kernel Raspberry Pi ARM64, volume ext4 de cerca de 3,6 TiB e mídia de boot de cerca de 29 GiB. Pi 4 com 8 GB é a referência fornecida pelo proprietário. As evidências incluem systemd, Nginx, Docker e SMB. A recuperação trabalhou somente no repositório e na área isolada.

## Lacunas e recuperação adicional

| Item | Situação e artefato necessário |
| --- | --- |
| CPU | Temperatura e throttling presentes. Percentual de CPU inexiste no portal. |
| Containers | Estado de unidades, diagnóstico via Docker e Portainer. Métricas por container não fazem parte da API Ruby. |
| ntfy | Recuperados proxy, publicador e horários. O binário, ACL, server.yml real, publisher.json e estado ficaram fora do resgate. O modelo requer cadastro local dos tópicos e credenciais. |
| Download de ZIM | A unidade survival-acervo.service referencia survival-baixar-acervo.sh, ausente. Recupere o script sanitizado antes de ativá-la. |
| Swing Music | Proxy e evidência de serviço. Falta a composição, a unidade ou o comando que inicia a aplicação e configura seus mounts. |
| Samba | Evidência de SMB. Faltam smb.conf e mapa sanitizado de compartilhamentos e permissões. Recrie contas localmente. |
| Configurações locais | Faltam JSON de raízes, KAVITA_IMAGE instalada, TOML Navidrome, YAML File Browser e os modelos locais de Beets, Syncthing e bibliotecas. |
| Dependências e acervo | Binários, imagens Docker, dados pessoais, ZIMs, PMTiles, tiles, chaves TLS/Restic e bancos requerem preparação privada. |
| Revisão ativa | Os registros de Git instalado não informam um commit. O conteúdo da árvore instalada é a fonte de verificação. |

## Segurança e capturas

UUIDs, IPs privados, nomes de host e usuários, caminhos pessoais e referências de TLS foram parametrizados. A branch retém scripts e modelos sanitizados. Inventários brutos, bancos, logs, credenciais e o pacote original ficaram fora. A galeria anterior foi removida por obsolescência e permanece acessível pelo histórico.

A nova galeria tem 17 imagens do Edge em 1920 × 1080 e 390 × 844. A grade usa uma imagem fictícia e uma miniatura gerada pelo Poppler nativo; no Windows o ponto de renderização Linux foi simulado. Endereços e QR estão mascarados. As telas pendentes exigem laboratório com os serviços reais: página própria do ntfy, Kiwix lendo um ZIM e Survival Maps com tiles. O portal não tem uma página de configurações gerais separada.

## Validação realizada

- 59 testes na suíte principal, 51 aprovados e oito pulados por exigirem Linux. No coletor histórico, cinco aprovados e um pulado por indisponibilidade de criação de link simbólico no Windows.
- Playwright no Edge em desktop e celular emulado. Regressão do portal, dos fluxos do servidor e Ruby e geração de 17 PNGs. Nenhum QR foi decodificável no teste com zxing-cpp.
- Renderização em staging, incluindo os assets de mapas verificados por SHA-256. Sintaxe de 12 scripts Bash, módulos Python e JavaScript, mais leitura das cinco composições e do YAML ntfy.
- Testes com fixtures para retenção de alertas após falha de entrega, migração de favoritos, configuração do proxy e permissões. Varredura de arquivos adicionados e alterados para segredos, IPs privados, UUIDs, material TLS e links locais.
- A execução real de Docker, systemd, Nginx, Restic, SMART, GPIO e entregas ntfy depende de Linux e serviços instalados. Este teste de Windows usou isolamento de loopback, análise de configuração e simulações.

## Integração Git

A branch **recovery/production-ruby4** está preparada para revisão local. Após aprovar a auditoria e o diff, integre somente se o fast-forward continuar possível.

```bash
git switch main
git merge --ff-only recovery/production-ruby4
```

Sugestão de release, após validação Linux: **Survival Server 0.4.2 · Consolidação da produção Ruby 4**. Descrição sugerida: interface recuperada do Raspberry Pi, automações do Servidor, ntfy, modelos parametrizados e documentação de recuperação.
