# Segurança

Mantenha o Core em loopback quando houver proxy. No Nginx, controle os hosts e redes aceitas, preserve TLS e encaminhe o IP de origem pelo proxy confiável. ACL do Samba, credenciais de serviços e permissões do portal são independentes. A publicação de uma raiz externa permite leitura a todas as contas autenticadas.

Guarde certificados, chaves, arquivos JSON de credenciais, backups, dados familiares e configurações reais fora do checkout. Use uma conta administrativa separada, revise serviços com acesso ao socket Docker e restrinja ferramentas administrativas à rede confiável.

Para relatar uma vulnerabilidade, use o canal privado do proprietário do repositório. Se a opção de relato privado do GitHub estiver habilitada, use-a. Envie a revisão, o impacto e um exemplo mínimo com dados fictícios. Omitir credenciais e conteúdo real protege a investigação.


## Fronteiras da Ruby 5

- O Hub v1 aceita conteúdo declarativo com arquivos explicitamente permitidos. O servidor não extrai o ZIP no host. A revisão fixa o commit no GitHub ou os bytes do arquivo local. Confirmação, hash e permissões devem corresponder à revisão.
- O Core não recebe acesso ao socket dos containers. O coletor opcional usa credenciais do host e gera somente inventário minimizado. Mantenha a saída do coletor protegida contra escrita por usuários ou aplicativos comunitários.
- As APIs novas reutilizam autenticação, origem, CSRF e autorização. A exclusão de uma conta revoga as permissões específicas da Ruby. Backups incluem hashes de senha e dados privados. Guarde os ZIPs em volume protegido.
- Perfis de privacidade e offline bloqueiam consultas externas iniciadas pelo Hub. Firewalls, proxy, serviços externos e conexões que o próprio navegador abre a pedido do usuário seguem suas políticas específicas.
- Consulte o [SDK](../docs/desenvolvimento/PLUGIN_SDK.md) e a [auditoria Ruby 5](../docs/portal/RUBY5.md) para o modelo de confiança e as limitações.
