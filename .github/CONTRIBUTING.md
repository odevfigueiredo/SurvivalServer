# Contribuição

Use Python 3.10+ e uma base descartável. Mantenha alterações de interface, infraestrutura e configuração em revisões identificáveis. Para reproduzir um comportamento, registre o papel da conta, a rota e o estado da coleta.

```bash
python -m unittest discover -s tests -p 'test_*.py'
python -m unittest discover -s deployment/ruby/03-catalog/tests
python -m pip install -r survival/requirements-visual.txt playwright
python tests/test_browser_smoke.py --channel msedge
python tests/check_visual_servidor.py --channel msedge
python tests/check_visual_ruby.py --channel msedge
python tests/check_visual_ruby5.py --channel msedge --screenshots docs/galeria/ruby5
python tests/check_visual_hub.py --channel msedge --screenshots docs/galeria/ruby5
python tests/capture_production.py docs/galeria/classico --channel msedge
python tests/check_visual_settings.py --channel msedge --screenshots docs/galeria/classico
```

Execute os comandos a partir da raiz do repositório. Os scripts Python de entrada usam os módulos de `survival/`. O portal fica em `static/`. Ao atualizar a [galeria](../docs/galeria/README.md), confira cada imagem antes de incluí-la. Para capturas do Android, use `--screenshots docs/galeria/android` no [teste em emulador descartável](../tests/check_android_ruby5.py).

Envie apenas fixtures sintéticas, sem cópias de bancos, arquivos locais, certificados ou inventários. Verifique a [política de segurança](SECURITY.md) e descreva as validações que exigem Linux.
