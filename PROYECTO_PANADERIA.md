# Proyecto Panadería Espiga

Aplicación de escritorio interna para inventario y caja de una panadería. Reemplaza la antigua tienda web y el registro de clientes por una herramienta de operación diaria en una sola máquina.

## Alcance

- Uso exclusivo del administrador; no hay clientes, registro público ni pedidos en línea.
- Inventario de productos y categorías.
- Punto de venta interno con cobro en efectivo y cálculo de cambio.
- Historial de ventas, anulaciones y movimientos de inventario.
- Reportes, panel de indicadores y exportación CSV.
- SQLite local; sin servidor web, servicios externos, correo, SMS ni APIs de mensajería.

## Actores

| Actor | Funciones |
| --- | --- |
| Administrador | Inicia sesión, opera la caja, consulta ventas, ajusta inventario, gestiona productos/categorías, exporta reportes y cambia su contraseña. |

## Requisitos funcionales

### Autenticación

- **RF-01** Inicio de sesión con correo y contraseña.
- **RF-02** Solo usuarios administradores pueden acceder.
- **RF-03** Actualización de nombre y teléfono.
- **RF-04** Cambio de contraseña con verificación de la actual.

### Caja

- **RF-05** Buscar productos por nombre y categoría.
- **RF-06** Agregar productos a la venta actual con cantidades validadas.
- **RF-07** Calcular total, monto recibido y cambio.
- **RF-08** Registrar la venta en efectivo de forma atómica.
- **RF-09** Descontar stock y registrar un movimiento de venta.
- **RF-10** Mostrar recibo de la venta confirmada.

### Ventas

- **RF-11** Listar ventas con filtro por estado.
- **RF-12** Ver detalle: vendedor, fecha, método de pago, líneas, total, monto recibido y cambio.
- **RF-13** Anular una venta con motivo.
- **RF-14** Restaurar stock y registrar movimiento de anulación.
- **RF-15** Impedir la doble anulación.

### Inventario

- **RF-16** Ajustar stock manualmente con motivo.
- **RF-17** Registrar movimiento de ajuste con cantidad firmada y stock resultante.
- **RF-18** Consultar movimientos por producto o globales.
- **RF-19** Mostrar productos con bajo inventario.

### Productos y categorías

- **RF-20** Crear, editar, activar/desactivar y eliminar productos.
- **RF-21** Validar precio, stock, categoría e imagen.
- **RF-22** Registrar entrada de stock al crear un producto y ajuste al editar su stock.
- **RF-23** Desactivar productos con ventas en lugar de borrarlos.
- **RF-24** Crear, renombrar y eliminar categorías sin productos asociados.

### Reportes

- **RF-25** Ventas por día, semana y mes.
- **RF-26** Total vendido y número de ventas.
- **RF-27** Comparación por método de pago.
- **RF-28** Productos más vendidos.
- **RF-29** Exportación CSV con protección contra inyección de fórmulas.

## Modelo de datos

- `usuarios`: administrador, credenciales y datos de contacto.
- `categorias`: nombre único.
- `productos`: nombre, descripción, ingredientes, precio, stock, imagen, disponibilidad y categoría.
- `ventas`: vendedor, fecha, método de pago, total, monto recibido, cambio, estado y datos de anulación.
- `detalle_venta`: producto, cantidad, precio unitario y subtotal.
- `movimientos_inventario`: producto, usuario, tipo, cantidad firmada, stock resultante, motivo y fecha.

## Arquitectura

```
app/
  domain/           Entidades y reglas puras
  services/         Casos de uso, DTOs y validadores
  infrastructure/   SQLAlchemy, sesiones y esquema
  ui/               Shell, tema híbrido, widgets y pantallas
config.py           Configuración por entorno
seed.py             Siembra idempotente
main.py             Punto de entrada
tests/              Pruebas de dominio y servicios
```

- **POO** para entidades, servicios y pantallas.
- **Programación funcional** para DTOs inmutables, validación y formato.
- La UI abre sesiones cortas y consume servicios; no accede al ORM directamente.
- La interfaz usa Tkinter como base, CustomTkinter para superficies redondeadas y ttkbootstrap para el tema ttk y las tablas.

## Reglas de negocio

- El efectivo recibido debe cubrir el total; el cambio se calcula automáticamente.
- Las ventas validan stock de forma atómica antes de descontar.
- Una venta anulada restaura el stock y no vuelve a anularse.
- Todo cambio de stock genera un movimiento de inventario.
- Los precios se toman de la base de datos, nunca de la interfaz.
- El método de pago es `EFECTIVO`; el enum permite agregar otros métodos en el futuro.

## Fuera de alcance

- Tienda web, registro de clientes, carrito público y checkout en línea.
- Pagos con tarjeta o transferencia.
- WhatsApp, correo, SMS o integraciones externas.
- Multiusuario, servidor remoto o sincronización en la nube.

## Verificación

```bash
PYTHONPATH=. python -m pytest -q
python main.py
```
