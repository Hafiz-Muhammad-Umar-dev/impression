from datetime import datetime
from sqlalchemy import (Integer, String, Text, Numeric, Boolean, DateTime, ForeignKey, UniqueConstraint, Index, JSON)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column as col, relationship as rel
class Base(DeclarativeBase): pass
class TS:
    created_at: Mapped[datetime] = col(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = col(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
PK = dict(primary_key=True, autoincrement=True)
def fk(t, null=False, **k): return col(Integer, ForeignKey(t, **k), nullable=null, index=True)
class Role(Base, TS):
    __tablename__ = "roles"; id = col(Integer, **PK); name = col(String(30), unique=True)
class User(Base, TS):
    __tablename__ = "users"; id = col(Integer, **PK)
    email = col(String(255), unique=True, index=True); password_hash = col(String(255))
    full_name = col(String(150)); phone = col(String(20), nullable=True)
    role_id = fk("roles.id", True); is_active = col(Boolean, default=True); email_verified = col(Boolean, default=False)
    role = rel(Role)
class UserAddress(Base, TS):
    __tablename__ = "user_addresses"; id = col(Integer, **PK); user_id = fk("users.id", ondelete="CASCADE")
    building = col(String(150)); street = col(String(150)); area = col(String(100)); emirate = col(String(40))
    country = col(String(60), default="United Arab Emirates"); postal_code = col(String(20), nullable=True); is_default = col(Boolean, default=False)
class Category(Base, TS):
    __tablename__ = "categories"; id = col(Integer, **PK); parent_id = fk("categories.id", True)
    name = col(String(100)); slug = col(String(120), unique=True); image_url = col(String(500), nullable=True); is_active = col(Boolean, default=True)
class Product(Base, TS):
    __tablename__ = "products"; id = col(Integer, **PK); category_id = fk("categories.id")
    name = col(String(200)); slug = col(String(220), unique=True); sku = col(String(60), unique=True); description = col(Text, default="")
    price = col(Numeric(10, 2)); sale_price = col(Numeric(10, 2), nullable=True); status = col(String(20), default="active", index=True)
    is_featured = col(Boolean, default=False); is_new = col(Boolean, default=False); is_bestseller = col(Boolean, default=False)
    tags = col(JSON, default=list); sales_count = col(Integer, default=0)
    category = rel(Category); images = rel("ProductImage", order_by="ProductImage.position", cascade="all,delete-orphan")
    variants = rel("ProductVariant", cascade="all,delete-orphan")
    attributes = rel("ProductAttribute", cascade="all,delete-orphan")
class ProductImage(Base, TS):
    __tablename__ = "product_images"; id = col(Integer, **PK); product_id = fk("products.id", ondelete="CASCADE")
    url = col(String(500)); alt = col(String(200), default=""); position = col(Integer, default=0)
class ProductVariant(Base, TS):
    __tablename__ = "product_variants"; id = col(Integer, **PK); product_id = fk("products.id", ondelete="CASCADE")
    sku = col(String(80), unique=True); size = col(String(20)); color = col(String(40)); color_hex = col(String(9), nullable=True)
    __table_args__ = (UniqueConstraint("product_id", "size", "color"),)
    inventory = rel("Inventory", uselist=False, cascade="all,delete-orphan")
class ProductAttribute(Base, TS):
    __tablename__ = "product_attributes"; id = col(Integer, **PK); product_id = fk("products.id", ondelete="CASCADE")
    name = col(String(80)); value = col(String(255))
class Inventory(Base, TS):
    __tablename__ = "inventory"; id = col(Integer, **PK); variant_id = col(Integer, ForeignKey("product_variants.id", ondelete="CASCADE"), unique=True)
    quantity = col(Integer, default=0); low_stock_threshold = col(Integer, default=5)
class Cart(Base, TS):
    __tablename__ = "carts"; id = col(Integer, **PK); user_id = fk("users.id", True, ondelete="CASCADE"); session_id = col(String(64), nullable=True, index=True)
    items = rel("CartItem", cascade="all,delete-orphan")
class CartItem(Base, TS):
    __tablename__ = "cart_items"; id = col(Integer, **PK); cart_id = fk("carts.id", ondelete="CASCADE"); variant_id = fk("product_variants.id")
    quantity = col(Integer, default=1); __table_args__ = (UniqueConstraint("cart_id", "variant_id"),)
    variant = rel(ProductVariant)
class Wishlist(Base, TS):
    __tablename__ = "wishlists"; id = col(Integer, **PK); user_id = col(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True)
class WishlistItem(Base, TS):
    __tablename__ = "wishlist_items"; id = col(Integer, **PK); wishlist_id = fk("wishlists.id", ondelete="CASCADE"); product_id = fk("products.id", ondelete="CASCADE")
    __table_args__ = (UniqueConstraint("wishlist_id", "product_id"),)
class ShippingZone(Base, TS):
    __tablename__ = "shipping_zones"; id = col(Integer, **PK); name = col(String(80)); emirates = col(JSON, default=list)
class ShippingMethod(Base, TS):
    zone = None  # set below
    __tablename__ = "shipping_methods"; id = col(Integer, **PK); zone_id = fk("shipping_zones.id"); name = col(String(80))
    fee = col(Numeric(10, 2)); free_over = col(Numeric(10, 2), nullable=True); eta = col(String(80), default=""); is_active = col(Boolean, default=True)
class Coupon(Base, TS):
    __tablename__ = "coupons"; id = col(Integer, **PK); code = col(String(40), unique=True); type = col(String(10))  # percent|fixed
    value = col(Numeric(10, 2)); min_order = col(Numeric(10, 2), default=0); expires_at = col(DateTime, nullable=True)
    usage_limit = col(Integer, nullable=True); used_count = col(Integer, default=0); category_id = fk("categories.id", True); is_active = col(Boolean, default=True)
class Order(Base, TS):
    __tablename__ = "orders"; id = col(Integer, **PK); order_number = col(String(30), unique=True); user_id = fk("users.id", True)
    email = col(String(255)); full_name = col(String(150)); phone = col(String(20)); address = col(JSON)
    status = col(String(20), default="pending", index=True); payment_status = col(String(20), default="unpaid"); payment_method = col(String(20))
    subtotal = col(Numeric(10, 2)); discount = col(Numeric(10, 2), default=0); shipping_fee = col(Numeric(10, 2)); vat_rate = col(Numeric(5, 2))
    vat_amount = col(Numeric(10, 2)); total = col(Numeric(10, 2)); coupon_code = col(String(40), nullable=True)
    shipping_method = col(String(80)); tracking_number = col(String(80), nullable=True)
    items = rel("OrderItem", cascade="all,delete-orphan"); payments = rel("Payment"); history = rel("OrderStatusHistory")
class OrderItem(Base, TS):
    __tablename__ = "order_items"; id = col(Integer, **PK); order_id = fk("orders.id", ondelete="CASCADE"); variant_id = fk("product_variants.id", True)
    product_name = col(String(200)); sku = col(String(80)); size = col(String(20)); color = col(String(40))
    unit_price = col(Numeric(10, 2)); quantity = col(Integer); line_total = col(Numeric(10, 2))
class Payment(Base, TS):
    __tablename__ = "payments"; id = col(Integer, **PK); order_id = fk("orders.id"); provider = col(String(30)); provider_ref = col(String(120), nullable=True, index=True)
    amount = col(Numeric(10, 2)); currency = col(String(3), default="AED"); status = col(String(20), default="pending")
class CouponUsage(Base, TS):
    __tablename__ = "coupon_usages"; id = col(Integer, **PK); coupon_id = fk("coupons.id"); order_id = fk("orders.id"); user_id = fk("users.id", True)
class ProductReview(Base, TS):
    __tablename__ = "product_reviews"; id = col(Integer, **PK); product_id = fk("products.id", ondelete="CASCADE"); user_id = fk("users.id")
    rating = col(Integer); title = col(String(150), default=""); body = col(Text, default=""); status = col(String(15), default="pending", index=True)
    user = rel(User)
class NewsletterSubscriber(Base, TS):
    __tablename__ = "newsletter_subscribers"; id = col(Integer, **PK); email = col(String(255), unique=True)
class HomepageBanner(Base, TS):
    __tablename__ = "homepage_banners"; id = col(Integer, **PK); slot = col(String(30), index=True); title = col(String(200)); subtitle = col(String(300), default="")
    image_url = col(String(500)); mobile_image_url = col(String(500), nullable=True); cta_label = col(String(60), default=""); cta_url = col(String(200), default="")
    is_active = col(Boolean, default=True); position = col(Integer, default=0)
class StoreSetting(Base, TS):
    __tablename__ = "store_settings"; key = col(String(60), primary_key=True); value = col(Text)
class OrderStatusHistory(Base, TS):
    __tablename__ = "order_status_history"; id = col(Integer, **PK); order_id = fk("orders.id", ondelete="CASCADE"); status = col(String(20)); note = col(String(255), default="")
class AdminActivityLog(Base, TS):
    __tablename__ = "admin_activity_logs"; id = col(Integer, **PK); admin_id = fk("users.id"); action = col(String(80)); entity = col(String(60)); entity_id = col(String(40), nullable=True); detail = col(JSON, nullable=True)
ShippingMethod.zone = rel(ShippingZone)
Product.__mapper_args__ = {}
ProductVariant.product = rel(Product, viewonly=True)
