"""Shared MySQL connection and environment helpers."""

import os
from pathlib import Path
from urllib.parse import quote_plus
from dotenv import load_dotenv
import pymysql
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine


def get_project_root() -> Path:
    """Return the repository root directory."""
    return Path(__file__).resolve().parent.parent


def load_env() -> Path:
    """Load environment variables from .env at the project root."""
    root = get_project_root()
    env_path = root / ".env"
    if not env_path.exists():
        raise FileNotFoundError(f"Missing .env file at {env_path}")
    load_dotenv(env_path)
    return root


def get_connection(autocommit: bool = False) -> pymysql.connections.Connection:
    """Create a PyMySQL connection using .env credentials."""
    load_env()
    return pymysql.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.getenv("MYSQL_USER", "prospect_user"),
        password=os.environ["MYSQL_PASSWORD"],
        database=os.getenv("MYSQL_DB", "prospect_dq"),
        charset="utf8mb4",
        autocommit=autocommit,
        cursorclass=pymysql.cursors.DictCursor,
    )


def get_engine() -> Engine:
    """Create a SQLAlchemy engine for pandas read_sql operations."""
    load_env()
    host = os.getenv("MYSQL_HOST", "127.0.0.1")
    port = os.getenv("MYSQL_PORT", "3306")
    user = os.getenv("MYSQL_USER", "prospect_user")
    password = quote_plus(os.environ["MYSQL_PASSWORD"])
    db = os.getenv("MYSQL_DB", "prospect_dq")
    return create_engine(f"mysql+pymysql://{user}:{password}@{host}:{port}/{db}?charset=utf8mb4")
