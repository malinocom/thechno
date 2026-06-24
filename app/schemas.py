from decimal import Decimal
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    phone: str | None = None
    password: str = Field(min_length=8)


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    full_name: str
    email: EmailStr
    phone: str | None = None
    role: str
    is_active: bool


class LoginInput(BaseModel):
    email: EmailStr
    password: str


class CategoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    slug: str
    icon: str | None = None


class BrandRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    slug: str
    logo_url: str | None = None


class ProductRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    slug: str
    sku: str | None = None
    short_description: str | None = None
    price: Decimal
    old_price: Decimal | None = None
    discount_percent: int
    stock: int
    image_url: str | None = None
    rating: Decimal
    rating_count: int
    is_featured: bool
    is_new: bool
    is_flash: bool


class OrderCheckout(BaseModel):
    full_name: str
    phone: str
    address: str
    notes: str | None = None
