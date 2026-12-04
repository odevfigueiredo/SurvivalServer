# Segurança

Mantenha o Core em loopback quando houver proxy. No Nginx, controle os hosts e redes aceitas, preserve TLS e encaminhe o IP de origem pelo proxy confiável. ACL do Samba, credenciais de serviços e permissões do portal são independentes. A publicação de uma raiz externa permite leitura a todas as contas autenticadas.

Guarde certificados, chaves, arquivos JSON de credenciais, backups, dados familiares e configurações reais fora do checkout. Use uma conta administrativa separada, revise serviços com acesso ao socket Docker e restrinja ferramentas administrativas à rede confiável.

Para relatar uma vulnerabilidade, use o canal privado do proprietário do repositório. Se a opção de relato privado do GitHub estiver habilitada, use-a. Envie a revisão, o impacto e um exemplo mínimo com dados fictícios. Omitir credenciais e conteúdo real protege a investigação.

## Checklist de validação antes de release

- Executar testes com usuários sintéticos de permissões distintas; verificar acesso negado a rotas administrativas, arquivos externos e dados de outra conta.
- Confirmar expiração e revogação de sessão, proteção do proxy e validação de Host; testar caminhos inválidos, links simbólicos, intervalos HTTP e limites de upload.
- Em Raspberry Pi ARM64 de laboratório, validar instalação limpa, volume ausente, reinício, perda de energia e restauração em destino separado. Não executar instalação ou migração no NAS pessoal sem backup verificado e autorização.
- Revisar unidades systemd, volumes, portas, permissões e imagens de containers. Usar configurações fictícias em exemplos; não versionar inventários pessoais, tokens ou certificados privados.
- Registrar revisão Git, plataforma, comandos, resultados e falhas. CI de desktop não comprova implantação ARM64 nem auditoria de segurança.
