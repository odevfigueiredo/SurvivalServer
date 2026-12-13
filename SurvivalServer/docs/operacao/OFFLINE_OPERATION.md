# Operação offline

Prepare o acervo, enciclopédias ZIM, mapas, ferramentas e imagens de containers enquanto houver conexão. As unidades Compose recuperadas usam `--pull never` quando iniciadas por systemd. O navegador usa os recursos estáticos locais do portal.

Teste em uma LAN sem saída para internet. Uma rede Wi-Fi comum ou hotspot local é suficiente para conectar clientes. A abertura dos arquivos, as mensagens no portal e o acesso a servidores locais podem funcionar normalmente. Downloads, aquisição de aplicativos, atualizações externas e push dependente do sistema móvel podem precisar de internet. [Rede](../instalacao/NETWORKING.md) · [Serviços](SERVICES.md).


## Plugins offline da Ruby 5

Use um pacote `.survivalplugin` com versão e hashes fixados. Transfira o arquivo por USB ou LAN e instale no Survival Hub. O Core verifica compatibilidade e integridade antes de aprovar. Para verificar assinatura sem internet, provisione a chave pública confiável no host de destino antes da importação. O modo Sobrevivência offline limita o Hub a pacotes locais. [Formato e instalação](../desenvolvimento/PLUGIN_SDK.md).
