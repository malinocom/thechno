# Technoteria Fullstack Shop

نسخه اصلاح‌شده شامل سایت فروشگاهی، پنل ادمین، پنل کاربری، مدیریت سفارش‌ها، اعضای شرکت و فرم همکاری با ما است.

## اجرای محلی

```powershell
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
python -m app.db.init_db
python -m scripts.seed
uvicorn app.main:app --reload
```

## آدرس‌ها

- سایت: `http://localhost:8000`
- پنل کاربر: `http://localhost:8000/account`
- سفارش‌های کاربر: `http://localhost:8000/account/orders`
- پنل ادمین: `http://localhost:8000/admin`

## ورود پیش‌فرض ادمین

```text
admin@example.com
Admin@123456
```

## Deploy روی Vercel

فایل‌های `index.py` و `vercel.json` برای Vercel آماده شده‌اند. مقدارهای حساس را داخل Environment Variables بگذارید، نه داخل کد:

```env
DATABASE_URL=postgresql+asyncpg://USER:PASSWORD@HOST/DB?ssl=require
SECRET_KEY=CHANGE_ME
ENV=production
DEBUG=false
ALLOWED_HOSTS=*
ADMIN_EMAIL=admin@example.com
ADMIN_PASSWORD=Admin@123456
```

بعد از ساخت دیتابیس آنلاین، روی سیستم خودتان با همان `DATABASE_URL` اجرا کنید:

```powershell
python -m app.db.init_db
python -m scripts.seed
```

> اگر از Neon استفاده می‌کنید، `postgresql://` را به `postgresql+asyncpg://` و `sslmode=require` را به `ssl=require` تبدیل کنید.

## تغییرات نسخه موجودی هوشمند و امنیت

- کنترل موجودی در سه مرحله انجام می‌شود: افزودن به سبد، تغییر تعداد سبد و ثبت نهایی سفارش.
- اگر تعداد انتخاب‌شده از موجودی بیشتر باشد، سفارش ثبت نمی‌شود و پیام موجودی ناکافی نمایش داده می‌شود.
- فرم همکاری با ما امکان آپلود رزومه با فرمت‌های `PDF / DOC / DOCX` تا ۵ مگابایت دارد.
- آپلود تصویر فقط با فرمت‌های امن `JPG / JPEG / PNG / WEBP / GIF` پذیرفته می‌شود؛ SVG برای جلوگیری از ریسک XSS مسدود شده است.
- هدرهای امنیتی اصلی، Cookie امن در محیط production، محدودیت فرمت و حجم آپلود، و اعتبارسنجی ورودی‌ها اضافه شده‌اند.
- برای دیتابیس‌های قبلی، بعد از جایگزینی پروژه حتماً اجرا کنید:

```powershell
python -m app.db.init_db
```

این دستور ستون جدید `resume_url` را هم در جدول درخواست‌های همکاری اضافه می‌کند.
