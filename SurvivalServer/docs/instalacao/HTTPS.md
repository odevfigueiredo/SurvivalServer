# HTTPS na LAN

Gere certificado para os nomes DNS ou endereços usados pelos clientes e instale a cadeia de confiança nas máquinas autorizadas. Guarde a chave fora do checkout, sob permissões restritas.

Configure `HTTPS_HOSTS`, `LAN_CIDRS`, `TLS_CERT` e `TLS_KEY` no JSON privado. O renderizador alinha os hosts aceitos pelo Nginx e os argumentos `--public-url` do Core. Mantenha o Core em `127.0.0.1:8765` e faça o proxy em `8446`. O proxy atribui o cabeçalho de IP de origem e o Core usa cookies Secure neste modo.

Confira `nginx -t` em Linux com certificados de teste antes de ativar qualquer bloco. Habilite apenas os proxies correspondentes aos serviços instalados. As demais portas constam em [Serviços](../operacao/SERVICES.md).
