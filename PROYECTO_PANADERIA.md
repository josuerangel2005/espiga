# Proyecto Panadería — Contexto y Alcance

> Aplicación web para una panadería: catálogo público, registro de clientes, carrito de compras con opción de pedido por WhatsApp y panel de administración para el gerente.

---

## 1. Resumen

| Ítem | Detalle |
|---|---|
| **Tipo** | Aplicación web (cliente-servidor) |
| **Lenguaje backend** | Python, con **Programación Orientada a Objetos (POO)** |
| **Frontend** | HTML + CSS + JavaScript |
| **Usuarios** | Visitante, Cliente registrado, Administrador (gerente) |
| **Objetivo** | Digitalizar la venta de productos de una panadería y darle al gerente visibilidad sobre ventas y popularidad de productos |

---

## 2. Problema y objetivos

**Problema:** la panadería depende de pedidos manuales (presencial / chat), sin registro de clientes ni estadísticas de ventas.

**Objetivo general:** construir una plataforma web que permita mostrar el catálogo, gestionar clientes y pedidos, y generar métricas de negocio.

**Objetivos específicos**
1. Mostrar el catálogo de productos con imagen, precio, categoría y disponibilidad.
2. Permitir el registro e inicio de sesión de clientes.
3. Permitir agregar productos a un carrito y confirmar la compra.
4. Ofrecer alternativa de enviar el pedido directamente por WhatsApp.
5. Dar al administrador un panel con ventas, productos más vendidos y gestión del catálogo.

---

## 3. Actores y roles

| Rol | Permisos |
|---|---|
| **Visitante** | Ver catálogo, ver detalle de producto, armar carrito, **enviar pedido por WhatsApp (sin registro)**, registrarse, iniciar sesión |
| **Cliente** | Todo lo del visitante + **comprar por la web (checkout)**, ver historial de pedidos, editar perfil |
| **Administrador** | CRUD de productos y categorías, ver todos los pedidos, cambiar estado de pedidos, ver reportes y estadísticas |

> Reglas clave:
> - El catálogo es público.
> - **Compra por la web (checkout) → requiere registro.**
> - **Pedido por WhatsApp → no requiere registro** (el visitante deja nombre y teléfono).
> - **Todo pedido (web o WhatsApp) se guarda en la base de datos.**

---

## 4. Requisitos funcionales

### 4.1 Catálogo (público)
- **RF-01** Listar productos con imagen, nombre, precio y categoría.
- **RF-02** Filtrar por categoría (pan, pasteles, galletas, bebidas, etc.).
- **RF-03** Buscar por nombre.
- **RF-04** Ver detalle de producto (descripción, ingredientes opcional, disponibilidad).

### 4.2 Autenticación y clientes
- **RF-05** Registro de cliente (nombre, correo, teléfono, contraseña).
- **RF-06** Inicio y cierre de sesión.
- **RF-07** Contraseñas almacenadas con hash (nunca en texto plano).
- **RF-08** Ver y editar perfil.

### 4.3 Carrito y compra
- **RF-09** Agregar / quitar productos y modificar cantidades.
- **RF-10** Ver subtotal y total.
- **RF-11** Confirmar pedido (se guarda en base de datos con estado `PENDIENTE`).
- **RF-12** **Enviar pedido por WhatsApp (visitante o cliente):** genera un mensaje prellenado con el detalle del carrito y abre el chat de la panadería (enlace `https://wa.me/<numero>?text=<mensaje>`).
- **RF-12.1** Si quien pide es **visitante**, el sistema solicita nombre y teléfono antes de enviar (datos de contacto del pedido). Si es cliente registrado, se toman de su perfil.
- **RF-12.2** **Antes de abrir WhatsApp, el pedido se guarda en la base de datos** con `metodo = WHATSAPP` y estado `PENDIENTE`; el mensaje incluye el número de pedido para poder rastrearlo.
- **RF-13** Historial de pedidos del cliente (los pedidos de visitantes no tienen historial, pero sí aparecen en el panel admin).

### 4.4 Panel de administración
- **RF-14** CRUD de productos (crear, editar, desactivar, eliminar) y de categorías.
- **RF-15** Listar pedidos (web y WhatsApp, de clientes y visitantes; filtrables por método) y cambiar su estado (`PENDIENTE → EN_PREPARACION → LISTO → ENTREGADO / CANCELADO`).
- **RF-16** Dashboard con: ventas del día / semana / mes, total vendido, número de pedidos y comparación web vs. WhatsApp.
- **RF-17** Ranking de **productos más populares** (por unidades vendidas).
- **RF-18** Listado de clientes registrados.
- **RF-19** (Opcional) Exportar reportes a CSV.

---

## 5. Requisitos no funcionales

- **Seguridad:** hash de contraseñas, control de acceso por rol, validación de entradas (prevenir inyección SQL / XSS).
- **Usabilidad:** diseño responsive (se usará mucho desde celular).
- **Rendimiento:** carga del catálogo en pocos segundos.
- **Mantenibilidad:** código modular siguiendo POO, separación en capas.
- **Portabilidad:** funcionar en los navegadores modernos (Chrome, Firefox, Edge, Safari).

---

## 6. Diseño orientado a objetos

### 6.1 Clases principales

```
Usuario (abstracta)
├── Cliente
└── Administrador

Categoria
Producto
Carrito
ItemCarrito
Pedido
DetallePedido
GeneradorReportes
ServicioWhatsApp
```

### 6.2 Responsabilidades

| Clase | Atributos clave | Métodos clave |
|---|---|---|
| **Usuario** | id, nombre, correo, telefono, password_hash, rol | `registrar()`, `autenticar()`, `cambiar_password()` |
| **Cliente** (hereda Usuario) | direccion | `ver_historial()` |
| **Administrador** (hereda Usuario) | — | `gestionar_productos()`, `ver_reportes()` |
| **Categoria** | id, nombre | — |
| **Producto** | id, nombre, descripcion, precio, imagen, stock, activo, categoria | `esta_disponible()`, `actualizar_stock()` |
| **Carrito** | cliente, items | `agregar(producto, cant)`, `quitar(producto)`, `vaciar()`, `calcular_total()` |
| **ItemCarrito** | producto, cantidad | `subtotal()` |
| **Pedido** | id, cliente (opcional), nombre_contacto, telefono_contacto, fecha, estado, total, metodo (WEB / WHATSAPP) | `cambiar_estado()`, `calcular_total()` |
| **DetallePedido** | pedido, producto, cantidad, precio_unitario | `subtotal()` |
| **GeneradorReportes** | — | `ventas_por_periodo()`, `productos_mas_vendidos()`, `total_ventas()` |
| **ServicioWhatsApp** | numero_panaderia | `generar_enlace(pedido)` |

### 6.3 Pilares de POO aplicados
- **Herencia:** `Cliente` y `Administrador` heredan de `Usuario`.
- **Encapsulamiento:** atributos privados (ej. `_password_hash`) con acceso por métodos.
- **Polimorfismo:** distintos tipos de usuario con comportamiento propio según su rol.
- **Abstracción:** `Usuario` como clase abstracta (`ABC`) y servicios separados de las entidades.

### 6.4 Relaciones
- Un **Cliente** tiene muchos **Pedidos**; un **Pedido** puede no tener cliente (pedido de visitante por WhatsApp).
- Un **Pedido** tiene muchos **DetallePedido**.
- Un **Producto** pertenece a una **Categoria**.
- Un **Carrito** contiene muchos **ItemCarrito** (uno por producto).

---

## 7. Modelo de datos (base de datos)

Tablas propuestas:

- `usuarios` (id, nombre, correo [único], telefono, password_hash, rol, fecha_registro)
- `categorias` (id, nombre)
- `productos` (id, nombre, descripcion, precio, imagen, stock, activo, categoria_id)
- `pedidos` (id, usuario_id **[nullable]**, nombre_contacto, telefono_contacto, fecha, estado, total, metodo)
- `detalle_pedido` (id, pedido_id, producto_id, cantidad, precio_unitario)

> `usuario_id` es nulo en los pedidos de visitantes; en ese caso se usan `nombre_contacto` y `telefono_contacto`.
>
> El ranking de popularidad se calcula con una consulta sobre `detalle_pedido` (suma de `cantidad` agrupada por producto).

---

## 8. Stack tecnológico propuesto

| Capa | Tecnología | Nota |
|---|---|---|
| Backend | **Python 3 + Flask** | Ligero y claro para estructurar con POO. Alternativa: FastAPI |
| ORM | **SQLAlchemy** | Los modelos son las clases POO |
| Base de datos | **SQLite** (desarrollo) → PostgreSQL/MySQL (producción) | |
| Plantillas | **Jinja2** | HTML dinámico desde Flask |
| Frontend | **HTML5 + CSS3 + JavaScript** | Carrito dinámico con JS (`fetch` a la API) |
| Gráficas (admin) | **Chart.js** | Ventas y productos populares |
| Autenticación | Flask-Login + `werkzeug.security` (hash) | Sesiones por rol |
| Mensajería | Enlace `wa.me` | No requiere API de pago |

---

## 9. Arquitectura y estructura de carpetas

Patrón **MVC en capas**: modelos (POO) → servicios (lógica) → rutas/controladores → vistas.

```
panaderia/
├── app/
│   ├── __init__.py
│   ├── models/            # Clases POO / entidades
│   │   ├── usuario.py
│   │   ├── producto.py
│   │   ├── carrito.py
│   │   └── pedido.py
│   ├── services/          # Lógica de negocio
│   │   ├── reportes.py
│   │   └── whatsapp.py
│   ├── routes/            # Controladores
│   │   ├── catalogo.py
│   │   ├── auth.py
│   │   ├── carrito.py
│   │   └── admin.py
│   ├── templates/         # HTML (Jinja2)
│   └── static/
│       ├── css/
│       ├── js/
│       └── img/
├── config.py
├── requirements.txt
├── run.py
└── README.md
```

---

## 10. Flujos principales

**Compra normal**
1. Visitante explora el catálogo → se registra / inicia sesión.
2. Agrega productos al carrito.
3. Confirma el pedido → se guarda como `PENDIENTE`.
4. El administrador lo ve en el panel y actualiza su estado.

**Pedido por WhatsApp (visitante o cliente)**
1. Arma el carrito (el visitante no necesita cuenta).
2. Pulsa "Pedir por WhatsApp". Si es visitante, ingresa nombre y teléfono.
3. El sistema **guarda el pedido en la BD** (`metodo = WHATSAPP`, estado `PENDIENTE`).
4. Genera el mensaje con número de pedido, productos, cantidades y total, y abre WhatsApp con el chat de la panadería.
5. El administrador ve el pedido en el panel y actualiza su estado.

**Gestión del administrador**
1. Inicia sesión con rol admin.
2. Consulta dashboard (ventas, populares).
3. Gestiona productos y pedidos.

---

## 11. Alcance

### MVP (versión 1)
- Catálogo con categorías y detalle.
- Registro / login con roles.
- Carrito (visitante y cliente) y pedido (web con registro + WhatsApp sin registro, ambos guardados en BD).
- Panel admin: CRUD de productos, lista de pedidos con estados, ventas totales y top de productos.

### Extras (si hay tiempo)
- Reportes por rango de fechas y exportación CSV.
- Control de stock con alertas de bajo inventario.
- Cupones o promociones.
- Recuperación de contraseña por correo.
- Pasarela de pago en línea.
- Notificaciones al cliente cuando cambia el estado del pedido.

### Fuera de alcance
- App móvil nativa.
- Facturación electrónica.
- Gestión de domiciliarios y rutas.

---

## 12. Riesgos y consideraciones

| Riesgo | Mitigación |
|---|---|
| Seguridad de contraseñas y sesiones | Hash + validaciones + rutas protegidas por rol |
| Carrito inconsistente (precios cambiantes) | Guardar `precio_unitario` en `detalle_pedido` al confirmar |
| Pedidos de visitantes falsos o con datos erróneos | Validar teléfono, estado inicial `PENDIENTE` y confirmación manual por parte de la panadería |
| Mensaje de WhatsApp muy largo | Limitar el detalle y codificar bien la URL (`urllib.parse.quote`) |
| Alcance demasiado grande | Priorizar MVP y dejar extras para después |

---

## 13. Plan de desarrollo sugerido

1. **Análisis y diseño:** requisitos, diagrama de clases, modelo de datos, maquetas (wireframes).
2. **Base del proyecto:** estructura de carpetas, configuración, base de datos y modelos.
3. **Autenticación:** registro, login y roles.
4. **Catálogo:** listado, filtros y detalle.
5. **Carrito y pedidos:** lógica del carrito, confirmación y WhatsApp.
6. **Panel admin:** CRUD, estados de pedido, dashboard y reportes.
7. **Pruebas y ajustes:** pruebas unitarias de las clases, pruebas de flujo, diseño responsive.
8. **Documentación y entrega.**

---

## 14. Decisiones pendientes

- [ ] Framework final: Flask vs FastAPI.
- [ ] Base de datos: SQLite o motor de servidor desde el inicio.
- [ ] ¿Pago en línea o solo pago contra entrega / en tienda?
- [ ] ¿Entrega a domicilio, recogida en tienda, o ambas?
- [ ] Nombre y marca de la panadería (logo, colores).

---

## 15. Glosario

- **POO:** paradigma que organiza el código en clases y objetos.
- **CRUD:** Crear, Leer, Actualizar y Eliminar.
- **MVC:** Modelo–Vista–Controlador.
- **ORM:** mapeo objeto–relacional (clases ↔ tablas).
- **MVP:** producto mínimo viable.
