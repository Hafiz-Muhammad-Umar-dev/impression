import re
from decimal import Decimal as D
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session, selectinload
from ..database import get_db
from .. import models as m
from ..security import optional_user, current_user
from ..services import compute, new_order_number, unit_price, setting
r = APIRouter(prefix="/api", tags=["shop"])
def card(p):
    return {"id": p.id, "slug": p.slug, "name": p.name, "price": float(p.price), "sale_price": float(p.sale_price) if p.sale_price is not None else None,
            "images": [i.url for i in p.images], "is_new": p.is_new, "is_bestseller": p.is_bestseller,
            "sizes": sorted({v.size for v in p.variants}), "colors": sorted({v.color for v in p.variants}),
            "in_stock": any(v.inventory and v.inventory.quantity > 0 for v in p.variants)}
@r.get("/categories")
def categories(db: Session = Depends(get_db)):
    return [{"id": c.id, "name": c.name, "slug": c.slug, "parent_id": c.parent_id, "image_url": c.image_url} for c in db.scalars(select(m.Category).where(m.Category.is_active == True))]
@r.get("/products")
def products(category: str | None = None, q: str | None = None, sort: str = "newest", min_price: float | None = None, max_price: float | None = None,
             size: str | None = None, color: str | None = None, flag: str | None = None, page: int = 1, per_page: int = Query(12, le=48), db: Session = Depends(get_db)):
    s = select(m.Product).where(m.Product.status == "active").options(selectinload(m.Product.images), selectinload(m.Product.variants).selectinload(m.ProductVariant.inventory))
    if category:
        c = db.scalar(select(m.Category).where(m.Category.slug == category))
        ids = [c.id] + [x.id for x in db.scalars(select(m.Category).where(m.Category.parent_id == c.id))] if c else [0]
        s = s.where(m.Product.category_id.in_(ids))
    if q: s = s.where(or_(m.Product.name.ilike(f"%{q}%"), m.Product.sku.ilike(f"%{q}%")))
    if min_price is not None: s = s.where(m.Product.price >= min_price)
    if max_price is not None: s = s.where(m.Product.price <= max_price)
    if size: s = s.where(m.Product.variants.any(m.ProductVariant.size == size))
    if color: s = s.where(m.Product.variants.any(m.ProductVariant.color == color))
    if flag in ("is_new", "is_bestseller", "is_featured"): s = s.where(getattr(m.Product, flag) == True)
    total = db.scalar(select(func.count()).select_from(s.order_by(None).subquery()))
    order = {"price_asc": m.Product.price.asc(), "price_desc": m.Product.price.desc(), "popular": m.Product.sales_count.desc()}.get(sort, m.Product.created_at.desc())
    rows = db.scalars(s.order_by(order).limit(per_page).offset((page - 1) * per_page)).all()
    return {"total": total, "page": page, "items": [card(p) for p in rows]}
@r.get("/products/{slug}")
def product(slug: str, db: Session = Depends(get_db)):
    p = db.scalar(select(m.Product).where(m.Product.slug == slug, m.Product.status == "active"))
    if not p: raise HTTPException(404, "Product not found")
    revs = db.scalars(select(m.ProductReview).where(m.ProductReview.product_id == p.id, m.ProductReview.status == "approved")).all()
    d = card(p) | {"description": p.description, "sku": p.sku, "attributes": {a.name: a.value for a in p.attributes}, "category": p.category.name,
        "variants": [{"id": v.id, "size": v.size, "color": v.color, "color_hex": v.color_hex, "stock": v.inventory.quantity if v.inventory else 0} for v in p.variants],
        "reviews": [{"rating": x.rating, "title": x.title, "body": x.body, "author": x.user.full_name.split()[0]} for x in revs],
        "rating_avg": round(sum(x.rating for x in revs) / len(revs), 1) if revs else None}
    return d
@r.get("/home")
def home(db: Session = Depends(get_db)):
    ban = db.scalars(select(m.HomepageBanner).where(m.HomepageBanner.is_active == True).order_by(m.HomepageBanner.position)).all()
    revs = db.scalars(select(m.ProductReview).where(m.ProductReview.status == "approved").order_by(m.ProductReview.id.desc()).limit(6)).all()
    return {"banners": [{c.name: getattr(b, c.name) for c in b.__table__.columns if c.name not in ("created_at", "updated_at")} for b in ban],
            "testimonials": [{"rating": x.rating, "body": x.body, "author": x.user.full_name} for x in revs]}
class Item(BaseModel): variant_id: int; quantity: int = Field(ge=1, le=10)
class Quote(BaseModel): items: list[Item]; coupon: str | None = None; emirate: str; shipping_method_id: int
def out(c): return {"subtotal": float(c["subtotal"]), "discount": float(c["discount"]), "shipping": float(c["shipping"]), "vat_rate": float(c["vat_rate"]), "vat": float(c["vat"]), "total": float(c["total"])}
@r.get("/shipping-methods")
def methods(emirate: str, db: Session = Depends(get_db)):
    ms = db.scalars(select(m.ShippingMethod).where(m.ShippingMethod.is_active == True)).all()
    return [{"id": x.id, "name": x.name, "fee": float(x.fee), "free_over": float(x.free_over) if x.free_over else None, "eta": x.eta} for x in ms if emirate in x.zone.emirates]
@r.post("/quote")
def quote(b: Quote, db: Session = Depends(get_db)): return out(compute(db, b.items, b.coupon, b.emirate, b.shipping_method_id))
class Address(BaseModel): building: str; street: str; area: str; emirate: str; country: str = "United Arab Emirates"; postal_code: str | None = None
class Checkout(Quote):
    email: EmailStr; full_name: str = Field(min_length=2); phone: str; address: Address; payment_method: str = "cod"
@r.post("/orders", status_code=201)
def place_order(b: Checkout, db: Session = Depends(get_db), user=Depends(optional_user)):
    phone = re.sub(r"[\s\-()]", "", b.phone)
    if not re.fullmatch(r"(\+971|00971|0)?5[0-9]{8}", phone): raise HTTPException(422, "Enter a valid UAE mobile number, e.g. 050 123 4567")
    if b.payment_method != "cod": raise HTTPException(400, "Online card payments need a configured gateway (see README); use cod for now")
    try:
        c = compute(db, b.items, b.coupon, b.emirate, b.shipping_method_id, lock=True)
        o = m.Order(order_number=new_order_number(), user_id=user.id if user else None, email=b.email, full_name=b.full_name, phone=phone, address=b.address.model_dump(),
            payment_method="cod", subtotal=c["subtotal"], discount=c["discount"], shipping_fee=c["shipping"], vat_rate=c["vat_rate"], vat_amount=c["vat"],
            total=c["total"], coupon_code=c["coupon"].code if c["coupon"] else None, shipping_method=c["method"].name)
        for v, inv, up, qty, lt in c["lines"]:
            inv.quantity -= qty; v.product.sales_count += qty
            o.items.append(m.OrderItem(variant_id=v.id, product_name=v.product.name, sku=v.sku, size=v.size, color=v.color, unit_price=up, quantity=qty, line_total=lt))
        o.history.append(m.OrderStatusHistory(status="pending", note="Order placed"))
        o.payments.append(m.Payment(provider="cod", amount=c["total"]))
        db.add(o)
        if c["coupon"]: c["coupon"].used_count += 1; db.flush(); db.add(m.CouponUsage(coupon_id=c["coupon"].id, order_id=o.id, user_id=o.user_id))
        db.commit()
    except Exception: db.rollback(); raise
    print(f"[email] Order confirmation queued for {o.email}: {o.order_number}")  # replace with SMTP service
    return {"order_number": o.order_number, "status": o.status, **out(c)}
@r.get("/orders/mine")
def my_orders(u=Depends(current_user), db: Session = Depends(get_db)):
    return [{"order_number": o.order_number, "status": o.status, "total": float(o.total), "tracking": o.tracking_number, "created_at": o.created_at.isoformat()}
            for o in db.scalars(select(m.Order).where(m.Order.user_id == u.id).order_by(m.Order.id.desc()))]
class Rev(BaseModel): rating: int = Field(ge=1, le=5); title: str = ""; body: str = Field(max_length=2000)
@r.post("/products/{pid}/reviews", status_code=201)
def review(pid: int, b: Rev, u=Depends(current_user), db: Session = Depends(get_db)):
    db.add(m.ProductReview(product_id=pid, user_id=u.id, **b.model_dump())); db.commit(); return {"message": "Thanks! Your review will appear once approved."}
class News(BaseModel): email: EmailStr
@r.post("/newsletter")
def newsletter(b: News, db: Session = Depends(get_db)):
    if not db.scalar(select(m.NewsletterSubscriber).where(m.NewsletterSubscriber.email == b.email)): db.add(m.NewsletterSubscriber(email=b.email)); db.commit()
    return {"message": "You're subscribed."}
