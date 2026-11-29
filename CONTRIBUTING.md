# Contribuição

Use Python 3.10+ e uma base descartável. Mantenha alterações de interface, infraestrutura e configuração em revisões identificáveis. Para reproduzir um comportamento, registre o papel da conta, a rota e o estado da coleta.

```bash
python -m unittest discover -s tests -p 'test_*.py'
python -m unittest discover -s deployment/ruby/03-catalog/tests
python -m pip install playwright
python tests/test_browser_smoke.py --channel msedge
python tests/check_visual_nas.py --channel msedge
python tests/check_visual_ruby.py --channel msedge
python tests/capture_production.py /tmp/survival-capturas --channel msedge
python tests/check_visual_settings.py --channel msedge --screenshots /tmp/survival-capturas
```

Envie apenas fixtures sintéticas, sem cópias de bancos, arquivos locais, certificados ou inventários. Verifique a [política de segurança](SECURITY.md) e descreva as validações que exigem Linux.
