# Raspberry Pi

A referência usa Raspberry Pi OS em ARM64 e um HD USB ext4. Um SSD externo também serve. Use fonte adequada ao Pi e gabinete/adaptador com alimentação suficiente. O microSD hospeda o sistema; deixe o acervo e os dados grandes no disco externo.

1. Instale o sistema em um meio adequado e confirme o acesso local.
2. Confirme o dispositivo e a montagem sem modificar o disco com `lsblk -f` e `findmnt --mountpoint /srv/survival`.
3. Crie uma conta de serviço sem privilégios e defina os diretórios do acervo e dos dados.
4. Gere os [modelos do servidor](SERVIDOR.md) em staging. Configure o UUID local com o disco já montado.
5. Teste primeiro o Core e a autenticação. Habilite os demais serviços individualmente em uma instalação de teste.

Os scripts de ventoinha e power usam hardware específico. Confira pinos, interfaces GPIO e biblioteca local antes de ativá-los. Consulte também o [guia anterior de instalação](GUIA_DE_INSTALACAO.md).
