# Atualização e rollback

Se atualizou o código por Git, o programa agora fica em `SurvivalServer/`. Entre nessa pasta com `cd SurvivalServer`. Confira o diretório de trabalho dos serviços e agendadores que executam o código diretamente do repositório.

O Git não move a pasta local de dados. Se ela continua na raiz do repositório, faça backup e use `python server.py --data ../dados_survival doctor` para conferir o banco antes de iniciar com `python server.py --data ../dados_survival run`. Se já usa um caminho absoluto, mantenha-o. Os iniciadores sem `--data` usam a pasta ao lado de `server.py`.

Para a Ruby 5, use o [roteiro de migração e recuperação](../portal/RUBY5.md#como-testar-e-migrar).

Atualize `server.py`, `survival/` e `static/` juntos. Preserve a pasta de dados no caminho configurado. Os atalhos de inicialização ficam em `deployment/`. Ao atualizar uma instalação com systemd, use a árvore gerada pelo renderizador. Ela preserva os nomes dos comandos de coleta, descoberta e backup usados pelas unidades existentes.

Se o agendador executa diretamente o código do repositório, use `python -m survival.ruby_backup` dentro de `SurvivalServer/` com os argumentos habituais. Os coletores ficam em `survival/ruby_collector.py` e `survival/ruby_discovery.py`.

Registre a revisão atual e preserve uma cópia da instalação, das configurações e dos bancos. Teste o novo código e os modelos em staging com dados descartáveis. Verifique primeiro HTTP, login, prévias, backup ZIP e referências externas. Em seguida teste os serviços Linux escolhidos.

As etapas históricas do servidor e Ruby continuam em `deployment/`. Para a versão consolidada, use [render.py](../../deployment/production/render.py). O atualizador do servidor 0.4.2 tem escopo próprio e exige a fonte histórica sem Ruby.

Para rollback, use a revisão de código anterior com os modelos de serviço correspondentes. Preserve os dados e o banco familiar, confira o catálogo antes de voltar e recupere a configuração privada separadamente. [Restauração](BACKUP_RESTORE.md).
