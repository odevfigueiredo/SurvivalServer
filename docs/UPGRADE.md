# Atualização e rollback

Para a branch Ruby 5, use o [roteiro de migração e recuperação](RUBY5.md#como-testar-e-migrar).

Registre a revisão atual e preserve uma cópia da instalação, das configurações e dos bancos. Teste o novo código e os modelos em staging com dados descartáveis. Verifique primeiro HTTP, login, prévias, backup ZIP e referências externas. Em seguida teste os serviços Linux escolhidos.

As etapas históricas NAS e Ruby continuam em `deployment/`. Para a versão consolidada, use [render.py](../deployment/production/render.py). O atualizador NAS 0.4.2 tem escopo próprio e exige a fonte histórica sem Ruby.

Para rollback, use a revisão de código anterior com os modelos de serviço correspondentes. Preserve os dados e o banco familiar, confira o catálogo antes de voltar e recupere a configuração privada separadamente. [Restauração](BACKUP_RESTORE.md).
