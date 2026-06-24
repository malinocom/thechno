from decimal import Decimal
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.session import get_db
from app.dependencies import get_current_user
from app.models import Banner, BlogPost, Brand, CartItem, Category, CollaborationRequest, CompanyMember, ContactMessage, Order, OrderItem, Portfolio, Product, Service, User

from app.utils import save_document_upload

router = APIRouter(tags=["web"])


def _safe_return(path: str = "/cart") -> str:
    if not path or not path.startswith("/") or path.startswith("//"):
        return "/cart"
    return path


def _safe_external_url(url: str | None) -> str | None:
    if not url:
        return None
    cleaned = url.strip()
    if not cleaned:
        return None
    if cleaned.startswith(("http://", "https://")):
        return cleaned[:500]
    return None


async def global_context(db: AsyncSession, current_user: User | None) -> dict:
    categories = (await db.scalars(select(Category).where(Category.is_active.is_(True)).order_by(Category.sort_order, Category.name))).all()
    brands = (await db.scalars(select(Brand).where(Brand.is_active.is_(True)).order_by(Brand.name))).all()
    cart_count = 0
    if current_user:
        cart_count = await db.scalar(select(func.coalesce(func.sum(CartItem.quantity), 0)).where(CartItem.user_id == current_user.id)) or 0
    return {"categories": categories, "brands": brands, "cart_count": cart_count, "current_user": current_user}


@router.get("/", response_class=HTMLResponse)
async def home(request: Request, db: AsyncSession = Depends(get_db), current_user: User | None = Depends(get_current_user)):
    context = await global_context(db, current_user)
    banners = (await db.scalars(select(Banner).where(Banner.is_active.is_(True)).order_by(Banner.sort_order, Banner.id).limit(6))).all()
    services = (await db.scalars(select(Service).where(Service.is_active.is_(True)).order_by(Service.sort_order, Service.id).limit(6))).all()
    featured_products = (await db.scalars(
        select(Product).options(selectinload(Product.brand), selectinload(Product.category)).where(Product.is_active.is_(True), Product.is_featured.is_(True)).order_by(Product.created_at.desc()).limit(8)
    )).all()
    portfolios = (await db.scalars(select(Portfolio).where(Portfolio.is_active.is_(True), Portfolio.is_featured.is_(True)).order_by(Portfolio.created_at.desc()).limit(6))).all()
    posts = (await db.scalars(select(BlogPost).where(BlogPost.is_published.is_(True)).order_by(BlogPost.published_at.desc().nullslast(), BlogPost.created_at.desc()).limit(3))).all()
    members = (await db.scalars(select(CompanyMember).where(CompanyMember.is_active.is_(True)).order_by(CompanyMember.sort_order, CompanyMember.id).limit(8))).all()
    stats = {
        "products": await db.scalar(select(func.count(Product.id)).where(Product.is_active.is_(True))) or 0,
        "customers": await db.scalar(select(func.count(User.id)).where(User.role == "customer")) or 0,
        "orders": await db.scalar(select(func.count(Order.id))) or 0,
    }
    context.update({"request": request, "banners": banners, "services": services, "featured_products": featured_products, "portfolios": portfolios, "posts": posts, "members": members, "stats": stats})
    return request.app.state.templates.TemplateResponse(request=request, name="index.html", context=context)


@router.get("/shop", response_class=HTMLResponse)
async def shop(
    request: Request,
    q: str | None = None,
    category: str | None = None,
    brand: str | None = None,
    sort: str = "newest",
    page: int = 1,
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_current_user),
):
    page = max(page, 1)
    per_page = 12
    stmt = select(Product).options(selectinload(Product.brand), selectinload(Product.category)).where(Product.is_active.is_(True))
    count_stmt = select(func.count(Product.id)).where(Product.is_active.is_(True))
    filters = []
    if q:
        term = f"%{q.strip()}%"
        filters.append(or_(Product.name.ilike(term), Product.short_description.ilike(term), Product.description.ilike(term), Product.sku.ilike(term)))
    if category:
        cat = await db.scalar(select(Category).where(Category.slug == category))
        if cat:
            filters.append(Product.category_id == cat.id)
    if brand:
        br = await db.scalar(select(Brand).where(Brand.slug == brand))
        if br:
            filters.append(Product.brand_id == br.id)
    for condition in filters:
        stmt = stmt.where(condition)
        count_stmt = count_stmt.where(condition)
    if sort == "price_asc":
        stmt = stmt.order_by(Product.price.asc())
    elif sort == "price_desc":
        stmt = stmt.order_by(Product.price.desc())
    elif sort == "popular":
        stmt = stmt.order_by(Product.rating.desc(), Product.rating_count.desc())
    else:
        stmt = stmt.order_by(Product.created_at.desc())
    total = await db.scalar(count_stmt) or 0
    products = (await db.scalars(stmt.offset((page - 1) * per_page).limit(per_page))).all()
    context = await global_context(db, current_user)
    flash_products = (await db.scalars(select(Product).where(Product.is_active.is_(True), Product.is_flash.is_(True)).limit(8))).all()
    context.update({
        "request": request,
        "products": products,
        "flash_products": flash_products,
        "total": total,
        "page": page,
        "pages": max((total + per_page - 1) // per_page, 1),
        "q": q or "",
        "active_category": category,
        "active_brand": brand,
        "sort": sort,
    })
    return request.app.state.templates.TemplateResponse(request=request, name="shop.html", context=context)


@router.get("/product/{slug}", response_class=HTMLResponse)
async def product_detail(slug: str, request: Request, db: AsyncSession = Depends(get_db), current_user: User | None = Depends(get_current_user)):
    product = await db.scalar(select(Product).options(selectinload(Product.brand), selectinload(Product.category), selectinload(Product.reviews)).where(Product.slug == slug, Product.is_active.is_(True)))
    if not product:
        return request.app.state.templates.TemplateResponse(request=request, name="404.html", context={"request": request}, status_code=404)
    related = (await db.scalars(select(Product).where(Product.is_active.is_(True), Product.category_id == product.category_id, Product.id != product.id).limit(4))).all()
    context = await global_context(db, current_user)
    context.update({"request": request, "product": product, "related": related})
    return request.app.state.templates.TemplateResponse(request=request, name="product_detail.html", context=context)


@router.post("/contact")
async def contact(full_name: str = Form(...), phone: str | None = Form(None), email: str | None = Form(None), subject: str | None = Form(None), message: str = Form(...), db: AsyncSession = Depends(get_db)):
    db.add(ContactMessage(full_name=full_name, phone=phone, email=email, subject=subject, message=message))
    await db.commit()
    return RedirectResponse("/#contact?sent=1", status_code=303)


@router.post("/collaboration")
async def collaboration_request(
    full_name: str = Form(...),
    phone: str = Form(...),
    email: str | None = Form(None),
    cooperation_field: str = Form(...),
    city: str | None = Form(None),
    experience_years: str | None = Form(None),
    portfolio_url: str | None = Form(None),
    message: str | None = Form(None),
    resume: UploadFile | None = File(None),
    db: AsyncSession = Depends(get_db),
):
    resume_url = await save_document_upload(resume, "resumes") if resume and resume.filename else None
    db.add(CollaborationRequest(
        full_name=full_name.strip()[:180],
        phone=phone.strip()[:40],
        email=email.strip()[:255] if email else None,
        cooperation_field=cooperation_field.strip()[:160],
        city=city.strip()[:120] if city else None,
        experience_years=experience_years.strip()[:40] if experience_years else None,
        portfolio_url=_safe_external_url(portfolio_url),
        resume_url=resume_url,
        message=message.strip()[:4000] if message else None,
    ))
    await db.commit()
    return RedirectResponse("/#collaboration?collab_sent=1", status_code=303)

@router.get("/account", response_class=HTMLResponse)
async def account_dashboard(request: Request, db: AsyncSession = Depends(get_db), current_user: User | None = Depends(get_current_user)):
    if not current_user:
        return RedirectResponse("/login?next=/account", status_code=303)
    context = await global_context(db, current_user)
    recent_orders = (await db.scalars(
        select(Order).where(Order.user_id == current_user.id).order_by(Order.created_at.desc()).limit(5)
    )).all()
    total_orders = await db.scalar(select(func.count(Order.id)).where(Order.user_id == current_user.id)) or 0
    last_order = recent_orders[0] if recent_orders else None
    context.update({"request": request, "recent_orders": recent_orders, "total_orders": total_orders, "last_order": last_order})
    return request.app.state.templates.TemplateResponse(request=request, name="account/dashboard.html", context=context)


@router.post("/account/profile")
async def update_account_profile(
    full_name: str = Form(...),
    phone: str | None = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_current_user),
):
    if not current_user:
        return RedirectResponse("/login?next=/account", status_code=303)
    cleaned_phone = phone.strip() if phone else None
    if cleaned_phone:
        duplicate = await db.scalar(select(User).where(User.phone == cleaned_phone, User.id != current_user.id))
        if duplicate:
            return RedirectResponse("/account?phone_error=1", status_code=303)
    current_user.full_name = full_name.strip()
    current_user.phone = cleaned_phone
    await db.commit()
    return RedirectResponse("/account?updated=1", status_code=303)


@router.get("/account/orders", response_class=HTMLResponse)
async def account_orders(request: Request, db: AsyncSession = Depends(get_db), current_user: User | None = Depends(get_current_user)):
    if not current_user:
        return RedirectResponse("/login?next=/account/orders", status_code=303)
    context = await global_context(db, current_user)
    orders = (await db.scalars(
        select(Order).where(Order.user_id == current_user.id).order_by(Order.created_at.desc())
    )).all()
    context.update({"request": request, "orders": orders})
    return request.app.state.templates.TemplateResponse(request=request, name="account/orders.html", context=context)


@router.get("/account/orders/{order_id}", response_class=HTMLResponse)
async def account_order_detail(order_id: int, request: Request, db: AsyncSession = Depends(get_db), current_user: User | None = Depends(get_current_user)):
    if not current_user:
        return RedirectResponse("/login?next=/account/orders", status_code=303)
    order = await db.scalar(
        select(Order).options(selectinload(Order.items)).where(Order.id == order_id, Order.user_id == current_user.id)
    )
    if not order:
        return request.app.state.templates.TemplateResponse(request=request, name="404.html", context={"request": request, "current_user": current_user}, status_code=404)
    context = await global_context(db, current_user)
    context.update({"request": request, "order": order})
    return request.app.state.templates.TemplateResponse(request=request, name="account/order_detail.html", context=context)


@router.get("/cart", response_class=HTMLResponse)
async def cart_page(request: Request, db: AsyncSession = Depends(get_db), current_user: User | None = Depends(get_current_user)):
    if not current_user:
        return RedirectResponse("/login?next=/cart", status_code=303)
    items = (await db.scalars(select(CartItem).options(selectinload(CartItem.product)).where(CartItem.user_id == current_user.id))).all()
    subtotal = sum((item.product.final_price * item.quantity for item in items), Decimal(0))
    context = await global_context(db, current_user)
    context.update({"request": request, "items": items, "subtotal": subtotal})
    return request.app.state.templates.TemplateResponse(request=request, name="cart.html", context=context)


@router.post("/cart/add/{product_id}")
async def add_to_cart(
    product_id: int,
    quantity: int = Form(1),
    next_url: str | None = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_current_user),
):
    if not current_user:
        return RedirectResponse("/login?next=/shop", status_code=303)
    quantity = max(int(quantity or 1), 1)
    product = await db.get(Product, product_id)
    return_to = _safe_return(next_url or "/cart")
    if not product or not product.is_active or product.stock <= 0:
        return RedirectResponse(f"{return_to}?error=out_of_stock", status_code=303)
    item = await db.scalar(select(CartItem).where(CartItem.user_id == current_user.id, CartItem.product_id == product_id))
    current_quantity = item.quantity if item else 0
    requested_quantity = current_quantity + quantity
    if requested_quantity > product.stock:
        return RedirectResponse(f"{return_to}?error=stock&available={product.stock}", status_code=303)
    if item:
        item.quantity = requested_quantity
    else:
        db.add(CartItem(user_id=current_user.id, product_id=product_id, quantity=quantity))
    await db.commit()
    return RedirectResponse("/cart", status_code=303)


@router.post("/cart/update/{item_id}")
async def update_cart(item_id: int, quantity: int = Form(...), db: AsyncSession = Depends(get_db), current_user: User | None = Depends(get_current_user)):
    if not current_user:
        return RedirectResponse("/login?next=/cart", status_code=303)
    item = await db.scalar(select(CartItem).options(selectinload(CartItem.product)).where(CartItem.id == item_id, CartItem.user_id == current_user.id))
    if item:
        quantity = int(quantity or 0)
        if quantity <= 0:
            await db.delete(item)
            await db.commit()
            return RedirectResponse("/cart?removed=1", status_code=303)
        if not item.product or not item.product.is_active or item.product.stock <= 0:
            await db.delete(item)
            await db.commit()
            return RedirectResponse("/cart?error=out_of_stock", status_code=303)
        if quantity > item.product.stock:
            return RedirectResponse(f"/cart?error=stock&available={item.product.stock}", status_code=303)
        item.quantity = quantity
        await db.commit()
    return RedirectResponse("/cart", status_code=303)


@router.post("/checkout")
async def checkout(full_name: str = Form(...), phone: str = Form(...), address: str = Form(...), notes: str | None = Form(None), db: AsyncSession = Depends(get_db), current_user: User | None = Depends(get_current_user)):
    if not current_user:
        return RedirectResponse("/login?next=/cart", status_code=303)
    items = (await db.scalars(select(CartItem).options(selectinload(CartItem.product)).where(CartItem.user_id == current_user.id))).all()
    if not items:
        return RedirectResponse("/cart?error=empty", status_code=303)

    locked_products: dict[int, Product] = {}
    for item in items:
        product = await db.scalar(select(Product).where(Product.id == item.product_id).with_for_update())
        if not product or not product.is_active or product.stock <= 0:
            return RedirectResponse("/cart?error=out_of_stock", status_code=303)
        if item.quantity > product.stock:
            return RedirectResponse(f"/cart?error=stock&available={product.stock}", status_code=303)
        locked_products[item.product_id] = product

    subtotal = sum((locked_products[item.product_id].final_price * item.quantity for item in items), Decimal(0))
    order = Order(
        order_number=f"TS-{uuid4().hex[:10].upper()}",
        user_id=current_user.id,
        full_name=full_name.strip()[:180],
        phone=phone.strip()[:40],
        address=address.strip()[:2000],
        subtotal=subtotal,
        shipping_cost=Decimal(0),
        total=subtotal,
        notes=notes.strip()[:2000] if notes else None,
    )
    db.add(order)
    await db.flush()
    for item in items:
        product = locked_products[item.product_id]
        db.add(OrderItem(order_id=order.id, product_id=product.id, product_name=product.name, unit_price=product.final_price, quantity=item.quantity, total_price=product.final_price * item.quantity))
        product.stock -= item.quantity
        await db.delete(item)
    await db.commit()
    return RedirectResponse(f"/cart?ordered={order.order_number}", status_code=303)
