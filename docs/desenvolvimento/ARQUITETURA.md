# Arquitetura

O Core usa Python, SQLite e arquivos estáticos. No servidor, Nginx encaminha somente as origens autorizadas ao Core em loopback. Os serviços de mídia e administração usam portas e contas próprias. As rotas de telemetria verificam o papel da sessão. O catálogo ZIM e a central familiar ficam disponíveis a leitores autenticados. Escritas do portal validam CSRF.

```mermaid
sequenceDiagram
  participant W as Navegador na LAN
  participant N as Nginx
  participant S as Core
  participant D as SQLite e arquivos
  participant R as Snapshots Ruby
  W->>N: HTTPS local
  N->>S: Proxy em loopback
  S->>D: Sessão e dados autorizados
  S->>R: Leitura do snapshot válido
  S-->>W: Portal e JSON autenticado
```

```mermaid
flowchart LR
   Systemd[systemd e timers] --> Guard[Verificação UUID ext4]
   Guard --> HD[HD externo]
   Systemd --> Snapshot[Coleta e inventário]
   Systemd --> Restic[Backups e verificação Restic]
   HD --> Restic
   Snapshot --> Alert[Publicador ntfy]
   HD --> Alert
   Alert --> Topic[Tópicos locais com ACL]
   LAN[Clientes na LAN] --> Topic
   HD --> Apps[Serviços nativos e Docker]
```

O [documento anterior](API_CORE.md) registra o desenvolvimento do catálogo. Veja a [auditoria](PRODUCTION_RECOVERY.md) para o estado instalado.
