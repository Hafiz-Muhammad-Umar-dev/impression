
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .routers import auth, shop, admin

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="Impression Fashion API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=True,
)

for rt in (auth.r, shop.r, admin.r):
    app.include_router(rt)


@app.get("/api/health")
def health():
    return {"ok": True}
