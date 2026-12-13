# Rede local

Conecte host e clientes à mesma rede local. Se não houver roteador, use um hotspot configurado no dispositivo ou no Servidor. Redes de convidados podem isolar os aparelhos. Consulte **Acesso na rede** para copiar o endereço ou usar o QR. Tome cuidado ao compartilhar capturas desta página.

Em HTTP, as credenciais trafegam sem criptografia. Restrinja a porta à rede confiável. O perfil de servidor usa portas separadas atrás de Nginx. `survival-network status|clients|logs` inspeciona a rede; `prepare`, `confirm ID` e `rollback ID` operam checkpoints de NetworkManager e exigem administração local. [HTTPS](HTTPS.md).
