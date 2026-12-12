# Espiga · Panadería artesanal

Aplicación de escritorio interna para gestionar el inventario y la caja de una panadería. Está construida en Python con **Tkinter + CustomTkinter + ttkbootstrap**, **SQLAlchemy 2** y SQLite.

El acceso es exclusivo para administración. No hay catálogo público, registro de clientes ni tienda web.

## Requisitos

- Python 3.11 o superior (probado con 3.14).
- Tkinter disponible en el sistema (`python -m tkinter` debe abrir una ventana).
- Linux, macOS o Windows con entorno gráfico.

## Puesta en marcha

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python main.py
```

La primera ejecución crea `panaderia.db` y siembra categorías, productos y un administrador de desarrollo:

- Correo: `admin@example.com`
- Contraseña: `admin123`

Define `ADMIN_PASSWORD` antes de sembrar para usar otra contraseña. El valor por defecto solo se aplica cuando `ALLOW_DEV_SEED_PASSWORD=1`.

## Datos de demostración

Para explorar la aplicación con información realista (catálogo ampliado, 90 días de ventas, movimientos de inventario y cierres de caja) usa el modo demo:

```bash
python seed.py --demo
```

El modo demo siembra primero el catálogo base y luego agrega la historia. Se recomienda ejecutarlo sobre una base nueva o sobre un respaldo, porque escribe muchas ventas y cierres de caja. Es idempotente: si ya existen ventas, no vuelve a crear nada.

```bash
# Base de datos nueva solo para la demo
DATABASE_URL=sqlite:///demo.db python seed.py --demo
```

Los productos usan fotografías reales de Wikimedia Commons. Las atribuciones y licencias están en [`assets/img/productos/CREDITS.md`](assets/img/productos/CREDITS.md).

### Imágenes de productos en Cloudinary

Con Cloudinary configurado, la siembra sube las imágenes locales del catálogo y guarda la URL segura en `Producto.imagen`. Para subir las imágenes de una base que ya existe, sin volver a sembrar:

```bash
python seed.py --subir-imagenes
```

La migración es idempotente: omite los productos que ya tienen una URL y solo sube una vez cada archivo compartido. También se ejecuta automáticamente al final de `python seed.py` (con o sin `--demo`) cuando Cloudinary está configurado. Si el almacenamiento es local, no sube nada y lo indica. Las miniaturas de las URL se descargan una sola vez a `assets/img/productos/uploads/cache/`.

## Funcionalidades

### Panel

- Ventas del día, semana y mes.
- Total vendido y número de ventas.
- Productos más vendidos y métodos de pago.
- Bajo inventario y últimas ventas.
- Exportación de reportes a CSV por periodo.

### Caja

- Búsqueda de productos por nombre y categoría.
- Venta actual con cantidades, subtotal y total.
- Cobro en efectivo con cálculo de cambio.
- Movimientos de inventario generados automáticamente al vender.
- Recibo de la venta confirmada.

### Ventas

- Historial de ventas con filtro por estado.
- Detalle de cada venta con vendedor, líneas, total y cambio.
- Anulación con motivo; restaura el stock y registra el movimiento de anulación.

### Inventario

- Ajuste manual de stock con motivo.
- Historial de movimientos: entradas, ajustes, ventas y anulaciones.
- Alertas de bajo inventario.

### Productos y categorías

- CRUD de productos con carga y validación de imágenes.
- Control de disponibilidad para venta.
- Gestión de categorías con protección de integridad.

### Cuenta

- Datos del administrador.
- Cambio de contraseña.

## Arquitectura

```
app/
  domain/           Modelos SQLAlchemy y reglas puras (Carrito, ventas, inventario)
  services/         Casos de uso, DTOs inmutables y validadores funcionales
    └── *.py        auth, catálogo, carrito, ventas, inventario, reportes, admin…
  infrastructure/   Motor SQLAlchemy, sesiones y creación del esquema
  ui/               Shell Tkinter híbrido, tema, widgets, gráficas y pantallas
assets/img/         Imágenes de productos y recursos visuales
config.py           Configuración desde variables de entorno
seed.py             Siembra idempotente de datos de ejemplo
main.py             Punto de entrada de la aplicación
tests/              Pruebas de dominio y servicios
```

El diseño combina **POO** (entidades, servicios, pantallas) con **programación funcional** (DTOs inmutables, funciones puras de validación y formato, composición de helpers). La UI nunca accede al ORM directamente: las pantallas abren una sesión corta, llaman a un servicio y reciben DTOs listos para pintar.

La capa visual usa un sistema híbrido: **CustomTkinter** para superficies redondeadas, botones, campos y diálogos; **ttkbootstrap** para el tema base y los controles ttk (tablas, scrollbars); y **tk.Canvas** para las gráficas. Incluye tokens de diseño, navegación activa, transiciones suaves, tarjetas KPI, estados vacíos, tooltips y tablas ordenables.

## Modelo de negocio

- `Venta` y `DetalleVenta`: venta en efectivo, total, monto recibido, cambio y estado (`COMPLETADA` / `ANULADA`).
- `MovimientoInventario`: entradas, ajustes, ventas y anulaciones con cantidad firmada y stock resultante.
- `MetodoPago`: por ahora solo `EFECTIVO`; el enum está preparado para agregar otros métodos.
- Las ventas y anulaciones son atómicas: validan stock y efectivo, actualizan inventario y registran movimientos en una sola transacción.

## Configuración

Variables disponibles en `.env`:

| Variable | Descripción |
| --- | --- |
| `SQLALCHEMY_DATABASE_URI` / `DATABASE_URL` | URL de SQLAlchemy. Por defecto `sqlite:///panaderia.db`. |
| `PANADERIA_DIRECCION` | Dirección mostrada en el pie de página. |
| `PANADERIA_HORARIO` | Horario mostrado en el pie de página. |
| `ADMIN_EMAIL` | Correo del administrador sembrado (por defecto `admin@example.com`). |
| `ADMIN_PASSWORD` | Contraseña del administrador sembrado. |
| `ALLOW_DEV_SEED_PASSWORD` | `1` permite `admin123` cuando no hay `ADMIN_PASSWORD`. |
| `CLOUDINARY_URL` | URL de Cloudinary (`cloudinary://api_key:api_secret@cloud_name`). Al configurarla, las imágenes se suben a Cloudinary. |
| `CLOUDINARY_CLOUD_NAME` / `CLOUDINARY_API_KEY` / `CLOUDINARY_API_SECRET` | Alternativa a `CLOUDINARY_URL` para configurar Cloudinary por partes. |
| `CLOUDINARY_FOLDER` | Carpeta base en Cloudinary (por defecto `espiga`). |

## Pruebas

```bash
PYTHONPATH=. python -m pytest -q
```

Las pruebas cubren dominio, autenticación, ventas, inventario, productos, categorías, reportes, exportación, configuración y siembra. No requieren servidor gráfico.
