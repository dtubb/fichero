"""Per-worker agent clients (multiuser.agent-identity, #9433): Builder creates one `cli` client per worker and
revokes it when the worker ends. Unix socket only, verified peer; the client belongs to the owner."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from fichero_server.api.routes.auth import accounts
from fichero_server.api.routes.auth.accounts import SignInClient, get_app_database
from fichero_server.db.app import AppDatabase

# Not in the OpenAPI schema: Builder alone calls these, over the Unix socket. A generated MCP or CLI tool would let an
# agent mint its own clients.
router = APIRouter(prefix="/auth/local-clients/agents", tags=["auth"], include_in_schema=False)


class AgentClientBody(BaseModel):
    agent: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9][A-Za-z0-9:_.-]*$")
    public_key_pem: str = Field(min_length=1, max_length=4000)


def _live_agent_client_id(app_db: AppDatabase, agent: str) -> str | None:
    row = app_db.conn.execute("SELECT id FROM clients WHERE agent = ? AND revoked_at IS NULL", [agent]).fetchone()
    return row[0] if row else None


@router.post("", response_model=SignInClient)
def create_agent_client(
    body: AgentClientBody, request: Request, app_db: AppDatabase = Depends(get_app_database)
) -> SignInClient:
    accounts._verified_peer(request)
    accounts._require_key_algorithm(body.public_key_pem)
    owners = app_db.owner_user_ids()
    if not owners:
        raise HTTPException(status_code=409, detail="no owner account exists")
    with app_db._lock:  # the label check and the insert are one step
        if _live_agent_client_id(app_db, body.agent):
            raise HTTPException(status_code=409, detail="agent label already in use")
        accounts._audit(request, app_db, "local_clients.agent_created", body.agent, agent=body.agent)
        client = app_db.create_client(
            user_id=owners[0], kind="cli", name=body.agent, public_key_pem=body.public_key_pem,
            key_algorithm=accounts._key_algorithm(body.public_key_pem),
        )
        app_db.conn.execute("UPDATE clients SET agent = ? WHERE id = ?", [body.agent, client.id])
        app_db.conn.commit()
    return SignInClient(id=client.id, kind=client.kind, name=client.name)


@router.delete("/{agent}")
def revoke_agent_client(
    agent: str, request: Request, app_db: AppDatabase = Depends(get_app_database)
) -> dict[str, str]:
    """End the worker's client; its sessions stop working at once."""
    accounts._verified_peer(request)
    with app_db._lock:
        client_id = _live_agent_client_id(app_db, agent)
        if client_id is None:
            raise HTTPException(status_code=404, detail="no live client with that agent label")
        accounts._audit(request, app_db, "local_clients.agent_revoked", client_id, agent=agent)
        app_db.revoke_client(client_id)
    return {"revoked": client_id}
