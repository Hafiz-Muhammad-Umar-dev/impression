from decimal import Decimal as D
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from ..database import get_db
from .. import models as m
from ..security import admin_user
r = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(admin_user)])
def log(db, admin, action, entity, eid=None, detail=None): db.add(m.AdminActivityLog(admin_id=admin.id, action=action, entity=entity, entity_id=str(eid), detail=detail))
@r.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    sc = lambda q: db.scalar(q) or 0
    paid = m.Order.status.notin_(["cancelled", "refunded"])
    low = db.execute(select(m.Product.name, m.ProductVariant.size, m.ProductVariant.color, m.Inventory.quantity).join(m.ProductVariant, m.ProductVariant.product_id == m.Product.id)
        .join(m.Inventory).where(m.Inventory.quantity <= m.Inventory.low_stock_threshold)).all()
    return {"total_sales": float(sc(select(func.sum(m.Order.total)).where(paid))), "total_orders": sc(select(func.count(m.Order.id))),
        "customers": sc(select(func.count(m.User.id)).where(m.User.role.has(m.Role.name == "customer"))), "products": sc(select(func.count(m.Product.id))),
        "pending_orders": sc(select(func.count(m.Order.id)).where(m.Order.status == "pending")), "completed_orders": sc(select(func.count(m.Order.id)).where(m.Order.status == "delivered")),
        "recent_orders": [{"order_number": o.order_number, "total": float(o.total), "status": o.status} for o in db.scalars(select(m.Order).order_by(m.Order.id.desc()).limit(8))],
        "best_sellers": [{"name": p.name, "sold": p.sales_count} for p in db.scalars(select(m.Product).order_by(m.Product.sales_count.desc()).limit(5))],
        "low_stock": [{"product": a, "size": b, "color": c, "qty": d} for a, b, c, d in low]}
@r.get("/orders")
def orders(status: str | None = None, db: Session = Depends(get_db)):
    s = select(m.Order).order_by(m.Order.id.desc()).limit(200)
    if status: s = s.where(m.Order.status == status)
    return [{"id": o.id, "order_number": o.order_number, "customer": o.full_name, "total": float(o.total), "status": o.status, "payment_status": o.payment_status, "created_at": o.created_at.isoformat()} for o in db.scalars(s)]
class Upd(BaseModel): status: str | None = None; payment_status: str | None = None; tracking_number: str | None = None; note: str = ""
STATUSES = {"pending", "confirmed", "processing", "shipped", "delivered", "cancelled", "refunded"}
@r.patch("/orders/{oid}")
def update_order(oid: int, b: Upd, admin=Depends(admin_user), db: Session = Depends(get_db)):
    o = db.get(m.Order, oid)
    if not o: raise HTTPException(404, "Order not found")
    if b.status:
        if b.status not in STATUSES: raise HTTPException(400, "Unknown status")
        if b.status in ("cancelled", "refunded") and o.status not in ("cancelled", "refunded"):
            for it in o.items:
                inv = db.scalar(select(m.Inventory).where(m.Inventory.variant_id == it.variant_id).with_for_update())
                if inv: inv.quantity += it.quantity   # restock
        o.status = b.status; o.history.append(m.OrderStatusHistory(status=b.status, note=b.note))
    if b.payment_status: o.payment_status = b.payment_status
    if b.tracking_number is not None: o.tracking_number = b.tracking_number
    log(db, admin, "order.update", "order", oid, b.model_dump(exclude_none=True)); db.commit(); return {"ok": True}
class VariantIn(BaseModel): sku: str; size: str; color: str; color_hex: str | None = None; quantity: int = 0
class ProductIn(BaseModel):
    name: str; slug: str; sku: str; category_id: int; description: str = ""; price: D; sale_price: D | None = None; status: str = "active"
    is_featured: bool = False; is_new: bool = False; is_bestseller: bool = False; images: list[str] = []; variants: list[VariantIn] = []
@r.post("/products", status_code=201)
def create_product(b: ProductIn, admin=Depends(admin_user), db: Session = Depends(get_db)):
    d = b.model_dump(exclude={"images", "variants"}); p = m.Product(**d)
    p.images = [m.ProductImage(url=u, position=i) for i, u in enumerate(b.images)]
    p.variants = [m.ProductVariant(sku=v.sku, size=v.size, color=v.color, color_hex=v.color_hex, inventory=m.Inventory(quantity=v.quantity)) for v in b.variants]
    db.add(p); db.flush(); log(db, admin, "product.create", "product", p.id); db.commit(); return {"id": p.id}
@r.delete("/products/{pid}")
def delete_product(pid: int, admin=Depends(admin_user), db: Session = Depends(get_db)):
    p = db.get(m.Product, pid)
    if not p: raise HTTPException(404, "Product not found")
    p.status = "archived"; log(db, admin, "product.archive", "product", pid); db.commit(); return {"ok": True}  # soft delete keeps order history intact
class CouponIn(BaseModel): code: str; type: str; value: D; min_order: D = 0; expires_at: str | None = None; usage_limit: int | None = None; category_id: int | None = None
@r.post("/coupons", status_code=201)
def create_coupon(b: CouponIn, admin=Depends(admin_user), db: Session = Depends(get_db)):
    from datetime import datetime
    d = b.model_dump(); d["code"] = b.code.upper(); d["expires_at"] = datetime.fromisoformat(b.expires_at) if b.expires_at else None
    c = m.Coupon(**d); db.add(c); db.flush(); log(db, admin, "coupon.create", "coupon", c.id); db.commit(); return {"id": c.id}
class SettingIn(BaseModel): key: str; value: str
@r.put("/settings")
def put_setting(b: SettingIn, admin=Depends(admin_user), db: Session = Depends(get_db)):
    s = db.get(m.StoreSetting, b.key)
    if s: s.value = b.value
    else: db.add(m.StoreSetting(key=b.key, value=b.value))
    log(db, admin, "setting.update", "setting", b.key, {"value": b.value}); db.commit(); return {"ok": True}
@r.get("/reviews")
def reviews(db: Session = Depends(get_db)):
    return [{"id": x.id, "product_id": x.product_id, "rating": x.rating, "body": x.body, "status": x.status} for x in db.scalars(select(m.ProductReview).order_by(m.ProductReview.id.desc()))]
@r.patch("/reviews/{rid}")
def moderate(rid: int, status: str, admin=Depends(admin_user), db: Session = Depends(get_db)):
    if status not in ("approved", "rejected"): raise HTTPException(400, "Use approved or rejected")
    x = db.get(m.ProductReview, rid); x.status = status; log(db, admin, "review." + status, "review", rid); db.commit(); return {"ok": True}
