"""Espiga desktop application entry point."""

from app.ui.app import App
from config import Config
from seed import seed


def main() -> None:
    config = Config.from_env()
    database = seed(config)
    app = App(config, database)
    app.mainloop()


if __name__ == "__main__":
    main()
