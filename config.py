import logging
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
DEFAULT_DATABASE_PATH = BASE_DIR / "panaderia.db"


def _database_url(raw: str | None) -> str:
    """Normalize the configured database URL into an absolute SQLite path."""
    raw = (raw or "").strip()
    if not raw:
        return f"sqlite:///{DEFAULT_DATABASE_PATH.as_posix()}"
    if raw in {"sqlite://", "sqlite:///:memory:"}:
        return raw
    if raw.startswith("sqlite:///") and not raw.startswith("sqlite:////"):
        candidate = Path(raw.removeprefix("sqlite:///"))
        if not candidate.is_absolute():
            candidate = (BASE_DIR / candidate).resolve()
        return f"sqlite:///{candidate.as_posix()}"
    return raw


@dataclass(frozen=True, slots=True)
class Config:
    database_url: str
    direccion: str = ""
    horario: str = ""
    uploads_dir: Path = field(default_factory=lambda: ASSETS_DIR / "img/productos/uploads")
    allow_dev_seed_password: bool = True
    backups_dir: Path = field(default_factory=lambda: BASE_DIR / "respaldos")

    @classmethod
    def from_env(cls, *, testing: bool = False) -> "Config":
        load_dotenv()
        if testing:
            return cls(
                database_url="sqlite:///:memory:",
                uploads_dir=ASSETS_DIR / "img/productos/uploads",
                allow_dev_seed_password=True,
            )
        return cls(
            database_url=_database_url(
                os.getenv("SQLALCHEMY_DATABASE_URI") or os.getenv("DATABASE_URL")
            ),
            direccion=os.getenv("PANADERIA_DIRECCION", ""),
            horario=os.getenv("PANADERIA_HORARIO", ""),
            uploads_dir=ASSETS_DIR / "img/productos/uploads",
            allow_dev_seed_password=os.getenv("ALLOW_DEV_SEED_PASSWORD", "1") == "1",
        )
