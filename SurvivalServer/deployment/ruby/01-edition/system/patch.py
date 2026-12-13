"""Rotas acrescentadas ao servidor pelo preparador desta etapa."""

ROUTES = """        # RUBY-EDITION-2026: start
        if method == "GET" and path == "/api/ruby-status":
            self._session(admin=True)
            try:
                ruby_data = json.loads(Path(os.environ.get("SURVIVAL_RUBY_STATUS", "/run/survival-ruby/status.json")).read_text(encoding="utf-8"))
                if not abs(time.time() - ruby_data["timestamp"]) <= 120:
                    raise ValueError("stale snapshot")
            except (OSError, ValueError, TypeError, KeyError):
                return self._json(503, {"error": "Coleta de métricas indisponível"})
            return self._json(200, ruby_data)
        # RUBY-EDITION-2026: end
"""
