from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from .database import get_db
from .models import Workspace


DEFAULT_WORKSPACE = "00000000-0000-0000-0000-000000000001"


def get_workspace(
    x_workspace_id: str = Header(DEFAULT_WORKSPACE), db: Session = Depends(get_db)
) -> Workspace:
    workspace = db.get(Workspace, x_workspace_id)
    if not workspace:
        raise HTTPException(404, "Workspace not found")
    return workspace
