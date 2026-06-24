from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.session import get_db
from app.models import Brand, Category, Product
from app.schemas import BrandRead, CategoryRead, ProductRead

router = APIRouter(prefix="/api", tags=["api"])


@router.get("/products", response_model=list[ProductRead])
async def products(q: str | None = None, limit: int = Query(20, le=100), db: AsyncSession = Depends(get_db)):
    stmt = select(Product).options(selectinload(Product.brand), selectinload(Product.category)).where(Product.is_active.is_(True))
    if q:
        term = f"%{q}%"
        stmt = stmt.where(or_(Product.name.ilike(term), Product.short_description.ilike(term), Product.description.ilike(term)))
    return (await db.scalars(stmt.order_by(Product.created_at.desc()).limit(limit))).all()


@router.get("/categories", response_model=list[CategoryRead])
async def categories(db: AsyncSession = Depends(get_db)):
    return (await db.scalars(select(Category).where(Category.is_active.is_(True)).order_by(Category.sort_order, Category.name))).all()


@router.get("/brands", response_model=list[BrandRead])
async def brands(db: AsyncSession = Depends(get_db)):
    return (await db.scalars(select(Brand).where(Brand.is_active.is_(True)).order_by(Brand.name))).all()
