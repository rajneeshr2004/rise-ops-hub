from pathlib import Path
import os

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)


def _database_url() -> str:
    """Use DATABASE_URL in hosted environments; default to local SQLite."""
    configured_url = os.getenv("DATABASE_URL", "").strip()

    if not configured_url:
        sqlite_path = (DATA_DIR / "rise_ops.db").as_posix()
        return f"sqlite:///{sqlite_path}"

    # Neon/Render commonly provide postgresql:// URLs. Use psycopg v3 explicitly.
    if configured_url.startswith("postgres://"):
        return "postgresql+psycopg://" + configured_url[len("postgres://"):]
    if configured_url.startswith("postgresql://"):
        return "postgresql+psycopg://" + configured_url[len("postgresql://"):]

    return configured_url


DATABASE_URL = _database_url()
engine_options = {"pool_pre_ping": True}

if DATABASE_URL.startswith("sqlite:"):
    engine_options["connect_args"] = {"check_same_thread": False}

engine = create_engine(DATABASE_URL, **engine_options)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
