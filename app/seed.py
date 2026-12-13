from sqlalchemy import select
from .database import SessionLocal, engine
from . import models as m
from .security import hash_pw
def run():
    m.Base.metadata.create_all(engine); db = SessionLocal()
    if db.scalar(select(m.Role)): print("Already seeded"); return
    roles = {n: m.Role(name=n) for n in ("admin", "manager", "customer")}; db.add_all(roles.values()); db.flush()
    db.add(m.User(email="admin@impressionfashion.ae", password_hash=hash_pw("ChangeMe123!"), full_name="Store Admin", role_id=roles["admin"].id, email_verified=True))
    cats = {s: m.Category(name=n, slug=s) for n, s in [("Women", "women"), ("Men", "men"), ("Dresses", "dresses"), ("Tops", "tops"), ("Bottoms", "bottoms"), ("Accessories", "accessories")]}
    db.add_all(cats.values()); db.flush()
    for s in ("dresses", "tops", "bottoms"): cats[s].parent_id = cats["women"].id
    emirates = ["Abu Dhabi", "Dubai", "Sharjah", "Ajman", "Umm Al Quwain", "Ras Al Khaimah", "Fujairah"]
    z = m.ShippingZone(name="UAE", emirates=emirates); db.add(z); db.flush()
    db.add_all([m.ShippingMethod(zone_id=z.id, name="Standard", fee=15, free_over=200, eta="2–4 business days"), m.ShippingMethod(zone_id=z.id, name="Express", fee=30, eta="Next business day")])
    db.add_all([m.StoreSetting(key="vat_rate", value="5"), m.StoreSetting(key="currency", value="AED")])
    db.add(m.Coupon(code="WELCOME10", type="percent", value=10, min_order=100))
    db.add(m.HomepageBanner(slot="hero", title="ELEVATE YOUR EVERYDAY.", subtitle="Discover timeless styles, designed for the modern wardrobe.", image_url="/uploads/hero.jpg", cta_label="SHOP WOMEN", cta_url="/women"))
    demo = [("Linen Wrap Dress", "dresses", 389, 289, "Sand", "#C9B79C"), ("Relaxed Poplin Shirt", "tops", 189, None, "White", "#FFFFFF"), ("Tailored Wide Trousers", "bottoms", 259, None, "Black", "#111111")]
    for i, (n, c, pr, sp, col, hx) in enumerate(demo, 1):
        p = m.Product(name=n, slug=n.lower().replace(" ", "-"), sku=f"IF-{i:04d}", category_id=cats[c].id, price=pr, sale_price=sp, is_new=True, is_bestseller=i == 1, is_featured=True, description="Cut from breathable fabric for UAE days.")
        p.variants = [m.ProductVariant(sku=f"IF-{i:04d}-{s}", size=s, color=col, color_hex=hx, inventory=m.Inventory(quantity=10)) for s in ("S", "M", "L")]
        p.attributes = [m.ProductAttribute(name="Fabric", value="Linen blend")]; db.add(p)
    db.commit(); print("Seeded. Admin: admin@impressionfashion.ae / ChangeMe123! (change immediately)")
if __name__ == "__main__": run()
