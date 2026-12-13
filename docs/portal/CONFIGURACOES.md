# Configurações do Survival Server

Abra a engrenagem no topo do portal ou escolha **Configurações** no menu. O painel também fica disponível no Android.

| Quem pode alterar | Opções |
| --- | --- |
| Qualquer conta | Senha da própria conta, página inicial e visualização da biblioteca neste dispositivo |
| Administrador | Nome do portal, quantidade de arquivos por página, prévias da grade, limite de upload, duração de novas sessões, visibilidade e portas dos atalhos de serviços |
| Operador no host | Endereço e porta de escuta, proxy e TLS, pasta de dados, raízes externas, disco, serviços e automações do Servidor |

As preferências do dispositivo ficam no navegador ou no app usado para acessar o portal. As configurações compartilhadas são gravadas no SQLite, entram no backup do Core e se aplicam a todos os clientes. Reabra ou recarregue o portal em outros aparelhos para atualizar a interface.

A duração configurada vale para os próximos logins. A troca de senha encerra todas as sessões da conta. O limite de envio do painel tem como teto o valor de `--max-upload-mb`. Quando há um proxy, o limite efetivo também depende da configuração dele.

As portas e a visibilidade dos atalhos afetam o portal. Gerencie a disponibilidade, os logins e o acesso de rede de cada serviço em sua própria instalação.

## Acesso e tela do celular

Em **Ajustes → Aparência → Aplicativos no celular**, escolha entre **Só atalhos**, **Resumo e atalhos** e **Filtros sempre visíveis**. Nos dois primeiros modos, o botão junto à busca abre os filtros. A escolha acompanha a conta.

A tela de login oferece **Manter conectado neste dispositivo**. Com a opção desmarcada, o portal cria um cookie de sessão sem prazo persistente. Com ela marcada, o navegador ou o Android pode reabrir a sessão até o limite configurado pelo administrador, de 1 a 24 horas, com padrão de 8 horas. O cookie é HttpOnly e SameSite Strict, com Secure em HTTPS. O portal não salva a senha no dispositivo. A gravação em um gerenciador de senhas depende do navegador. Use **Sair** para revogar a sessão, inclusive em dispositivos compartilhados.

Em **Timers**, administradores também podem consultar as agendas locais e, em servidores preparados, alterar horários e inicialização. [Habilitar a edição](../operacao/TIMERS.md).

## Rede, disco e serviços

O painel exibe o acesso atual e, para administradores, os caminhos de armazenamento e do catálogo externo. Use os atalhos do painel para administrar contas, conferir integridade e abrir os serviços do Servidor. Para mudar a instalação, siga [Rede](../instalacao/NETWORKING.md), [HTTPS](../instalacao/HTTPS.md), [Armazenamento](../instalacao/STORAGE.md), [Serviços](../operacao/SERVICES.md) e [Automações](../operacao/AUTOMATION.md).

Para incorporar o painel a uma instalação consolidada no Raspberry Pi, prepare a árvore com o [renderizador de produção](../instalacao/SERVIDOR.md) usando a configuração local. Preserve uma cópia do código em uso e dos dados. Compare a pasta `apps/survival-server` renderizada com a instalada e atualize o Core e `static/` juntos. Reinicie apenas a unidade `survival-server.service` e confira o login e a engrenagem. O Core adiciona a tabela de configurações ao abrir o banco existente. Consulte [Atualização e rollback](../operacao/UPGRADE.md).
