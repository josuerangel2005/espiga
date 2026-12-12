"""Idempotent sample data seeding, with an optional deterministic demo history."""

from __future__ import annotations

import argparse
import os
import random
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select

from config import Config
from app.domain import (
    Categoria,
    CierreCaja,
    DetalleVenta,
    EstadoVenta,
    MetodoPago,
    MovimientoInventario,
    Producto,
    TipoMovimiento,
    Usuario,
    Venta,
)
from app.infrastructure.database import Database
from app.services import (
    AlmacenamientoLocal,
    ResumenMigracion,
    crear_almacenamiento,
    migrar_imagenes_productos,
)

_DEFAULT_ADMIN_EMAIL = "admin@example.com"
_DEMO_ADMIN = ("María López", "maria@example.com")
_DEMO_DAYS = 90
_DEMO_SEED = 2026
_BILLS = (1000, 2000, 5000, 10000, 20000, 50000, 100000)
_ANNUL_REASONS = (
    "Cliente desistió de la compra",
    "Error de cobro en caja",
    "Producto en mal estado",
)

# (name, price, image slug). Base catalog is unchanged in size (3 per category).
_BASE_PRODUCTS: dict[str, list[tuple[str, str, str]]] = {
    "pan": [
        ("Pan campesino", "6000", "pan-campesino"),
        ("Baguette", "4500", "baguette-artesanal"),
        ("Pan integral", "5500", "pan-integral"),
    ],
    "pasteles": [
        ("Pastel de chocolate", "20000", "pastel-chocolate"),
        ("Tarta de limón", "18000", "tarta-limon"),
        ("Milhoja", "7000", "milhoja"),
    ],
    "galletas": [
        ("Galleta de avena", "2500", "galleta-avena"),
        ("Galleta de chocolate", "3000", "galleta-chocolate"),
        ("Polvorosa", "2000", "polvorosa"),
    ],
    "bebidas": [
        ("Café", "3500", "cafe-taza"),
        ("Chocolate caliente", "4500", "chocolate-caliente"),
        ("Jugo de naranja", "5000", "jugo-naranja"),
    ],
}

# Extra products only created in demo mode (2 per category, 20 total).
_DEMO_PRODUCTS: dict[str, list[tuple[str, str, str]]] = {
    "pan": [
        ("Pan de masa madre", "7500", "pan-masa-madre"),
        ("Pan de queso", "4000", "pan-de-queso"),
    ],
    "pasteles": [
        ("Cheesecake de fresa", "22000", "cheesecake-fresa"),
        ("Torta de zanahoria", "19000", "torta-zanahoria"),
    ],
    "galletas": [
        ("Galleta de macadamia", "3500", "galleta-macadamia"),
        ("Alfajor", "3000", "alfajor"),
    ],
    "bebidas": [
        ("Capuchino", "5000", "capuchino"),
        ("Té de frutas", "3000", "te-frutas"),
    ],
}

# Relative popularity weights: the first five slugs are the clear best sellers.
_WEIGHTS = {
    "pan-campesino": 14,
    "cafe-taza": 13,
    "galleta-avena": 12,
    "pastel-chocolate": 11,
    "pan-de-queso": 10,
    "pan-integral": 4,
    "baguette-artesanal": 4,
    "tarta-limon": 4,
    "galleta-chocolate": 4,
    "jugo-naranja": 4,
    "chocolate-caliente": 4,
    "milhoja": 2,
    "polvorosa": 2,
    "cheesecake-fresa": 2,
    "torta-zanahoria": 2,
    "pan-masa-madre": 2,
    "galleta-macadamia": 2,
    "alfajor": 2,
    "capuchino": 2,
    "te-frutas": 2,
}

# Products whose stock is deliberately drained so the low-stock panel is populated.
_LOW_STOCK_SLUGS = {"pan-campesino", "galleta-avena", "cafe-taza"}


# [POO] Punto de entrada imperativo que compone Database y las entidades ORM
# (Usuario, Producto, Venta...). El flujo es procedimental, pero reutiliza la
# sesión y los modelos orientados a objetos en lugar de escribir SQL suelto.
def seed(
    config: Config | None = None,
    database: Database | None = None,
    *,
    demo: bool = False,
    now: datetime | None = None,
) -> Database:
    config = config or Config.from_env()
    database = database or Database(config.database_url)
    database.create_all()
    with database.session() as session:
        admin = _ensure_admin(session, config)
        window_start = None
        if demo:
            now_local = _local_now(now)
            start_day = now_local.date() - timedelta(days=_DEMO_DAYS - 1)
            window_start = _to_utc_naive(
                datetime(
                    start_day.year,
                    start_day.month,
                    start_day.day,
                    0,
                    0,
                    tzinfo=now_local.tzinfo,
                )
            )
        entries = _seed_catalog(
            session, admin, demo=demo, initial_fecha=window_start
        )
        if demo:
            _seed_demo(session, config, admin, entries, now)
        almacen = crear_almacenamiento(config)
        if not isinstance(almacen, AlmacenamientoLocal):
            resumen = migrar_imagenes_productos(
                session, config, almacenamiento=almacen
            )
            print(_texto_resumen(resumen))
    return database


def _texto_resumen(resumen: ResumenMigracion) -> str:
    partes = [
        f"Imágenes subidas: {resumen.subidas}.",
        f"Omitidas: {resumen.omitidas}.",
    ]
    if resumen.errores:
        partes.append("Errores: " + "; ".join(resumen.errores))
    if resumen.mensaje:
        partes.append(resumen.mensaje)
    return " ".join(partes)


def subir_imagenes(
    config: Config | None = None, database: Database | None = None
) -> ResumenMigracion:
    """Upload existing local product images and store their remote URLs."""
    config = config or Config.from_env()
    database = database or Database(config.database_url)
    database.create_all()
    with database.session() as session:
        almacen = crear_almacenamiento(config)
        resumen = migrar_imagenes_productos(
            session, config, almacenamiento=almacen
        )
    print(_texto_resumen(resumen))
    return resumen


def _ensure_admin(session, config: Config) -> Usuario:
    admin_email = os.getenv("ADMIN_EMAIL", _DEFAULT_ADMIN_EMAIL)
    admin = session.scalar(select(Usuario).filter_by(correo=admin_email))
    if admin is None:
        password = _resolve_password(config)
        admin = Usuario(nombre="Administrador", correo=admin_email)
        admin.set_password(password)
        session.add(admin)
        session.flush()
    elif not admin.es_admin():
        raise RuntimeError("The seed administrator email belongs to a non-admin user.")
    return admin


def _ensure_demo_admin(session, config: Config) -> Usuario:
    nombre, correo = _DEMO_ADMIN
    usuario = session.scalar(select(Usuario).filter_by(correo=correo))
    if usuario is None:
        usuario = Usuario(nombre=nombre, correo=correo)
        usuario.set_password(_resolve_password(config))
        session.add(usuario)
        session.flush()
    return usuario


def _resolve_password(config: Config) -> str:
    password = os.getenv("ADMIN_PASSWORD")
    if password is None and config.allow_dev_seed_password:
        password = "admin123"
    if not password:
        raise RuntimeError("ADMIN_PASSWORD must be set outside local development.")
    return password


def _seed_catalog(
    session,
    admin: Usuario,
    *,
    demo: bool,
    initial_fecha: datetime | None,
) -> list[tuple[Producto, str, int]]:
    specs: dict[str, list[tuple[str, str, str]]] = {
        name: list(items) for name, items in _BASE_PRODUCTS.items()
    }
    if demo:
        for name, items in _DEMO_PRODUCTS.items():
            specs.setdefault(name, []).extend(items)

    entries: list[tuple[Producto, str, int]] = []
    for name, items in specs.items():
        category = session.scalar(select(Categoria).filter_by(nombre=name))
        if category is None:
            category = Categoria(nombre=name)
            session.add(category)
            session.flush()
        for nombre, precio, slug in items:
            producto = session.scalar(
                select(Producto).filter_by(nombre=nombre, categoria_id=category.id)
            )
            if producto is None:
                producto = Producto(
                    nombre=nombre,
                    precio=Decimal(precio),
                    stock=20,
                    categoria=category,
                    imagen=f"img/productos/{slug}.webp",
                )
                session.add(producto)
                session.flush()
                movimiento = MovimientoInventario(
                    producto=producto,
                    usuario=admin,
                    tipo=TipoMovimiento.ENTRADA,
                    cantidad=20,
                    stock_resultante=20,
                    motivo="Stock inicial",
                )
                if initial_fecha is not None:
                    movimiento.fecha = initial_fecha
                session.add(movimiento)
            entries.append((producto, slug, _WEIGHTS[slug]))
    return entries


def _local_now(now: datetime | None) -> datetime:
    if now is None:
        return datetime.now().astimezone()
    if now.tzinfo is None:
        return now.astimezone()
    return now.astimezone()


# [Funcional] Conversión pura de zona horaria a UTC "naive": no modifica el
# valor recibido, siempre devuelve uno nuevo y no depende de estado externo.
def _to_utc_naive(value: datetime) -> datetime:
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def _seed_demo(
    session,
    config: Config,
    admin: Usuario,
    entries: list[tuple[Producto, str, int]],
    now: datetime | None,
) -> None:
    existing = session.scalar(select(Venta.id).limit(1))
    if existing is not None:
        print("Demo data already present; skipping sales history.")
        return

    now_local = _local_now(now)
    tz = now_local.tzinfo
    maria = _ensure_demo_admin(session, config)
    sellers = (admin.id, maria.id)
    rng = random.Random(_DEMO_SEED)

    today = now_local.date()
    start_day = today - timedelta(days=_DEMO_DAYS - 1)
    weights = [weight for _, _, weight in entries]

    sales: list[dict] = []
    day_units: dict[int, dict[int, int]] = defaultdict(lambda: defaultdict(int))
    lines_by_day: dict[tuple[int, int], list[dict]] = defaultdict(list)

    for offset in range(_DEMO_DAYS):
        day = start_day + timedelta(days=offset)
        is_today = day == today
        weekend = day.weekday() >= 5
        open_dt = datetime(day.year, day.month, day.day, 7, 0, tzinfo=tz)
        close_dt = datetime(day.year, day.month, day.day, 20, 0, tzinfo=tz)
        full_span = (close_dt - open_dt).total_seconds()
        if is_today:
            close_dt = min(close_dt, now_local)
        span = (close_dt - open_dt).total_seconds()
        if span <= 0:
            continue

        cantidad = rng.randint(25, 40) if weekend else rng.randint(15, 24)
        if is_today:
            cantidad = max(1, round(cantidad * span / full_span))
            if now_local.hour >= 8:
                cantidad = max(cantidad, 5)

        momentos = sorted(
            open_dt + timedelta(seconds=rng.random() * span) for _ in range(cantidad)
        )
        for momento in momentos:
            annulled = rng.random() < 0.03
            annul_time = None
            motivo = None
            if annulled:
                extra = timedelta(minutes=rng.randint(5, 120))
                annul_time = min(momento + extra, now_local)
                motivo = rng.choice(_ANNUL_REASONS)

            lineas = _pick_products(rng, entries, weights)
            sale_lines = []
            total = Decimal("0.00")
            for producto, _slug, _weight in lineas:
                qty = rng.choices((1, 2, 3), weights=(0.7, 0.25, 0.05))[0]
                precio = producto.precio
                total += precio * qty
                sale_lines.append((producto.id, qty, precio))
                day_units[offset][producto.id] += qty
                lines_by_day[(offset, producto.id)].append(
                    {
                        "time": momento,
                        "qty": qty,
                        "annulled": annulled,
                        "annul_time": annul_time,
                    }
                )

            total = total.quantize(Decimal("0.01"))
            recibido = _recibir(total)
            sales.append(
                {
                    "time": momento,
                    "offset": offset,
                    "seller": rng.choice(sellers),
                    "lines": sale_lines,
                    "total": total,
                    "recibido": recibido,
                    "cambio": recibido - total,
                    "annulled": annulled,
                    "annul_time": annul_time,
                    "motivo": motivo,
                }
            )

    _seed_demo_movements(session, entries, start_day, tz, day_units, lines_by_day)
    _seed_demo_sales(session, sales)
    _seed_demo_closings(session, rng, admin, sales, start_day, today, tz)


def _pick_products(rng, entries, weights) -> list[tuple[Producto, str, int]]:
    cantidad = rng.randint(1, 4)
    elegidos: list[tuple[Producto, str, int]] = []
    usados: set[int] = set()
    for _ in range(cantidad):
        for _ in range(30):
            entry = rng.choices(entries, weights=weights, k=1)[0]
            if entry[0].id not in usados:
                usados.add(entry[0].id)
                elegidos.append(entry)
                break
    return elegidos


# [Funcional] Cálculo puro del efectivo a recibir: solo transforma un Decimal
# usando una tabla de billetes, sin tocar base de datos ni interfaz.
def _recibir(total: Decimal) -> Decimal:
    if total <= 0:
        return Decimal("0.00")
    for bill in _BILLS:
        if Decimal(bill) >= total:
            return Decimal(bill)
    step = Decimal("10000")
    return (total / step).to_integral_value(rounding="ROUND_CEILING") * step


def _seed_demo_movements(session, entries, start_day, tz, day_units, lines_by_day):
    for producto, slug, _weight in entries:
        pid = producto.id
        refill = 0 if slug in _LOW_STOCK_SLUGS else 20

        # Build every event for this product, then apply them in chronological
        # order so the stock_resultante chain stays monotonic by (fecha, id).
        events: list[tuple] = []
        sequence = 0
        for offset in range(_DEMO_DAYS):
            day = start_day + timedelta(days=offset)
            events.append(
                (
                    _to_utc_naive(
                        datetime(day.year, day.month, day.day, 6, 0, tzinfo=tz)
                    ),
                    sequence,
                    "prod",
                    day_units[offset].get(pid, 0),
                    offset,
                )
            )
            sequence += 1
            for linea in lines_by_day[(offset, pid)]:
                events.append(
                    (
                        _to_utc_naive(linea["time"]),
                        sequence,
                        "venta",
                        linea["qty"],
                        None,
                    )
                )
                sequence += 1
                if linea.get("annulled"):
                    events.append(
                        (
                            _to_utc_naive(linea["annul_time"]),
                            sequence,
                            "anulacion",
                            linea["qty"],
                            None,
                        )
                    )
                    sequence += 1

        stock = 20
        for fecha, _seq, kind, cantidad, offset in sorted(events, key=lambda e: (e[0], e[1])):
            if kind == "prod":
                production = max(0, cantidad + refill - stock)
                if production:
                    stock += production
                    session.add(
                        MovimientoInventario(
                            producto=producto,
                            tipo=TipoMovimiento.ENTRADA,
                            cantidad=production,
                            stock_resultante=stock,
                            motivo="Producción" if offset % 2 == 0 else "Compra",
                            fecha=fecha,
                        )
                    )
                continue
            if kind == "venta":
                stock -= cantidad
                session.add(
                    MovimientoInventario(
                        producto=producto,
                        tipo=TipoMovimiento.VENTA,
                        cantidad=-cantidad,
                        stock_resultante=stock,
                        motivo="Venta en caja",
                        fecha=fecha,
                    )
                )
            else:
                stock += cantidad
                session.add(
                    MovimientoInventario(
                        producto=producto,
                        tipo=TipoMovimiento.ANULACION,
                        cantidad=cantidad,
                        stock_resultante=stock,
                        motivo="Anulación de venta",
                        fecha=fecha,
                    )
                )
        producto.stock = stock


def _seed_demo_sales(session, sales: list[dict]) -> None:
    for data in sales:
        venta = Venta(
            usuario_id=data["seller"],
            fecha=_to_utc_naive(data["time"]),
            metodo_pago=MetodoPago.EFECTIVO,
            monto_recibido=data["recibido"],
        )
        for producto_id, cantidad, precio in data["lines"]:
            venta.detalles.append(
                DetalleVenta(
                    producto_id=producto_id,
                    cantidad=cantidad,
                    precio_unitario=precio,
                )
            )
        venta.calcular_total()
        venta.calcular_cambio()
        if data["annulled"]:
            venta.estado = EstadoVenta.ANULADA
            venta.fecha_anulacion = _to_utc_naive(data["annul_time"])
            venta.motivo_anulacion = data["motivo"]
        session.add(venta)


def _seed_demo_closings(session, rng, admin, sales, start_day, today, tz):
    fondo = Decimal("50000.00")
    prev_cierre_local = None
    for offset in range(_DEMO_DAYS - 1):
        day = start_day + timedelta(days=offset)
        cierre_local = datetime(day.year, day.month, day.day, 20, 30, tzinfo=tz)
        ventas_efectivo = Decimal("0.00")
        numero_ventas = 0
        for data in sales:
            if data["annulled"]:
                continue
            cuando = data["time"]
            if prev_cierre_local is not None and cuando <= prev_cierre_local:
                continue
            if cuando > cierre_local:
                continue
            ventas_efectivo += data["total"]
            numero_ventas += 1
        esperado = fondo + ventas_efectivo
        ajuste = Decimal(rng.choice((0, 0, 0, 50, 50, -50, -100, 100, -200, 200)))
        contado = esperado + ajuste
        session.add(
            CierreCaja(
                usuario_id=admin.id,
                fecha_apertura=(
                    _to_utc_naive(prev_cierre_local)
                    if prev_cierre_local is not None
                    else None
                ),
                fecha_cierre=_to_utc_naive(cierre_local),
                fondo_inicial=fondo,
                ventas_efectivo=ventas_efectivo,
                numero_ventas=numero_ventas,
                efectivo_esperado=esperado,
                efectivo_contado=contado,
                diferencia=contado - esperado,
                notas="Cierre de caja",
            )
        )
        prev_cierre_local = cierre_local


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed Espiga sample data.")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Also seed a deterministic 90-day demo history.",
    )
    parser.add_argument(
        "--subir-imagenes",
        action="store_true",
        help="Only upload existing local product images to Cloudinary.",
    )
    args = parser.parse_args()
    if args.subir_imagenes:
        subir_imagenes()
    else:
        seed(demo=args.demo)
