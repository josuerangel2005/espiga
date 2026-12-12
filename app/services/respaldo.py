"""Database backup and restore for the local SQLite database."""

from __future__ import annotations

import os
import sqlite3
import time
from datetime import datetime
from pathlib import Path

from app.domain import DomainError
from app.infrastructure.database import Base, Database
from config import BASE_DIR

NOMBRE_RESPALDO = "panaderia-{marca}.db"
SUFIJO_SEGURIDAD = "-antes-de-restaurar"
# Seconds to wait for SQLite locks. Also used as the deadline for a single
# backup copy so a busy destination cannot make ``backup()`` spin forever.
LIMITE_COPIA = 5.0


# [POO] Servicio con la base de datos inyectada que encapsula los detalles del
# respaldo/restauración de SQLite tras métodos públicos (crear, restaurar).
class ServicioRespaldo:
    """Creates and restores consistent copies of the live SQLite database."""

    def __init__(self, database: Database, *, backups_dir: Path | None = None) -> None:
        self.database = database
        self.backups_dir = Path(backups_dir) if backups_dir is not None else BASE_DIR / "respaldos"

    def crear(self, destino: str | Path | None = None) -> Path:
        """Write a consistent copy of the live database to ``destino``."""
        origen = self._ruta_archivo()
        if not origen.exists():
            raise DomainError("La base de datos no existe.")
        ruta = Path(destino) if destino is not None else self.backups_dir / self._nombre(NOMBRE_RESPALDO)
        if self._es_mismo_archivo(ruta, origen):
            raise DomainError("El archivo seleccionado es la base de datos actual.")
        self._copiar(origen, ruta)
        return ruta

    def restaurar(self, origen: str | Path) -> Path:
        """Validate ``origen`` and replace the live database with it.

        The current database is backed up into the backups folder before the
        replacement, and the engine pool is disposed afterwards so new sessions
        reconnect to the restored file.
        """
        archivo_vivo = self._ruta_archivo()
        origen = Path(origen).resolve()
        if self._es_mismo_archivo(origen, archivo_vivo):
            raise DomainError("El archivo seleccionado es la base de datos actual.")
        self._validar(origen)
        # Fail fast (before writing anything) when the live database is locked
        # by an open write transaction; otherwise the copy would spin.
        self._asegurar_escritura(archivo_vivo)
        seguridad = self._nombre_seguridad()
        self._copiar(archivo_vivo, seguridad)
        self._copiar(origen, archivo_vivo)
        self.database.engine.dispose()
        return seguridad

    def _ruta_archivo(self) -> Path:
        url = self.database.engine.url
        if url.get_backend_name() != "sqlite":
            raise DomainError(
                "El respaldo solo está disponible para bases de datos SQLite locales."
            )
        archivo = url.database
        if not archivo or archivo == ":memory:":
            raise DomainError(
                "El respaldo no está disponible para una base de datos en memoria."
            )
        return Path(archivo)

    def _nombre(self, plantilla: str) -> Path:
        marca = datetime.now().strftime("%Y%m%d-%H%M%S")
        return Path(plantilla.format(marca=marca))

    def _nombre_seguridad(self) -> Path:
        """Return a safety-backup path that does not exist yet."""
        base = self.backups_dir / self._nombre("panaderia-{marca}" + SUFIJO_SEGURIDAD + ".db")
        if not base.exists():
            return base
        contador = 2
        while True:
            candidato = base.with_name(f"{base.stem}-{contador}{base.suffix}")
            if not candidato.exists():
                return candidato
            contador += 1

    def _es_mismo_archivo(self, uno: Path, otro: Path) -> bool:
        """True when both paths point at the same file on disk."""
        try:
            if uno.exists() and otro.exists() and os.path.samefile(uno, otro):
                return True
        except OSError:
            pass
        try:
            return uno.resolve() == otro.resolve()
        except OSError:
            return False

    def _asegurar_escritura(self, ruta: Path) -> None:
        """Raise ``DomainError`` when ``ruta`` is locked by another writer."""
        try:
            conn = sqlite3.connect(str(ruta), timeout=LIMITE_COPIA)
            try:
                conn.execute("BEGIN IMMEDIATE")
                conn.rollback()
            finally:
                conn.close()
        except sqlite3.Error as error:
            raise DomainError(
                "No se pudo acceder a la base de datos: hay otra operación en curso. "
                "Inténtalo de nuevo."
            ) from error

    def _copiar(self, origen: Path, destino: Path) -> None:
        destino.parent.mkdir(parents=True, exist_ok=True)
        ultimo_avance = time.monotonic()

        # [Funcional] _vigilar es una función de callback (closure) que SQLite
        # invoca como progreso; el patrón de callback es de estilo funcional.
        def _vigilar(status, _restante, _total):
            nonlocal ultimo_avance
            ahora = time.monotonic()
            if status == sqlite3.SQLITE_OK:
                ultimo_avance = ahora
            elif ahora - ultimo_avance > LIMITE_COPIA:
                # backup() retries SQLITE_BUSY forever; abort on a stalled copy.
                raise DomainError(
                    "No se pudo copiar la base de datos: hay otra operación en curso. "
                    "Inténtalo de nuevo."
                )
            return 0

        try:
            origen_conn = sqlite3.connect(str(origen), timeout=LIMITE_COPIA)
            try:
                destino_conn = sqlite3.connect(str(destino), timeout=LIMITE_COPIA)
                try:
                    origen_conn.backup(destino_conn, progress=_vigilar)
                finally:
                    destino_conn.close()
            finally:
                origen_conn.close()
        except sqlite3.Error as error:
            raise DomainError(
                "No se pudo copiar la base de datos. Inténtalo de nuevo."
            ) from error

    def _validar(self, ruta: Path) -> None:
        ruta = ruta.resolve()
        if not ruta.exists() or not ruta.is_file():
            raise DomainError("El archivo de respaldo no existe.")
        try:
            conn = sqlite3.connect(f"{ruta.as_uri()}?mode=ro", uri=True, timeout=LIMITE_COPIA)
        except sqlite3.Error as error:
            raise DomainError("El archivo no es un respaldo válido.") from error
        try:
            try:
                integridad = conn.execute("PRAGMA integrity_check").fetchone()
            except sqlite3.DatabaseError as error:
                raise DomainError(
                    "El archivo no es una base de datos SQLite válida."
                ) from error
            if not integridad or integridad[0] != "ok":
                raise DomainError(
                    "El respaldo está dañado: falló la verificación de integridad."
                )
            tablas = {
                fila[0]
                for fila in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            faltantes = set(Base.metadata.tables) - tablas
            if faltantes:
                raise DomainError(
                    "El respaldo no contiene las tablas de la aplicación."
                )
        except sqlite3.DatabaseError as error:
            raise DomainError(
                "El archivo no es una base de datos SQLite válida."
            ) from error
        finally:
            conn.close()
