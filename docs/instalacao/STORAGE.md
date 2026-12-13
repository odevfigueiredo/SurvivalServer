# Armazenamento

No Core, `objetos/` guarda o acervo gerenciado e `server.sqlite3` guarda contas e catálogo. `ruby-family.sqlite3` guarda o quadro familiar. Mantenha os três sob permissões de serviço restritas.

No Linux, use o modelo [external-config.example.json](../../deployment/external-config.example.json) com raízes absolutas, distintas, sem links, e categorias existentes. Indexe sob a mesma conta que executará o Core.

```bash
python3 server.py --external-config /etc/survival-server-external.json scan-external
```

O índice oferta busca e referências, sem copiar o acervo. Arquivos alterados exigem nova indexação. O Servidor checa UUID, ext4, montagem e acesso de escrita antes das tarefas recuperadas. [Backups](../operacao/BACKUP_RESTORE.md).
