import asyncio
from decimal import Decimal

from sqlalchemy import select

from app.core.config import settings
from app.core.security import get_password_hash
from app.db.session import AsyncSessionLocal
from app.models import Banner, BlogPost, Brand, Category, CompanyMember, Product, Service, Portfolio, SiteSetting, User
from app.utils import make_slug


CATEGORIES = [
    ("روشنایی", "💡"), ("برق صنعتی", "🔌"), ("ابزار دقیق", "🔧"), ("اتوماسیون", "🖥️"),
    ("مخابرات", "📡"), ("منابع تغذیه", "🔋"), ("سنسور", "🌡️"), ("قطعات", "🔩"),
]
BRANDS = ["Siemens", "ABB", "Omron", "Schneider", "Moxa", "Phoenix Contact"]
MEMBERS = [
    ("امیر رضایی", "مدیر فروش و تأمین", "هماهنگی خرید، استعلام قیمت و تأمین تجهیزات صنعتی از برندهای معتبر."),
    ("سارا محمدی", "کارشناس اتوماسیون", "مشاوره فنی در انتخاب PLC، HMI، اینورتر و تجهیزات کنترلی."),
    ("علی کریمی", "سرپرست خدمات فنی", "برنامه‌ریزی نصب، راه‌اندازی و پشتیبانی پروژه‌های صنعتی."),
]

PRODUCTS = [
    ("PLC S7-1200 زیمنس", "Siemens", "اتوماسیون", 12500000, 15600000, 20, 8, "🖥️"),
    ("اینورتر ACS580 سه فاز ۱۵kW", "ABB", "برق صنعتی", 8900000, None, 0, 12, "⚡"),
    ("ترموکنترلر E5CC امرن", "Omron", "سنسور", 1850000, 2100000, 12, 25, "🌡️"),
    ("UPS اشنایدر Smart-UPS 1500VA", "Schneider", "منابع تغذیه", 6200000, 7300000, 15, 6, "🔋"),
    ("سوئیچ صنعتی EDS-208A موکسا", "Moxa", "مخابرات", 3450000, None, 0, 10, "📡"),
    ("رله حفاظتی صنعتی", "Phoenix Contact", "برق صنعتی", 950000, None, 0, 40, "🛡️"),
]


async def main() -> None:
    async with AsyncSessionLocal() as db:
        admin = await db.scalar(select(User).where(User.email == settings.ADMIN_EMAIL.lower()))
        if not admin:
            db.add(User(full_name="مدیر سایت", email=settings.ADMIN_EMAIL.lower(), hashed_password=get_password_hash(settings.ADMIN_PASSWORD), role="admin", is_active=True, is_verified=True))

        category_by_name = {}
        for i, (name, icon) in enumerate(CATEGORIES):
            item = await db.scalar(select(Category).where(Category.slug == make_slug(name)))
            if not item:
                item = Category(name=name, slug=make_slug(name), icon=icon, sort_order=i, is_active=True)
                db.add(item)
            category_by_name[name] = item

        brand_by_name = {}
        for name in BRANDS:
            item = await db.scalar(select(Brand).where(Brand.slug == make_slug(name)))
            if not item:
                item = Brand(name=name, slug=make_slug(name), is_active=True)
                db.add(item)
            brand_by_name[name] = item
        await db.flush()

        for i, (name, brand, cat, price, old, discount, stock, emoji) in enumerate(PRODUCTS):
            slug = make_slug(name)
            existing = await db.scalar(select(Product).where(Product.slug == slug))
            if not existing:
                db.add(Product(
                    name=name, slug=slug, sku=f"TS-{1000+i}", brand_id=brand_by_name[brand].id, category_id=category_by_name[cat].id,
                    price=Decimal(price), old_price=Decimal(old) if old else None, discount_percent=discount, stock=stock,
                    short_description=f"{name} مناسب پروژه‌های صنعتی و خطوط تولید", description="مشخصات فنی، قیمت و موجودی این محصول توسط تیم فروش و انبار به‌روزرسانی می‌شود.",
                    image_url=f"emoji:{emoji}", rating=Decimal("4.6"), rating_count=40+i*12,
                    is_active=True, is_featured=i < 5, is_new=i in {1, 5}, is_flash=discount > 0,
                    specs={"گارانتی": "۱۲ ماه", "اصالت": "تضمین اصالت کالا"},
                ))

        for title, icon, desc in [
            ("نصب و راه‌اندازی", "🔧", "نصب حرفه‌ای تجهیزات صنعتی با گارانتی اجرای پروژه"),
            ("تعمیر و نگهداری", "🛠️", "برنامه نگهداری پیشگیرانه و تعمیرات اضطراری"),
            ("مشاوره مهندسی", "📊", "انتخاب تجهیزات، طراحی سیستم و بهینه‌سازی فرایند"),
            ("تأمین قطعات", "📦", "تأمین سریع قطعات یدکی اصل از برندهای معتبر"),
        ]:
            if not await db.scalar(select(Service).where(Service.slug == make_slug(title))):
                db.add(Service(title=title, slug=make_slug(title), icon=icon, description=desc, is_active=True))

        if not await db.scalar(select(Banner).where(Banner.position == "home_hero")):
            db.add(Banner(title="تجهیزات صنعتی و فنی با کیفیت تضمین‌شده", subtitle="فروش آنلاین، مشاوره و خدمات مهندسی", position="home_hero", cta_text="ورود به فروشگاه", link_url="/shop", is_active=True))
            db.add(Banner(title="پیشنهاد ویژه تجهیزات اتوماسیون", subtitle="محصولات منتخب با تخفیف محدود", position="shop_top", cta_text="مشاهده", link_url="/shop", is_active=True))

        for title in ["راه‌اندازی خط اتوماسیون کارخانه", "تأمین تجهیزات برق صنعتی", "طراحی تابلو کنترل"]:
            if not await db.scalar(select(Portfolio).where(Portfolio.slug == make_slug(title))):
                db.add(Portfolio(title=title, slug=make_slug(title), client_name="مشتری سازمانی", industry="صنعت", description="اجرای پروژه صنعتی با تمرکز بر انتخاب تجهیزات مناسب، راه‌اندازی دقیق و پشتیبانی فنی.", is_active=True, is_featured=True))

        if not await db.scalar(select(BlogPost).where(BlogPost.slug == make_slug("راهنمای انتخاب PLC"))):
            db.add(BlogPost(title="راهنمای انتخاب PLC", slug=make_slug("راهنمای انتخاب PLC"), summary="نکات کلیدی برای خرید PLC مناسب پروژه‌های صنعتی", body="در انتخاب PLC باید ظرفیت ورودی و خروجی، پروتکل ارتباطی، قابلیت توسعه و شرایط محیطی پروژه بررسی شود.", is_published=True))

        for i, (full_name, position, bio) in enumerate(MEMBERS):
            if not await db.scalar(select(CompanyMember).where(CompanyMember.full_name == full_name)):
                db.add(CompanyMember(full_name=full_name, position=position, bio=bio, sort_order=i, is_active=True))

        if not await db.scalar(select(SiteSetting).where(SiteSetting.key == "site_phone")):
            db.add(SiteSetting(key="site_phone", value="044-3426-6122"))

        await db.commit()
        print("Seed completed. Admin:", settings.ADMIN_EMAIL, settings.ADMIN_PASSWORD)


if __name__ == "__main__":
    asyncio.run(main())
