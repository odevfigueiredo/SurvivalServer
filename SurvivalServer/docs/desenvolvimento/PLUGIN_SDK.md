# SDK do Survival Hub

O Hub v1 carrega páginas de texto declarativas. Uma página instalada fica disponível no portal Ruby e no cliente Android que acessa esse portal. O Core funciona normalmente com o registro de plugins vazio.

## Crie seu primeiro pacote

Comece na pasta `SurvivalServer/` do repositório.

1. Copie [sdk/example](../../sdk/example/) para seu projeto.
2. Edite `manifest.in.json` com um ID estável, autor, licença escolhida e versão no formato `1.2.3`. Declare a licença e, ao distribuir seu plugin, inclua o texto correspondente em `LICENSE.txt`.
3. Edite `page.json` com um título e até 16 seções. Cada seção tem `heading` e `text`. O portal exibe texto simples e preserva as quebras de linha. Você também pode incluir `README.md`.
4. Gere e valide o pacote com Python 3.10 ou posterior.

~~~sh
python sdk/plugin.py pack sdk/example checklist.survivalplugin
python sdk/plugin.py verify checklist.survivalplugin
~~~

O SDK gera `survival-plugin.json` com os SHA-256 dos arquivos e valida o [schema v1](../../sdk/survival-plugin.v1.schema.json). `manifest.in.json` é um arquivo de desenvolvimento.

## Instale pela rede local

Use o [checklist de exemplo pronto](../../sdk/example/checklist.survivalplugin) ou crie o seu pacote. Entre como administrador e abra **Plugins** no portal Ruby. Importe o arquivo `.survivalplugin` e confira autor, licença, compatibilidade, SHA-256 e a permissão de publicar texto no portal. Confirme para instalar a versão analisada. O navegador usa a API local e não precisa de internet.

Contas autenticadas podem abrir páginas ativas quando a visibilidade é geral. A API de administração também aceita restrição a administradores ou contas selecionadas. Permissões específicas são revogadas ao excluir a conta.

## Distribua pelo GitHub

Exporte arquivos já validados para um diretório novo.

~~~sh
python sdk/plugin.py pack sdk/example checklist.survivalplugin --files artefatos-hub
~~~

Envie os arquivos de `artefatos-hub` à raiz do seu repositório público no GitHub, com seus bytes intactos. Você pode usar um subdiretório e indicar o commit completo na URL. Para os arquivos gerados, configure `.gitattributes` de modo a preservar os bytes. Conversões automáticas de CRLF podem invalidar assinatura ou hashes.

- `https://github.com/dono/repositorio` consulta a release publicada mais recente ou o HEAD quando não houver release.
- `https://github.com/dono/repositorio/tree/0123456789abcdef0123456789abcdef01234567/conteudo` usa um commit completo.

O Core fixa o commit e lê somente o manifesto e arquivos declarados. A conexão HTTPS aceita `api.github.com` e `raw.githubusercontent.com`, sem redirecionamentos. Há limites de tamanho, tempo e downloads simultâneos. A confirmação usa os bytes analisados, com um ticket que dura 10 minutos e é vinculado à conta e à pasta de dados. O Hub não procura atualizações periodicamente.

Aplicações externas como Backup Guardian precisam de um manifesto e arquivos compatíveis para serem aceitas pelo Hub. O motor v1 não executa CLIs nem APKs e não instala dependências ou containers.

## Assinatura opcional Ed25519

Configure `SURVIVAL_HUB_TRUST_DIR` no servidor com um caminho absoluto, controlado pelo operador e sem escrita para o usuário do serviço. Provisione as chaves públicas `<id-da-chave>.pem` nesse diretório. Use OpenSSL 3. Obtenha a chave pública por um canal confiável. Guarde a chave privada fora do servidor.

~~~sh
openssl genpkey -algorithm ED25519 -out private.pem
openssl pkey -in private.pem -pubout -out meu-editor.pem
python sdk/plugin.py pack sdk/example assinado.survivalplugin --signer meu-editor --private-key private.pem
~~~

A assinatura cobre os bytes exatos do manifesto, que contém os hashes dos arquivos. Chaves fornecidas pelo pacote não são aceitas. Chave desconhecida ou assinatura inválida impedem a aprovação mesmo offline. Pacotes sem assinatura aparecem como não verificados e dependem de revisão manual. A indicação de verificação descreve o momento da revisão ou ativação. Para revogar uma chave, retire-a do diretório de confiança e desative os plugins existentes que utilizavam essa chave.

## Formato e ciclo de vida

- ZIP de até 512 KiB com entradas regulares na raiz. `survival-plugin.json` e `page.json` são obrigatórios. `README.md` e `LICENSE.txt` são opcionais. `signature.ed25519` é obrigatória se o manifesto declarar uma chave.
- O motor verifica caminhos, duplicatas, modos, compressão, tamanho, CRC, SHA-256, esquema e compatibilidade. Não extrai arquivos no host. JavaScript, HTML para execução e campos fora do esquema são recusados.
- Até 32 plugins. O SQLite retém o pacote ativo e uma revisão anterior. Atualização e rollback trocam o pacote de modo transacional e preservam ativação e visibilidade. A revisão anterior é revalidada antes da reversão.
- O backup do Core inclui os plugins via SQLite. Chaves públicas de confiança e configuração do diretório de chaves precisam ser provisionadas separadamente.
- A exportação retorna os bytes originais. Exporte antes de remover se precisar guardar uma cópia. Remover um plugin afeta apenas o registro do Hub.
- O Hub guarda os últimos 100 eventos em SQLite. A API administrativa lista os 30 mais recentes.

## API do portal Ruby

Prefixo `/api/v1/hub`. `GET /pages` lista páginas ativas para a conta. `GET /snapshot` lista plugins e eventos para administradores. As operações POST exigem conta administrativa, sessão e token CSRF.

| Ação POST | Campos esperados |
| --- | --- |
| `review` | `{"url":"https://github.com/dono/repositorio"}` ou `{"bundle":"BASE64"}` |
| `install` | `{"ticket":"…","sha256":"…","permissions":["page.publish"],"confirm":true}` |
| `enable`, `disable`, `rollback`, `remove` | `{"id":"dono.plugin","confirm":true}` |
| `audience` | `{"id":"dono.plugin","confirm":true,"audience":"all"}`. Também aceita `"admin"` ou lista de contas existentes. |
| `export` | `{"id":"dono.plugin"}`. Resposta com `filename` e `bundle` em base64. |

Catálogo multirrepositório, widgets, execução isolada, APIs de tarefas, volumes e dependências do host permanecem fora do v1.

## Referências técnicas examinadas

| Projeto e revisão | Evidência | Decisão Ruby |
| --- | --- | --- |
| [Home Assistant Apps Example](https://github.com/home-assistant/apps-example/tree/78c6864328ad291730785b07a9979d2540676c44), Apache-2.0 | O exemplo é separado do Core. A [configuração de apps](https://contributors.home-assistant.io/apps/reference/configuration/) documenta arquiteturas, armazenamento, ingresso e privilégios. | Adotar exemplo e compatibilidade explícita. Adiar execução até ter isolamento. |
| [Umbrel App Store Packages](https://github.com/getumbrel/umbrel-apps/tree/40ace7b618df18bea8e199cf356b6a528e4c79d5), licença geral não detectada pela API do GitHub | Distingue catálogo oficial de repositórios comunitários e registra critérios de revisão e manutenção. | Exibir proveniência e distinguir verificação de assinatura de revisão de segurança. |
| [YunoHost Apps](https://github.com/YunoHost/apps/tree/5ac706ac80e8edf489c9447a8c58c4021139d1fa), GPL-3.0 | Seu catálogo referencia repositórios independentes e metadados de manutenção. | Utilizar fontes independentes e um contrato versionado. |
