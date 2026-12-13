import jwt
from datetime import datetime, timedelta
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, HTTPException, Header
from sqlalchemy.orm import Session
from .config import JWT_SECRET
from .database import get_db
from . import models as m
ph = PasswordHasher()
def hash_pw(p): return ph.hash(p)
def verify_pw(h, p):
    try: return ph.verify(h, p)
    except VerifyMismatchError: return False
def make_token(uid): return jwt.encode({"sub": str(uid), "exp": datetime.utcnow() + timedelta(days=7)}, JWT_SECRET, "HS256")
def optional_user(authorization: str = Header(None), db: Session = Depends(get_db)):
    if not authorization or not authorization.startswith("Bearer "): return None
    try: uid = int(jwt.decode(authorization[7:], JWT_SECRET, ["HS256"])["sub"])
    except Exception: raise HTTPException(401, "Invalid or expired token")
    return db.get(m.User, uid)
def current_user(u=Depends(optional_user)):
    if not u or not u.is_active: raise HTTPException(401, "Login required")
    return u
def admin_user(u=Depends(current_user)):
    if not u.role or u.role.name not in ("admin", "manager"): raise HTTPException(403, "Admin access required")
    return u
