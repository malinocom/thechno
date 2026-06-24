import asyncio

from sqlalchemy import text

from app.db.base import Base
from app.db.session import engine
import app.models  # noqa: F401


async def init_db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # Lightweight forward-compatible schema patch for databases created
        # before the collaboration resume upload feature was added.
        await conn.execute(text("ALTER TABLE IF EXISTS collaboration_requests ADD COLUMN IF NOT EXISTS resume_url VARCHAR(500)"))


if __name__ == "__main__":
    asyncio.run(init_db())
