from datetime import datetime

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import AUTH_COOKIE, create_access_token, get_password_hash, verify_password
from app.db.session import get_db
from app.dependencies import get_current_user
from app.models import User

router = APIRouter(tags=["auth"])


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request, current_user: User | None = Depends(get_current_user)):
    if current_user:
        return RedirectResponse("/", status_code=303)
    return request.app.state.templates.TemplateResponse(request=request, name="auth/login.html", context={"request": request, "current_user": current_user})


@router.get("/register", response_class=HTMLResponse)
async def register_page(request: Request, current_user: User | None = Depends(get_current_user)):
    if current_user:
        return RedirectResponse("/", status_code=303)
    return request.app.state.templates.TemplateResponse(request=request, name="auth/register.html", context={"request": request, "current_user": current_user})


@router.post("/auth/register")
async def register(
    full_name: str = Form(...),
    email: str = Form(...),
    phone: str | None = Form(None),
    password: str = Form(...),
    db: AsyncSession = Depends(get_db),
):
    if len(password) < 8 or len(password.encode("utf-8")) > 72:
        return RedirectResponse("/register?error=weak_password", status_code=303)
    existing = await db.scalar(select(User).where(User.email == email.lower().strip()))
    if existing:
        return RedirectResponse("/register?error=email_exists", status_code=303)
    user = User(
        full_name=full_name.strip(),
        email=email.lower().strip(),
        phone=phone.strip() if phone else None,
        hashed_password=get_password_hash(password),
        role="customer",
        is_active=True,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    response = RedirectResponse("/", status_code=303)
    response.set_cookie(AUTH_COOKIE, create_access_token(user.id), httponly=True, secure=settings.is_production, samesite="lax", max_age=60 * 60 * 24 * 7)
    return response


@router.post("/auth/login")
async def login(email: str = Form(...), password: str = Form(...), db: AsyncSession = Depends(get_db)):
    user = await db.scalar(select(User).where(User.email == email.lower().strip()))
    if not user or not verify_password(password, user.hashed_password) or not user.is_active:
        return RedirectResponse("/login?error=invalid", status_code=303)
    user.last_login_at = datetime.utcnow()
    await db.commit()
    response = RedirectResponse("/admin" if user.is_admin else "/account", status_code=303)
    response.set_cookie(AUTH_COOKIE, create_access_token(user.id), httponly=True, secure=settings.is_production, samesite="lax", max_age=60 * 60 * 24 * 7)
    return response


@router.post("/auth/logout")
async def logout():
    response = RedirectResponse("/", status_code=303)
    response.delete_cookie(AUTH_COOKIE, secure=settings.is_production, samesite="lax")
    return response
