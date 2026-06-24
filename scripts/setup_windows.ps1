# اجرای اولیه پروژه روی ویندوز با دیتابیس Docker و اپلیکیشن venv
if (!(Test-Path .env)) {
  Copy-Item .env.example .env
}

docker compose up -d db

if (!(Test-Path venv)) {
  python -m venv venv
}

.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m app.db.init_db
python -m scripts.seed
uvicorn app.main:app --reload
