# Timers do servidor

Abra **Timers** no menu lateral com uma conta administradora. O mesmo painel está disponível no navegador e no Android. A agenda pertence ao servidor que hospeda o portal. Um cliente Windows pode controlar o Raspberry Pi normalmente. Quando o próprio servidor usa Windows, o painel informa que o systemd está indisponível.

[Lista no celular](../galeria/ruby5/timers-390.png) · [Editar agenda](../galeria/ruby5/timer-editar-390.png) · [Automações e dependências](AUTOMATION.md)

## O que cada ação faz

- **Editar** altera o nome exibido e o agendamento. O identificador do arquivo `.timer` e a tarefa executada continuam iguais. Use um horário diário ou semanal no fuso do servidor, ou um intervalo após o início ou fim da tarefa. O atraso inicial conta a partir da inicialização do sistema. Em **Opções de tempo**, ajuste a tolerância e o atraso aleatório.
- **Pausar** suspende os próximos disparos. Uma tarefa em execução continua até terminar. **Retomar** volta a agendar. Essas duas ações preservam a política de inicialização.
- **Inicialização e restauração** permite ativar no boot e iniciar agora ou desativar no boot e parar agora. **Restaurar configuração original** retira o nome e a agenda definidos pelo portal. A política de inicialização é independente.
- **Atualizar** consulta o estado atual. Se outro administrador alterou o timer, confira os novos valores antes de repetir a edição.

Salvar uma agenda ativa reinicia o timer. Um prazo desde o boot que já passou ou uma execução perdida de calendário com recuperação habilitada pode disparar imediatamente. Programe alterações de backup em uma janela apropriada. Consulte [systemd.timer](https://man7.org/linux/man-pages/man5/systemd.timer.5.html).

## Ativar a edição no Raspberry Pi ou Linux

Por padrão, o portal consulta o systemd em modo de leitura. Para permitir alterações, use a unidade local opcional. Ela atende apenas pelo [socket Unix do systemd](https://man7.org/linux/man-pages/man5/systemd.socket.5.html) com permissão `0600` para o usuário dedicado do portal. Mantenha o processo web sem privilégios de root.

1. Atualize o Core e os arquivos estáticos juntos, incluindo a pasta `survival/` com `ruby_timers.py`. Preserve o banco e a configuração local. Confira o [guia de implantação](../instalacao/SERVIDOR.md).
2. Dentro de `SurvivalServer/`, prepare `deployment/production/config.local.json` a partir de `config.example.json` se ainda não existir. Defina os parâmetros da instalação. Confira se `SERVICE_USER` corresponde ao usuário retornado por `systemctl show -p User --value survival-server.service`. Uma resposta vazia ou `root` requer configurar o serviço com uma conta dedicada primeiro.
3. Gere uma árvore temporária e confira o usuário do socket e o caminho do executável. Execute os blocos na mesma sessão.

```bash
stage=$(mktemp -d)
python3 deployment/production/render.py deployment/production/config.local.json "$stage/rootfs"
units="$stage/rootfs/etc/systemd/system"
cat "$units/survival-timers.socket" "$units/survival-timers@.service"
```

4. Confira se o diretório de instalação do auxiliar pertence ao root e se outros usuários não podem gravar nele. Guarde uma cópia prévia dos três arquivos de destino caso já existam. Instale somente o auxiliar e as duas unidades.

```bash
sudo install -d -o root -g root -m 0755 /usr/local/lib/survival
sudo install -o root -g root -m 0644 "$stage/rootfs/usr/local/lib/survival/timers.py" /usr/local/lib/survival/timers.py
sudo install -o root -g root -m 0644 "$units/survival-timers.socket" "$units/survival-timers@.service" /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now survival-timers.socket
systemctl is-active survival-timers.socket
```

5. Se o Core acabou de ser atualizado, reinicie-o com `sudo systemctl restart survival-server.service`. Reabra o portal e confira **Timers → Atualizar**. O auxiliar é iniciado sob demanda e não expõe uma porta na rede.

## Limites e reversão

A lista inclui somente as unidades instaladas e carregadas que acionam o serviço esperado. São aceitos os nove timers dos [modelos de produção](../../deployment/production/rootfs/etc/systemd/system/) e o timer opcional de descoberta. A lista e os intervalos mínimos ficam em [ruby_timers.py](../../survival/ruby_timers.py). Agendas personalizadas não reconhecidas exigem edição direta no servidor. O portal não cria serviços nem recebe comandos arbitrários.

O portal salva somente o arquivo `/etc/systemd/system/<unidade>.timer.d/99-survival-portal.conf`. Os arquivos originais permanecem disponíveis. Se precisar desfazer as edições, restaure as agendas e a política de inicialização desejadas antes de desativar o socket. Para voltar ao modo de consulta, execute `sudo systemctl disable --now survival-timers.socket`. Isso mantém os ajustes já gravados.
