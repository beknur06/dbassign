"""Shared database helpers (engine + running .sql files)."""
import os
from pathlib import Path

from sqlalchemy import create_engine

BASE_DIR = Path(__file__).resolve().parent
SQL_DIR = BASE_DIR / "sql"

# Load .env if present (local development); on the hosting provider set DATABASE_URL directly.
_env = BASE_DIR / ".env"
if _env.exists():
    for line in _env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


def database_url() -> str:
    url = os.environ.get(
        "DATABASE_URL", "postgresql+psycopg2://postgres:postgres@localhost:5432/conference_db"
    )
    # Hosting providers often give postgres:// or postgresql:// - force the psycopg2 driver.
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg2://" + url[len("postgresql://"):]
    return url


def get_engine(echo: bool = False):
    return create_engine(database_url(), echo=echo, pool_pre_ping=True, future=True)


def run_sql_file(conn, filename: str) -> None:
    """Execute a whole .sql script (multiple statements) on an open connection."""
    sql = (SQL_DIR / filename).read_text(encoding="utf-8")
    conn.exec_driver_sql(sql)
