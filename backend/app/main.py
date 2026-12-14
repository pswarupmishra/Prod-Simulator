from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import router
from .config import get_settings
from .database import Base, SessionLocal, engine
from .deps import DEFAULT_WORKSPACE
from .demo import seed_demo
from .models import Workspace


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        workspace = db.get(Workspace, DEFAULT_WORKSPACE)
        if not workspace:
            workspace = Workspace(id=DEFAULT_WORKSPACE, name="JSW-style Demo Steelworks", slug="demo-steelworks")
            db.add(workspace)
            db.commit()
        if settings.demo_mode:
            seed_demo(db, workspace)
    yield


settings = get_settings()
app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)
