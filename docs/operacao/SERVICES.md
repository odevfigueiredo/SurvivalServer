# Serviços integrados

O Core e as centrais Ruby são nativos. Os serviços a seguir são opcionais e usam contas, permissões e licenças próprias. A tabela lista primeiro a porta externa do perfil HTTPS, seguida da porta interna recuperada. Prepare as imagens ARM64 localmente antes de usar Compose offline.

| Serviço e licença upstream | Instalação e portas do perfil | Dados, acesso e operação |
| --- | --- | --- |
| [Jellyfin](https://github.com/jellyfin/jellyfin) · GPL-2.0 | Compose e unidade; 8445 → 8096 | Mídia em leitura, cache e configuração no HD. Streaming na LAN. |
| [Kavita](https://github.com/Kareadita/Kavita) · GPL-3.0 | Compose e unidade; defina KAVITA_IMAGE; 8448 → 8088 → 5000 | Livros e quadrinhos em leitura; dados e contas próprios. |
| [Kiwix Tools](https://github.com/kiwix/kiwix-tools) · GPL-3.0 | Instale kiwix-serve e kiwix-manage; 8450 → 8091 | Gera índice local dos ZIMs concluídos. O portal tem seu próprio catálogo. |
| [Navidrome](https://github.com/navidrome/navidrome) · GPL-3.0 | Binário ARM64 e TOML local; 8452 → 4533 | Música e banco no HD. Reprodução e listas funcionam offline. |
| [Swing Music](https://github.com/swingmx/swingmusic) · AGPL-3.0 | Proxy 8455 → 1970. Falta a declaração que lança o aplicativo | Prepare o serviço e suas pastas de música e estado conforme a versão instalada. |
| [Beets](https://github.com/beetbox/beets) · MIT | CLI via survival-beets e Docker; sem porta | Música montada para leitura. Metadados externos podem requerer internet. |
| [PiGallery2](https://github.com/bpatrik/pigallery2) · MIT | Compose e unidade; 8449 → 8089 → 8080 | Imagens montadas somente para leitura, banco e cache no HD. |
| [Syncthing](https://github.com/syncthing/syncthing) · MPL-2.0 | Serviço nativo; GUI 8451 → 8384 | Configure pares e pastas localmente. Sincronização entre pares na LAN. |
| [ntfy](https://github.com/binwiederhier/ntfy) · Apache-2.0/GPL-2.0 | Binário, publicador e unidade; 8454 → 2586 | ACL por tópico, cache e contas locais. Push em certos clientes depende do sistema móvel. [Configuração oficial](https://docs.ntfy.sh/config/). |
| [Restic](https://github.com/restic/restic) · BSD-2-Clause | Instale o executável; script e timers recuperados; sem porta | Repositório criptografado e chave local. Verificação recupera uma cópia descartável. |
| [File Browser Quantum](https://github.com/gtsteffaniak/filebrowser) · Apache-2.0 | Compose e unidade; 8447 → 8087 → 8080 | Configure o YAML local, os bind mounts e as permissões do navegador de arquivos. |
| [Portainer CE](https://github.com/portainer/portainer) · Zlib | Compose e proxy 8444 → 9443 | Volume Docker e socket com acesso administrativo ao host. |
| [Docker Engine](https://docs.docker.com/engine/) e [Compose](https://github.com/docker/compose) · componentes upstream Apache-2.0 | Instale Engine e plugin. Serviços web bindam em loopback | Carregue imagens antes de desconectar. Proteja socket, redes e volumes. |
| [Samba](https://www.samba.org/) · GPL-3.0 | SMB 445 no perfil. Instale e configure os compartilhamentos | ACLs, usuários e configuração ficam no host. O resgate não contém smb.conf. |
| [NGINX Open Source](https://nginx.org/) · BSD-2-Clause | Instale Nginx e use os doze proxies recuperados | TLS, validação de host e controle de rede local. |
| [systemd](https://github.com/systemd/systemd) · predominantemente LGPL-2.1+ | Incluído em distribuições Linux compatíveis. Unidades e timers próprios | Revise as permissões, dependências de montagem e arquivos locais. |

Cockpit e Netdata são ferramentas opcionais de administração. O atalho Cockpit usa 9090. O proxy Netdata usa 8443 → 19999 com arquivo local de autenticação. Consulte a licença da distribuição específica antes de redistribuir software ou conteúdo.
