import os

from pathlib import Path
from dotenv import load_dotenv

from sqlalchemy import create_engine, URL
from sqlalchemy.orm import DeclarativeBase, sessionmaker


ROOT = Path(__file__).resolve().parents[1]

load_dotenv(ROOT / ".env", override=False)


DATABASE_URL = URL.create(
    drivername="postgresql+psycopg",
    username=os.environ["SRE_DB_USER"],
    password=os.environ["SRE_DB_PASSWORD"],
    host=os.environ["SRE_DB_HOST"],
    port=int(os.environ["SRE_DB_PORT"]),
    database=os.environ["SRE_DB_NAME"],
)


engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=5,
    connect_args={"connect_timeout": 5},
)


SessionLocal = sessionmaker(
    bind=engine,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    pass
