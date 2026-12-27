from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import declarative_base, sessionmaker

from app.core.config import settings


def make_engine(url):
    url = make_url(url)
    if url.get_backend_name() == "mysql":
        url = url.set(drivername="mysql+pymysql").update_query_dict({"charset": "utf8mb4"})
        return create_engine(url, pool_pre_ping=True, pool_recycle=1800, isolation_level="READ COMMITTED")
    engine = create_engine(url, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")

    return engine


engine = make_engine(settings.DATABASE_URL)
SessionLocal = sessionmaker(autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    with SessionLocal() as db:
        yield db


def serialize_writes(db, name: str):
    # All scheduling writers acquire the same row before checking overlapping intervals.
    db.execute(text("UPDATE write_locks SET revision=1-revision WHERE name=:name"), {"name": name})
