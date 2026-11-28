# Segurança

Mantenha o Core em loopback quando houver proxy. No Nginx, controle os hosts e redes aceitas, preserve TLS e encaminhe o IP de origem pelo proxy confiável. ACL do Samba, credenciais de serviços e permissões do portal são independentes. A publicação de uma raiz externa permite leitura a todas as contas autenticadas.

Guarde certificados, chaves, arquivos JSON de credenciais, backups, dados familiares e configurações reais fora do checkout. Use uma conta administrativa separada, revise serviços com acesso ao socket Docker e restrinja ferramentas administrativas à rede confiável.

Para relatar uma vulnerabilidade, use o canal privado do proprietário do repositório. Se a opção de relato privado do GitHub estiver habilitada, use-a. Envie a revisão, o impacto e um exemplo mínimo com dados fictícios. Omitir credenciais e conteúdo real protege a investigação.
