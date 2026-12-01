"""API local do agente.

Endpoints (todos exigem `Authorization: Bearer <token>`, exceto /v1/health):
  GET  /v1/health            -> status do agente
  GET  /v1/actions           -> ações disponíveis + apps e sites configurados
  POST /v1/actions           -> {"action": "...", "params": {...}}
  POST /v1/say               -> {"text": "próximo episódio"} (regras fixas, sem IA)
  POST /v1/confirm           -> {"confirm_id": "..."} para ações sensíveis
"""

from __future__ import annotations

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from . import __version__
from .actions import ACTIONS, ActionError, validate_action
from .audit import AuditLog
from .config import Config, ConfigError
from .executor import Backend, NotInListError
from .parser import parse
from .security import ConfirmationStore, RateLimiter, is_local_client, verify_token


class ActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: str = Field(max_length=64)
    params: dict = Field(default_factory=dict)


class SayRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=300)


class ConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm_id: str = Field(min_length=8, max_length=64)


def create_app(config: Config, backend: Backend, audit: AuditLog | None = None) -> FastAPI:
    app = FastAPI(title="Sred Remote Agent", version=__version__, docs_url=None, redoc_url=None, openapi_url=None)
    limiter = RateLimiter(config.rate_limit_per_minute)
    confirmations = ConfirmationStore()
    audit = audit or AuditLog(None)

    @app.middleware("http")
    async def local_network_only(request: Request, call_next):
        host = request.client.host if request.client else None
        if not is_local_client(host):
            audit.write(client=str(host), action=None, outcome="blocked_non_local")
            return JSONResponse({"error": "apenas rede local"}, status_code=403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    def client_id(request: Request) -> str:
        return request.client.host if request.client else "?"

    def authorize(request: Request) -> str:
        cid = client_id(request)
        if not limiter.allow(cid):
            audit.write(client=cid, action=None, outcome="rate_limited")
            raise HTTPException(429, "muitas requisições, espere um pouco")
        header = request.headers.get("authorization", "")
        token = header[7:] if header.lower().startswith("bearer ") else None
        if not verify_token(token, config.token_sha256):
            audit.write(client=cid, action=None, outcome="unauthorized")
            raise HTTPException(401, "token inválido ou ausente")
        return cid

    def execute(cid: str, action: str, params: dict, *, confirmed: bool = False) -> JSONResponse:
        try:
            spec, clean = validate_action(action, params)
        except ActionError as exc:
            audit.write(client=cid, action=action, outcome="invalid", detail=str(exc))
            raise HTTPException(422, str(exc)) from exc

        if spec.sensitive and not confirmed:
            confirm_id = confirmations.create(spec.name, clean)
            audit.write(client=cid, action=spec.name, params=clean, outcome="needs_confirmation")
            return JSONResponse(
                {"status": "needs_confirmation", "confirm_id": confirm_id, "action": spec.name,
                 "description": spec.description, "params": clean, "expires_in": confirmations.ttl},
                status_code=202,
            )
        try:
            result = backend.run(spec.name, clean, config)
        except (NotInListError, ConfigError) as exc:
            audit.write(client=cid, action=spec.name, params=clean, outcome="not_allowed", detail=str(exc))
            raise HTTPException(404, str(exc)) from exc
        except Exception as exc:  # falha do sistema operacional: não vaza detalhes
            audit.write(client=cid, action=spec.name, params=clean, outcome="error", detail=repr(exc))
            raise HTTPException(500, "falha ao executar a ação") from exc
        audit.write(client=cid, action=spec.name, params=clean, outcome="ok")
        return JSONResponse({"status": "ok", "action": spec.name, "params": clean, "result": result})

    @app.get("/v1/health")
    def health():
        return {"status": "ok", "version": __version__, "paired": config.token_sha256 is not None}

    @app.get("/v1/actions")
    def list_actions(_: str = Depends(authorize)):
        return {
            "actions": [
                {"name": s.name, "description": s.description, "sensitive": s.sensitive,
                 "params": s.params.model_json_schema()}
                for s in ACTIONS.values()
            ],
            "apps": sorted(config.apps),
            "sites": sorted(config.sites),
        }

    @app.post("/v1/actions")
    def run_action(body: ActionRequest, cid: str = Depends(authorize)):
        return execute(cid, body.action, body.params)

    @app.post("/v1/say")
    def say(body: SayRequest, cid: str = Depends(authorize)):
        parsed = parse(body.text, config)
        if parsed is None:
            audit.write(client=cid, action=None, outcome="not_understood", detail=f"{len(body.text)} caracteres")
            raise HTTPException(422, "não entendi o comando")
        action, params = parsed
        return execute(cid, action, params)

    @app.post("/v1/confirm")
    def confirm(body: ConfirmRequest, cid: str = Depends(authorize)):
        pending = confirmations.take(body.confirm_id)
        if pending is None:
            audit.write(client=cid, action=None, outcome="confirm_expired")
            raise HTTPException(410, "confirmação expirada ou já usada")
        action, params = pending
        return execute(cid, action, params, confirmed=True)

    return app
