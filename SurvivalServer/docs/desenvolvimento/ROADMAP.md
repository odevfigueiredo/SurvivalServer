# Roadmap de verificação

A [Ruby 5](../portal/RUBY5.md) entrega o catálogo e a descoberta assistida, o Hub declarativo, os perfis do portal e a central de backups. As etapas a seguir precisam de validação além da suíte de desenvolvimento.

- Validar a árvore renderizada em Raspberry Pi OS de laboratório, incluindo TLS, descoberta Docker/Podman com containers reais, systemd e montagem por ID persistente.
- Conferir inventário atual e atualizar a [auditoria de produção](PRODUCTION_RECOVERY.md) com o estado real dos serviços e timers autorizados.
- Medir I/O, spin-ups, consumo e temperatura com o HD e adaptador USB de referência. Confirmar o comportamento do SMART sem despertar o disco.
- Avaliar políticas de tarefas por serviço e operação privilegiada de um agente administrativo com permissões efetivas.
- Evoluir Hub para catálogo multiorigem, atualização com proveniência e novos runtimes isolados após testes de segurança e compatibilidade.
- Validar recuperação de volumes e bancos de cada serviço, pareamento Arca e entrega ntfy. Integrar notificações somente com canais autorizados.
- Ampliar aparência às páginas históricas e planejar suporte a ícones personalizados após validar a sanitização.
