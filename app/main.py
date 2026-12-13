import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .database import engine
from .models import Base
from .routers import auth, shop, admin
logging.basicConfig(level=logging.INFO)
app = FastAPI(title="Impression Fashion API")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])
for rt in (auth.r, shop.r, admin.r): app.include_router(rt)
@app.on_event("startup")
def init(): Base.metadata.create_all(engine)  # dev convenience; use Alembic in production
@app.get("/api/health")
def health(): return {"ok": True}
