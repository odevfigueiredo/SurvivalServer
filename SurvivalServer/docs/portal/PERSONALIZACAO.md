# Atalhos e imagens por conta

A Ruby 5 guarda a personalização no banco do Core. Ao entrar com a mesma conta em outro dispositivo, você recebe os mesmos nomes, ícones e fundo. A biblioteca de ícones, os cinco fundos locais e a edição dos nomes funcionam sem instalar dependências visuais.

## Trocar um nome ou ícone

1. Abra **Aplicativos** e use **⋯ → Personalizar para mim** no atalho desejado. Nos recursos do Início, use **⋯**.
2. Digite o novo nome. Escolha um ícone do catálogo ou envie um arquivo de até 512 KiB.
3. Confira a prévia e toque em **Salvar para mim**. Para voltar ao padrão, use **Restaurar original** e salve.

Use **Símbolos** para recursos do portal, **Ruby** para os [52 aplicativos e sistemas](../galeria/ruby5/icones-ruby.png) com as cores de cada produto e **Originais** para as 40 alternativas. Digite parte do nome no campo **Buscar ícone** para filtrar a seleção. O catálogo fica no servidor e funciona sem internet.

A busca também aceita o nome original. A opção administrativa **Editar** altera o cadastro compartilhado e o endereço. Os atalhos do servidor mantêm as portas definidas nas configurações do portal.

## Escolher o fundo

Abra **Ajustes → Aparência** e selecione Ruby, Curvas de nível, Floresta, Noturno ou Dunas. Confirme em **Salvar aparência**. Para usar um arquivo próprio de até 2 MiB, toque em **Enviar e aplicar**. A nova imagem substitui a anterior e aparece no Início e em Aplicativos. Você pode alternar entre a imagem e os fundos internos. **Excluir minha imagem** remove a cópia da sua conta.

[Editor no celular](../galeria/ruby5/personalizar-390.png) · [Fundos](../galeria/ruby5/fundos.png) · [Resultado no Início](../galeria/ruby5/personalizado.png)

## Habilitar o envio de arquivos

Use o Python que executa o Core. Os comandos abaixo criam um ambiente local dentro de `SurvivalServer/`, ao lado de `server.py`. Os iniciadores usam esse ambiente quando ele existe. Para uma instalação offline, prepare os pacotes da plataforma e versão do Python em outro computador e instale com `--no-index --find-links <pasta>`.

### Raspberry Pi OS e Linux

~~~sh
python3 -m venv .venv
.venv/bin/python -m pip install -r survival/requirements-visual.txt
bash deployment/iniciar_linux.sh
~~~

### Windows

~~~powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r survival/requirements-visual.txt
.\deployment\iniciar_windows.bat
~~~

Se já usa systemd, mantenha o serviço existente e instale a dependência no ambiente dele. Para o modelo de produção com `/usr/bin/python3`, use o pacote `python3-pil` da distribuição com suporte a WebP ou configure o executável do ambiente virtual em `ExecStart`, preservando os argumentos da unidade e de seus complementos. Reinicie apenas a instância configurada. Não inicie outra cópia sobre o mesmo banco.

## Limites e armazenamento

O servidor aceita PNG, JPEG e WebP estáticos de até 12 megapixels e 6000 pixels por lado. Reprocessa uma imagem por vez, remove metadados e armazena WebP. O ícone fica em uma tela transparente de 224 × 224. O fundo preserva as proporções com até 1600 pixels por lado. O portal centraliza e recorta a exibição conforme a tela.

Cada conta pode guardar 32 ícones enviados e um fundo. O conjunto de imagens tem limite de 64 MiB no banco. O backup do Core inclui as preferências e as imagens. Proteja essas cópias. A leitura pelo portal exige sessão da conta e acesso ao atalho. A exclusão definitiva do atalho cadastrado ou da conta remove as respectivas personalizações do banco ativo.
