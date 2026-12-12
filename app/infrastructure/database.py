from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool


# [POO] Clase base declarativa de SQLAlchemy: de ella heredan todas las
# entidades ORM, lo que aporta el mapeo y la metadata compartida.
class Base(DeclarativeBase):
    """Declarative base shared by every mapped entity."""


def _enable_sqlite_foreign_keys(dbapi_connection, _record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


# [POO] Clase que encapsula el motor y la fábrica de sesiones; actúa como
# frontera de composición e inyección para el resto de la aplicación.
class Database:
    """Owns the engine and hands out short-lived sessions."""

    def __init__(self, url: str, *, echo: bool = False) -> None:
        options: dict = {"future": True, "echo": echo}
        if url.startswith("sqlite"):
            options["connect_args"] = {"check_same_thread": False}
        if ":memory:" in url:
            options["poolclass"] = StaticPool
        self.engine: Engine = create_engine(url, **options)
        if url.startswith("sqlite"):
            event.listen(self.engine, "connect", _enable_sqlite_foreign_keys)
        self._session_factory = sessionmaker(
            bind=self.engine, class_=Session, expire_on_commit=False
        )

    def create_all(self) -> None:
        from app import domain  # noqa: F401  (import registers every mapper)

        Base.metadata.create_all(self.engine)

    def drop_all(self) -> None:
        Base.metadata.drop_all(self.engine)

    # [Funcional] session() es un generador con @contextmanager: cede la sesión
    # y garantiza commit/rollback limpiamente, un patrón funcional de manejo de
    # recursos dentro de una clase POO.
    @contextmanager
    def session(self) -> Iterator[Session]:
        session = self._session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def new_session(self) -> Session:
        return self._session_factory()
