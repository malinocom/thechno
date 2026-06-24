from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.session import get_db
from app.dependencies import require_admin
from app.models import Banner, BlogPost, Brand, Category, CollaborationRequest, CompanyMember, ContactMessage, Order, Portfolio, Product, Service, User
from app.utils import make_slug, save_upload

router = APIRouter(prefix="/admin", tags=["admin"])


def bool_from_form(value: str | None) -> bool:
    return value in {"on", "true", "1", "yes"}


def to_decimal(value: str | None) -> Decimal:
    if not value:
        return Decimal(0)
    return Decimal(str(value).replace(",", "").strip() or "0")


async def unique_slug(db: AsyncSession, model: type, text: str, current_id: int | None = None) -> str:
    base = make_slug(text)
    slug = base
    i = 2
    while True:
        stmt = select(model).where(model.slug == slug)
        if current_id:
            stmt = stmt.where(model.id != current_id)
        exists = await db.scalar(stmt)
        if not exists:
            return slug
        slug = f"{base}-{i}"
        i += 1


async def admin_base_context(request: Request, db: AsyncSession, admin: User) -> dict[str, Any]:
    unread_messages = await db.scalar(select(func.count(ContactMessage.id)).where(ContactMessage.is_read.is_(False))) or 0
    new_collabs = await db.scalar(select(func.count(CollaborationRequest.id)).where(CollaborationRequest.is_read.is_(False))) or 0
    return {"request": request, "current_user": admin, "unread_messages": unread_messages, "new_collabs": new_collabs}


@router.get("", response_class=HTMLResponse)
async def dashboard(request: Request, db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    context = await admin_base_context(request, db, admin)
    counts = {
        "products": await db.scalar(select(func.count(Product.id))) or 0,
        "users": await db.scalar(select(func.count(User.id))) or 0,
        "orders": await db.scalar(select(func.count(Order.id))) or 0,
        "messages": await db.scalar(select(func.count(ContactMessage.id))) or 0,
        "portfolios": await db.scalar(select(func.count(Portfolio.id))) or 0,
        "members": await db.scalar(select(func.count(CompanyMember.id))) or 0,
        "collaborations": await db.scalar(select(func.count(CollaborationRequest.id))) or 0,
    }
    latest_orders = (await db.scalars(select(Order).order_by(Order.created_at.desc()).limit(8))).all()
    latest_users = (await db.scalars(select(User).order_by(User.created_at.desc()).limit(8))).all()
    context.update({"counts": counts, "latest_orders": latest_orders, "latest_users": latest_users})
    return request.app.state.templates.TemplateResponse(request=request, name="admin/dashboard.html", context=context)


@router.get("/products", response_class=HTMLResponse)
async def products(request: Request, db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    items = (await db.scalars(select(Product).options(selectinload(Product.category), selectinload(Product.brand)).order_by(Product.created_at.desc()))).all()
    context = await admin_base_context(request, db, admin)
    context.update({"items": items})
    return request.app.state.templates.TemplateResponse(request=request, name="admin/products.html", context=context)


@router.get("/products/new", response_class=HTMLResponse)
async def product_new(request: Request, db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    categories = (await db.scalars(select(Category).order_by(Category.name))).all()
    brands = (await db.scalars(select(Brand).order_by(Brand.name))).all()
    context = await admin_base_context(request, db, admin)
    context.update({"item": None, "categories": categories, "brands": brands})
    return request.app.state.templates.TemplateResponse(request=request, name="admin/product_form.html", context=context)


@router.post("/products")
async def product_create(
    name: str = Form(...), sku: str | None = Form(None), category_id: int | None = Form(None), brand_id: int | None = Form(None),
    price: str = Form("0"), old_price: str | None = Form(None), discount_percent: int = Form(0), stock: int = Form(0),
    short_description: str | None = Form(None), description: str | None = Form(None), is_active: str | None = Form(None), is_featured: str | None = Form(None),
    is_new: str | None = Form(None), is_flash: str | None = Form(None), specs: str | None = Form(None), image: UploadFile | None = File(None),
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)
):
    image_url = await save_upload(image, "products") if image and image.filename else None
    product = Product(
        name=name.strip(), slug=await unique_slug(db, Product, name), sku=sku or None,
        category_id=category_id or None, brand_id=brand_id or None, price=to_decimal(price), old_price=to_decimal(old_price) if old_price else None,
        discount_percent=discount_percent or 0, stock=stock or 0, short_description=short_description, description=description,
        image_url=image_url, is_active=bool_from_form(is_active), is_featured=bool_from_form(is_featured), is_new=bool_from_form(is_new), is_flash=bool_from_form(is_flash),
        specs={"توضیحات": specs} if specs else None,
    )
    db.add(product)
    await db.commit()
    return RedirectResponse("/admin/products", status_code=303)


@router.get("/products/{item_id}/edit", response_class=HTMLResponse)
async def product_edit(item_id: int, request: Request, db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    item = await db.get(Product, item_id)
    categories = (await db.scalars(select(Category).order_by(Category.name))).all()
    brands = (await db.scalars(select(Brand).order_by(Brand.name))).all()
    context = await admin_base_context(request, db, admin)
    context.update({"item": item, "categories": categories, "brands": brands})
    return request.app.state.templates.TemplateResponse(request=request, name="admin/product_form.html", context=context)


@router.post("/products/{item_id}")
async def product_update(
    item_id: int, name: str = Form(...), sku: str | None = Form(None), category_id: int | None = Form(None), brand_id: int | None = Form(None),
    price: str = Form("0"), old_price: str | None = Form(None), discount_percent: int = Form(0), stock: int = Form(0),
    short_description: str | None = Form(None), description: str | None = Form(None), is_active: str | None = Form(None), is_featured: str | None = Form(None),
    is_new: str | None = Form(None), is_flash: str | None = Form(None), specs: str | None = Form(None), image: UploadFile | None = File(None),
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)
):
    item = await db.get(Product, item_id)
    if not item:
        return RedirectResponse("/admin/products", status_code=303)
    item.name = name.strip()
    item.slug = await unique_slug(db, Product, name, current_id=item_id)
    item.sku = sku or None
    item.category_id = category_id or None
    item.brand_id = brand_id or None
    item.price = to_decimal(price)
    item.old_price = to_decimal(old_price) if old_price else None
    item.discount_percent = discount_percent or 0
    item.stock = stock or 0
    item.short_description = short_description
    item.description = description
    item.is_active = bool_from_form(is_active)
    item.is_featured = bool_from_form(is_featured)
    item.is_new = bool_from_form(is_new)
    item.is_flash = bool_from_form(is_flash)
    item.specs = {"توضیحات": specs} if specs else None
    if image and image.filename:
        item.image_url = await save_upload(image, "products")
    await db.commit()
    return RedirectResponse("/admin/products", status_code=303)


@router.post("/products/{item_id}/delete")
async def product_delete(item_id: int, db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    item = await db.get(Product, item_id)
    if item:
        await db.delete(item)
        await db.commit()
    return RedirectResponse("/admin/products", status_code=303)


@router.get("/catalog/{kind}", response_class=HTMLResponse)
async def catalog_list(kind: str, request: Request, db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    model_map = {"categories": Category, "brands": Brand, "services": Service, "portfolios": Portfolio, "banners": Banner, "posts": BlogPost}
    model = model_map.get(kind)
    if not model:
        return RedirectResponse("/admin", status_code=303)
    items = (await db.scalars(select(model).order_by(model.created_at.desc()))).all()
    context = await admin_base_context(request, db, admin)
    context.update({"kind": kind, "items": items})
    return request.app.state.templates.TemplateResponse(request=request, name="admin/catalog.html", context=context)


@router.post("/catalog/{kind}")
async def catalog_create(kind: str, request: Request, db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    form = await request.form()
    image = form.get("image")
    image_url = None
    if hasattr(image, "filename") and image.filename:
        image_url = await save_upload(image, kind)
    title = str(form.get("title") or form.get("name") or "").strip()
    model_map = {"categories": Category, "brands": Brand, "services": Service, "portfolios": Portfolio, "banners": Banner, "posts": BlogPost}
    if kind not in model_map:
        return RedirectResponse("/admin", status_code=303)
    slug = None if kind == "banners" else await unique_slug(db, model_map[kind], title)
    if kind == "categories":
        item = Category(name=title, slug=slug, description=form.get("description"), icon=form.get("icon"), is_active=bool_from_form(form.get("is_active") or "on"))
    elif kind == "brands":
        item = Brand(name=title, slug=slug, logo_url=image_url or form.get("image_url"), is_active=bool_from_form(form.get("is_active") or "on"))
    elif kind == "services":
        item = Service(title=title, slug=slug, description=form.get("description"), icon=form.get("icon"), image_url=image_url, is_active=bool_from_form(form.get("is_active") or "on"))
    elif kind == "portfolios":
        item = Portfolio(title=title, slug=slug, client_name=form.get("client_name"), industry=form.get("industry"), description=form.get("description"), image_url=image_url, is_active=bool_from_form(form.get("is_active") or "on"), is_featured=bool_from_form(form.get("is_featured")))
    elif kind == "banners":
        item = Banner(title=title, subtitle=form.get("description"), position=form.get("position") or "home_hero", image_url=image_url, link_url=form.get("link_url"), cta_text=form.get("cta_text"), is_active=bool_from_form(form.get("is_active") or "on"))
    elif kind == "posts":
        item = BlogPost(title=title, slug=slug, summary=form.get("summary"), body=form.get("description"), image_url=image_url, is_published=bool_from_form(form.get("is_active") or "on"))
    else:
        return RedirectResponse("/admin", status_code=303)
    db.add(item)
    await db.commit()
    return RedirectResponse(f"/admin/catalog/{kind}", status_code=303)


@router.post("/catalog/{kind}/{item_id}/delete")
async def catalog_delete(kind: str, item_id: int, db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    model_map = {"categories": Category, "brands": Brand, "services": Service, "portfolios": Portfolio, "banners": Banner, "posts": BlogPost}
    model = model_map.get(kind)
    if model:
        item = await db.get(model, item_id)
        if item:
            await db.delete(item)
            await db.commit()
    return RedirectResponse(f"/admin/catalog/{kind}", status_code=303)


@router.get("/users", response_class=HTMLResponse)
async def users(request: Request, db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    items = (await db.scalars(select(User).order_by(User.created_at.desc()))).all()
    context = await admin_base_context(request, db, admin)
    context.update({"items": items})
    return request.app.state.templates.TemplateResponse(request=request, name="admin/users.html", context=context)


@router.post("/users/{user_id}/role")
async def user_role(user_id: int, role: str = Form(...), is_active: str | None = Form(None), db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    user = await db.get(User, user_id)
    if user:
        user.role = role
        user.is_active = bool_from_form(is_active)
        await db.commit()
    return RedirectResponse("/admin/users", status_code=303)


@router.get("/orders", response_class=HTMLResponse)
async def orders(request: Request, db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    items = (await db.scalars(select(Order).options(selectinload(Order.items), selectinload(Order.user)).order_by(Order.created_at.desc()))).all()
    context = await admin_base_context(request, db, admin)
    context.update({"items": items})
    return request.app.state.templates.TemplateResponse(request=request, name="admin/orders.html", context=context)


@router.post("/orders/{order_id}/status")
async def order_status(order_id: int, status: str = Form(...), payment_status: str = Form(...), db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    order = await db.get(Order, order_id)
    if order:
        order.status = status
        order.payment_status = payment_status
        await db.commit()
    return RedirectResponse("/admin/orders", status_code=303)


@router.get("/messages", response_class=HTMLResponse)
async def messages(request: Request, db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    items = (await db.scalars(select(ContactMessage).order_by(ContactMessage.created_at.desc()))).all()
    context = await admin_base_context(request, db, admin)
    context.update({"items": items})
    return request.app.state.templates.TemplateResponse(request=request, name="admin/messages.html", context=context)


@router.post("/messages/{message_id}/read")
async def message_read(message_id: int, db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    msg = await db.get(ContactMessage, message_id)
    if msg:
        msg.is_read = True
        await db.commit()
    return RedirectResponse("/admin/messages", status_code=303)


@router.get("/members", response_class=HTMLResponse)
async def members(request: Request, db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    items = (await db.scalars(select(CompanyMember).order_by(CompanyMember.sort_order, CompanyMember.id))).all()
    context = await admin_base_context(request, db, admin)
    context.update({"items": items})
    return request.app.state.templates.TemplateResponse(request=request, name="admin/members.html", context=context)


@router.get("/members/new", response_class=HTMLResponse)
async def member_new(request: Request, db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    context = await admin_base_context(request, db, admin)
    context.update({"item": None})
    return request.app.state.templates.TemplateResponse(request=request, name="admin/member_form.html", context=context)


@router.post("/members")
async def member_create(
    full_name: str = Form(...), position: str | None = Form(None), bio: str | None = Form(None),
    email: str | None = Form(None), phone: str | None = Form(None), linkedin_url: str | None = Form(None),
    sort_order: int = Form(0), is_active: str | None = Form(None), image: UploadFile | None = File(None),
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)
):
    image_url = await save_upload(image, "members") if image and image.filename else None
    db.add(CompanyMember(
        full_name=full_name.strip(), position=position, bio=bio, email=email or None, phone=phone or None,
        linkedin_url=linkedin_url or None, sort_order=sort_order or 0, image_url=image_url,
        is_active=bool_from_form(is_active)
    ))
    await db.commit()
    return RedirectResponse("/admin/members", status_code=303)


@router.get("/members/{item_id}/edit", response_class=HTMLResponse)
async def member_edit(item_id: int, request: Request, db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    item = await db.get(CompanyMember, item_id)
    context = await admin_base_context(request, db, admin)
    context.update({"item": item})
    return request.app.state.templates.TemplateResponse(request=request, name="admin/member_form.html", context=context)


@router.post("/members/{item_id}")
async def member_update(
    item_id: int, full_name: str = Form(...), position: str | None = Form(None), bio: str | None = Form(None),
    email: str | None = Form(None), phone: str | None = Form(None), linkedin_url: str | None = Form(None),
    sort_order: int = Form(0), is_active: str | None = Form(None), image: UploadFile | None = File(None),
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)
):
    item = await db.get(CompanyMember, item_id)
    if not item:
        return RedirectResponse("/admin/members", status_code=303)
    item.full_name = full_name.strip()
    item.position = position
    item.bio = bio
    item.email = email or None
    item.phone = phone or None
    item.linkedin_url = linkedin_url or None
    item.sort_order = sort_order or 0
    item.is_active = bool_from_form(is_active)
    if image and image.filename:
        item.image_url = await save_upload(image, "members")
    await db.commit()
    return RedirectResponse("/admin/members", status_code=303)


@router.post("/members/{item_id}/delete")
async def member_delete(item_id: int, db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    item = await db.get(CompanyMember, item_id)
    if item:
        await db.delete(item)
        await db.commit()
    return RedirectResponse("/admin/members", status_code=303)


@router.get("/collaborations", response_class=HTMLResponse)
async def collaborations(request: Request, db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    items = (await db.scalars(select(CollaborationRequest).order_by(CollaborationRequest.created_at.desc()))).all()
    context = await admin_base_context(request, db, admin)
    context.update({"items": items})
    return request.app.state.templates.TemplateResponse(request=request, name="admin/collaborations.html", context=context)


@router.post("/collaborations/{item_id}/status")
async def collaboration_status(item_id: int, status: str = Form("reviewed"), db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    item = await db.get(CollaborationRequest, item_id)
    if item:
        item.status = status
        item.is_read = True
        await db.commit()
    return RedirectResponse("/admin/collaborations", status_code=303)


@router.post("/collaborations/{item_id}/delete")
async def collaboration_delete(item_id: int, db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    item = await db.get(CollaborationRequest, item_id)
    if item:
        await db.delete(item)
        await db.commit()
    return RedirectResponse("/admin/collaborations", status_code=303)
