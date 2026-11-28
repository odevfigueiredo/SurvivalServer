#!/usr/bin/env bash
# Diagnóstico somente leitura do snapshot usado pelo portal.
set -euo pipefail
python3 - <<'PY'
import json
import os
import time
from pathlib import Path

path = Path(os.environ.get("SURVIVAL_RUBY_STATUS", "/run/survival-ruby/status.json"))
try:
    state = json.loads(path.read_text(encoding="utf-8"))
    if not abs(time.time() - state["timestamp"]) <= 120:
        raise ValueError
    catalog = state.get("zim") or {}
except (OSError, KeyError, TypeError, ValueError):
    raise SystemExit("Snapshot ausente, inválido ou desatualizado")
print("Catálogo ZIM:", catalog.get("state", "indisponível"))
print("Arquivos no snapshot:", len(catalog.get("items", [])))
print("Listagem limitada:", bool(catalog.get("truncated")))
PY
