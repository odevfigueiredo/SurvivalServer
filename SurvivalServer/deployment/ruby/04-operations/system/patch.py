"""Rotas acrescentadas ao servidor pelo preparador desta etapa."""

ROUTES = """        # RUBY4-ROUTES-BEGIN
        if method == "GET" and path == "/api/ruby4-ops":
            self._session(admin=True)
            try:
                data = json.loads(Path(os.environ.get("SURVIVAL_RUBY_OPS", "/run/survival-ruby4/ops.json")).read_text(encoding="utf-8"))
                if not abs(time.time() - data["timestamp"]) <= 900:
                    raise ValueError("stale snapshot")
            except (OSError, ValueError, KeyError, TypeError):
                return self._json(503, {"error": "Coleta indisponível"})
            return self._json(200, data)
        if path == "/api/ruby4-family" and method in ("GET", "POST"):
            from ruby_family import apply

            with contextlib.closing(connect(self.server.data_dir)) as accounts:
                accounts.execute("BEGIN")
                user = self._session(csrf=(method == "POST"), connection=accounts)
                account_generation = accounts.execute(
                    "SELECT COALESCE(MAX(id), 0) FROM audit WHERE detail=? "
                    "AND action IN ('user_create', 'user_delete')", (user["username"],)
                ).fetchone()[0]
            user["pin_owner"] = f"{user['username']}:{account_generation}"
            try:
                result = apply(self.server.data_dir, user, self._body_json(limit=128 * 1024) if method == "POST" else None)
            except PermissionError:
                return self._json(403, {"error": "Ação administrativa"})
            except (ValueError, TypeError, KeyError, OverflowError):
                return self._json(400, {"error": "Dados inválidos ou limite atingido"})
            return self._json(200, result)
        # RUBY4-ROUTES-END
"""
