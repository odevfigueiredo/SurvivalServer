"""Rotas acrescentadas ao servidor pelo preparador desta etapa."""

ROUTES = """        # RUBY-V3-ZIM-CATALOG: start
        if method == "GET" and path == "/api/ruby-zim":
            self._session()
            try:
                ruby_data = json.loads(Path(os.environ.get("SURVIVAL_RUBY_STATUS", "/run/survival-ruby/status.json")).read_text(encoding="utf-8"))
                if not abs(time.time() - ruby_data["timestamp"]) <= 120:
                    raise ValueError("stale snapshot")
                zim = ruby_data.get("zim", {"state": "unavailable"})
                if not isinstance(zim, dict):
                    raise ValueError("invalid catalog")
            except (OSError, ValueError, TypeError, KeyError):
                return self._json(503, {"error": "Catálogo indisponível"})
            return self._json(200, zim)
        # RUBY-V3-ZIM-CATALOG: end
"""
