# Survival Server para Android

O app conecta o Android 8.0 ou mais recente ao Survival Server instalado no Raspberry Pi, Linux ou Windows. Mantenha o Android System WebView atualizado. Use o mesmo Wi-Fi ou o hotspot do servidor. A biblioteca, o painel Ruby e as opções que sua conta pode editar são carregados pela rede local.

## Instalar e conectar

O **Survival Server Ruby 5** (1.1.0) tem uma nova assinatura e usa o identificador `br.dev.odevfigueiredo.survivalserver.ruby5`. O Android instala o cliente ao lado do 1.0.1. Informe o endereço e entre novamente. O app novo não importa a sessão ou as preferências do anterior. A biblioteca e as contas permanecem no servidor. Você pode manter a versão antiga até validar o novo acesso.

Atualize o Core do Raspberry Pi com esta revisão para liberar a engrenagem e as exportações pelo app. A instalação consolidada pode ser atualizada conforme o [guia de configurações](../portal/CONFIGURACOES.md).

1. Copie o APK assinado para o celular e abra o arquivo. O Android pode pedir que você permita a instalação pelo app que abriu o APK.
2. Abra **Acesso na rede** no portal do servidor. Copie o endereço mostrado para outros dispositivos, incluindo a porta.
3. No app, informe o endereço e confirme a conexão. Para o Core, um exemplo é `http://servidor.local:8765`. Para uma instalação do servidor com proxy HTTPS na porta padrão do portal, um exemplo é `https://servidor.local:8446`.
4. Entre com seu usuário e sua senha do Survival Server. A engrenagem do portal abre as preferências e, para administradores, os ajustes globais.

Use HTTP apenas em uma rede confiável, pois as credenciais trafegam sem criptografia. Para HTTPS, use um nome ou IP presente no certificado e uma cadeia confiável no Android. Consulte [HTTPS na LAN](HTTPS.md) e [Rede local](NETWORKING.md).

## Portal Ruby 5

O aplicativo 1.1.0 carrega a interface do servidor conectado. Em uma instância Ruby 5, a navegação inferior abre Início, Apps, Plugins, Modos e Ajustes. A engrenagem nativa continua ajustando a conexão, enquanto **Ajustes** abre aparência, senha e permissões do portal. O perfil e o catálogo de plugins seguem o usuário autenticado no servidor.

O ícone adaptativo do Android usa o mesmo desenho do portal sobre uma base rubi sólida (`#750327`). A barra do aplicativo e os botões principais usam esse rubi.

## Uso diário

- Em um aparelho pessoal, marque **Manter conectado neste dispositivo** no login. O app reutiliza a sessão até o prazo configurado e não armazena a senha. **Sair** encerra o acesso.
- Em **Apps**, abra os filtros pelo botão ao lado da busca. Use **Ajustes → Aparência → Aplicativos no celular** para mudar o resumo e os filtros. A cabana abre o Início.
- Com uma conta administradora, abra o menu lateral e escolha [Timers](../operacao/TIMERS.md) para gerenciar os agendamentos compatíveis do servidor.
- Ajuste o endereço nas configurações de conexão do app se o IP do Raspberry Pi mudar.
- Consulte o acervo, envie arquivos com uma conta administradora e salve downloads no destino escolhido pelo seletor do Android.
- Para ler todas as páginas de um PDF, salve o documento e abra-o no leitor de PDF do aparelho.
- Abra módulos do Ruby e do Servidor pelo portal. Serviços externos ao endereço do portal são abertos no navegador e usam as próprias contas.
- Use a engrenagem do portal para trocar a senha ou configurar a biblioteca. Veja [Configurações do Survival Server](../portal/CONFIGURACOES.md).

## Gerar o APK

Abra [`SurvivalServer/android/`](../../android/) no Android Studio ou use o Gradle Wrapper com JDK 17 e Android SDK 36. Execute a partir de `android/`.

```bash
bash ./gradlew :app:assembleDebug
```

No Windows, use `.\gradlew.bat :app:assembleDebug`.

O APK de desenvolvimento fica em `app/build/outputs/apk/debug/app-debug.apk`. Para distribuir uma versão atualizável, assine `assembleRelease` com uma chave própria e preserve essa chave. O build reconhece `SURVIVAL_ANDROID_KEYSTORE`, `SURVIVAL_ANDROID_STORE_PASSWORD`, `SURVIVAL_ANDROID_KEY_ALIAS` e `SURVIVAL_ANDROID_KEY_PASSWORD`. Informe os dados de assinatura no ambiente local e mantenha a chave fora do repositório. Consulte [Assinar seu app](https://developer.android.com/studio/publish/app-signing).
