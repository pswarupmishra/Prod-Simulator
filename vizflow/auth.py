from dataclasses import dataclass

from fastapi import HTTPException, Request


@dataclass(frozen=True)
class Principal:
    user_id: str
    role: str
    units: set[str]

    def require(self, *roles: str):
        if self.role not in roles:
            raise HTTPException(403, detail={"code": "role_denied"})


def principal(request: Request) -> Principal:
    from .identity import authorize_business

    user = authorize_business(request)
    return Principal(user["username"], "admin" if user["is_superadmin"] else "planner", {"*"})
