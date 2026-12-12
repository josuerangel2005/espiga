"""Espiga desktop application entry point."""

# Resumen de diseño: el dominio, los servicios y la interfaz se apoyan sobre
# todo en programación orientada a objetos (entidades ORM, clases de servicio
# con dependencias inyectadas y widgets que heredan de Tk). El estilo funcional
# aparece en funciones puras de validación, formato y geometría, en dataclasses
# inmutables y en el uso de comprensiones y lambdas. Las etiquetas [POO] y
# [Funcional] son buscables y marcan dónde se aplicó cada enfoque y por qué.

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
