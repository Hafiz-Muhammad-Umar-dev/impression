import secrets
from datetime import datetime
from decimal import Decimal as D, ROUND_HALF_UP
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as m
q2 = lambda x: D(x).quantize(D("0.01"), ROUND_HALF_UP)
def setting(db, key, default):
    s = db.get(m.StoreSetting, key); return s.value if s else default
def unit_price(p): return p.sale_price if p.sale_price is not None and p.sale_price < p.price else p.price
def find_coupon(db, code, subtotal):
    c = db.scalar(select(m.Coupon).where(m.Coupon.code == code.upper(), m.Coupon.is_active == True))
    if not c: raise HTTPException(400, "Coupon code is not valid")
    if c.expires_at and c.expires_at < datetime.utcnow(): raise HTTPException(400, "Coupon has expired")
    if c.usage_limit is not None and c.used_count >= c.usage_limit: raise HTTPException(400, "Coupon usage limit reached")
    if subtotal < c.min_order: raise HTTPException(400, f"Minimum order of AED {c.min_order} required")
    return c
def compute(db: Session, items, coupon_code, emirate, method_id, lock=False):
    """All pricing is computed here from DB values; client prices are never read."""
    if not items: raise HTTPException(400, "Cart is empty")
    lines, sub, elig = [], D(0), D(0); cpn = None
    for it in items:
        v = db.get(m.ProductVariant, it.variant_id)
        if not v or v.product.status != "active": raise HTTPException(400, "A product in your cart is no longer available")
        inv = db.scalar(select(m.Inventory).where(m.Inventory.variant_id == v.id).with_for_update()) if lock else v.inventory
        if not inv or inv.quantity < it.quantity: raise HTTPException(409, f"Only {inv.quantity if inv else 0} left of {v.product.name} ({v.size}/{v.color})")
        up = unit_price(v.product); lt = q2(up * it.quantity); sub += lt
        lines.append((v, inv, up, it.quantity, lt))
    sub = q2(sub); disc = D(0)
    if coupon_code:
        cpn = find_coupon(db, coupon_code, sub)
        base = sum((l[4] for l in lines if not cpn.category_id or l[0].product.category_id == cpn.category_id), D(0))
        disc = q2(base * cpn.value / 100) if cpn.type == "percent" else min(q2(cpn.value), base)
    meth = db.get(m.ShippingMethod, method_id)
    if not meth or not meth.is_active: raise HTTPException(400, "Choose a delivery method")
    if emirate not in (meth.zone.emirates if hasattr(meth, "zone") else []): raise HTTPException(400, "This delivery method does not serve that emirate")
    after = sub - disc
    ship = D(0) if meth.free_over is not None and after >= meth.free_over else q2(meth.fee)
    rate = D(setting(db, "vat_rate", "5"))
    total = q2(after + ship)                      # prices are VAT-inclusive (UAE retail norm)
    vat = q2(total * rate / (100 + rate))
    return dict(lines=lines, subtotal=sub, discount=disc, shipping=ship, vat_rate=rate, vat=vat, total=total, coupon=cpn, method=meth)
def new_order_number(): return "IF-" + datetime.utcnow().strftime("%y%m%d") + "-" + secrets.token_hex(3).upper()
