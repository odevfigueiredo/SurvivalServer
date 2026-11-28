# Solução de problemas

| Sintoma | Conferência |
| --- | --- |
| Host não autorizado | No modo proxy, use o nome e a porta autorizados pelo Core e Nginx |
| HD indisponível | Confira montagem, UUID, ext4 e acesso de escrita antes de habilitar serviços |
| Prévia PDF indisponível | Confira Poppler, prlimit, Linux e o limite de tamanho; o original continua acessível |
| Coleta desatualizada | Confira o timer, a idade e permissões do snapshot |
| ZIM no HD e ausente no Kiwix | Veja o índice de Kiwix, a extensão, o tamanho e se terminou o download |
| ntfy sem alerta | Confira autenticação, ACL do tópico e se houve mudança de estado |
| Container indisponível offline | Verifique a imagem arm64 local, mounts e leitura do Compose |

Use `systemctl status` e `journalctl -u` no ambiente autorizado. Revise logs antes de compartilhar.
