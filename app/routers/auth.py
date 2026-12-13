from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..database import get_db
from .. import models as m
from ..security import hash_pw, verify_pw, make_token, current_user
r = APIRouter(prefix="/api/auth", tags=["auth"])
class Reg(BaseModel): email: EmailStr; password: str = Field(min_length=8); full_name: str; phone: str | None = None
class Login(BaseModel): email: EmailStr; password: str
def out(u): return {"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role.name if u.role else "customer"}
@r.post("/register")
def register(b: Reg, db: Session = Depends(get_db)):
    if db.scalar(select(m.User).where(m.User.email == b.email.lower())): raise HTTPException(409, "An account with this email already exists")
    role = db.scalar(select(m.Role).where(m.Role.name == "customer"))
    u = m.User(email=b.email.lower(), password_hash=hash_pw(b.password), full_name=b.full_name, phone=b.phone, role_id=role.id if role else None)
    db.add(u); db.commit(); db.refresh(u)
    return {"token": make_token(u.id), "user": out(u)}
@r.post("/login")
def login(b: Login, db: Session = Depends(get_db)):
    u = db.scalar(select(m.User).where(m.User.email == b.email.lower()))
    if not u or not verify_pw(u.password_hash, b.password) or not u.is_active: raise HTTPException(401, "Incorrect email or password")
    return {"token": make_token(u.id), "user": out(u)}
@r.get("/me")
def me(u=Depends(current_user)): return out(u)
