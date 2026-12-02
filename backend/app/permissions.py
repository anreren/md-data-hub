from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Node, User, Workspace, WorkspaceMember

ROLE_ORDER = {"viewer": 1, "editor": 2, "owner": 3}


def get_workspace_role(db: Session, user: User, workspace: Workspace) -> str | None:
    if workspace.kind == "private":
        return "owner" if workspace.owner_id == user.id else None

    if workspace.owner_id == user.id:
        return "owner"

    member = db.scalar(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace.id,
            WorkspaceMember.user_id == user.id,
        )
    )
    if member is not None:
        return member.role

    return None


def require_workspace_access(
    db: Session,
    user: User,
    workspace_id: int,
    min_role: str = "viewer",
    allow_admin_manage_shared: bool = False,
) -> tuple[Workspace, str]:
    workspace = db.get(Workspace, workspace_id)
    if workspace is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Diretorio nao encontrado")

    role = get_workspace_role(db, user, workspace)
    if role is None and allow_admin_manage_shared and workspace.kind == "shared" and user.role == "admin":
        role = "owner"

    if role is None or ROLE_ORDER.get(role, 0) < ROLE_ORDER[min_role]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Sem permissao para esta operacao")
    return workspace, role


def require_node_access(
    db: Session,
    user: User,
    node_id: int,
    min_role: str = "viewer",
) -> tuple[Node, Workspace, str]:
    node = db.get(Node, node_id)
    if node is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Arquivo ou pasta nao encontrado")
    workspace, role = require_workspace_access(db, user, node.workspace_id, min_role=min_role)
    return node, workspace, role
