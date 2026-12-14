from dataclasses import dataclass

from fastapi import Header, HTTPException


@dataclass(frozen=True)
class Principal:
    user_id: str
    role: str
    units: set[str]

    def require(self, *roles: str):
        if self.role not in roles:
            raise HTTPException(403, detail={"code": "role_denied"})


def principal(
    x_user_id: str = Header(default="demo-planner"),
    x_role: str = Header(default="planner"),
    x_units: str = Header(default="HSM-2"),
) -> Principal:
    return Principal(x_user_id, x_role, {x.strip() for x in x_units.split(",") if x.strip()})
