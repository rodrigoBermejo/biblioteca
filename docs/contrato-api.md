# Contrato de la API — Biblioteca Inadaptados

Base: `http://127.0.0.1:8000` (mismo origen que el front). Todo es JSON salvo `POST /login`.
Sacado de `backend/app/` y de `/openapi.json`; los ejemplos y mensajes son respuestas reales
(FastAPI 0.162.0, Pydantic 2.14.2).

**Token:** `POST /login` recibe un formulario `application/x-www-form-urlencoded` (no JSON) con
`username` (el correo) y `password`. El token dura `MINUTOS_VIGENCIA` minutos (30 en
`backend/.env.example`) y se manda como
`Authorization: Bearer <access_token>`. Lo piden `POST`, `PUT` y `DELETE` de libros,
`POST /recomendaciones`, `POST /prestamos`, `PATCH /prestamos/{prestamo_id}/devolucion`, y los GET que
traen datos personales: `/usuarios`, `/prestamos` y `/bibliotecarios/yo`.

**Una sola bibliotecaria.** No hay ruta para crear bibliotecarios: la semilla crea a la del `.env` y,
si el correo del `.env` cambia, actualiza a esa misma en vez de crear otra. `GET /bibliotecarios/yo`
devuelve a quien inició sesión, sin `contrasena_hash`.

## El front en `/`

`GET /` entrega `backend/app/web/index.html`, y `/app.js` y `/estilos.css` sus archivos: FastAPI los
sirve con `StaticFiles`, montado en `/` después de todas las rutas. Los endpoints de abajo responden
igual que antes del montaje (medido con las mismas peticiones antes y después). Lo que sí cambió, y
solo en rutas que no existen:

| Petición | Antes | Ahora |
|---|---|---|
| `GET /` | 404 `Not Found` | 200, la página |
| `POST /nada` (ruta inexistente, método que no es `GET`) | 404 `Not Found` | 405 `Method Not Allowed` |
| `GET /libros/` (diagonal al final) | 307, redirige a `/libros` | 404 `Not Found` |

## Endpoints

| Método | Ruta | Token | Recibe | Éxito |
|---|---|---|---|---|
| GET | `/salud` | no | — | 200 |
| POST | `/login` | no | form `username`, `password` | 200 |
| GET | `/autores` | no | — | 200, lista ordenada por id |
| GET | `/editoriales` | no | — | 200, lista ordenada por id |
| GET | `/categorias` | no | — | 200, lista ordenada por id |
| GET | `/resenas` | no | query `libro_id` (opcional) | 200, lista ordenada por id |
| GET | `/bibliotecarios/yo` | sí | — | 200, `{id, nombre, turno, correo}` de quien inició sesión |
| GET | `/usuarios` | sí | — | 200, lista ordenada por id |
| GET | `/prestamos` | sí | query `activos` (opcional): `true` solo los que siguen prestados, `false` solo los devueltos | 200, lista ordenada por id |
| POST | `/prestamos` | sí | JSON `{usuario_id, libro_id, fecha_entrega}` (`fecha_entrega` en formato `AAAA-MM-DD`) | 201, el préstamo creado |
| PATCH | `/prestamos/{prestamo_id}/devolucion` | sí | — | 200, el préstamo con `fecha_devolucion` de hoy |
| GET | `/libros` | no | query `skip` (≥0, def. 0), `limit` (1–100, def. 10), `autor_id` (opcional) | 200, lista ordenada por id |
| GET | `/libros/{libro_id}` | no | `libro_id` entero | 200 |
| POST | `/libros` | sí | JSON `{nombre, autor_id, editorial_id, categoria_id}` | 201, el libro creado |
| PUT | `/libros/{libro_id}` | sí | JSON `{nombre, autor_id, editorial_id, categoria_id}` (reemplazo completo) | 200, el libro actualizado |
| DELETE | `/libros/{libro_id}` | sí | — | 204, sin cuerpo; las reseñas del libro se borran con él |
| POST | `/recomendaciones` | sí | JSON `{gusto}` | 200, lista de 0 a 3 `{libro_id, nombre, motivo}` |

Reglas de un préstamo: `usuario_id` y `libro_id` enteros ≥ 1 que existan; `fecha_entrega` posterior a
hoy; el libro no puede tener otro préstamo sin `fecha_devolucion`. `fecha_inicio` la pone la API (hoy)
y `fecha_devolucion` empieza en `null`.

Reglas del cuerpo de un libro: `nombre` de 1 a 200 caracteres y no solo espacios; `autor_id`,
`editorial_id` y `categoria_id` enteros ≥ 1 que existan. `autor_id` se filtra antes de aplicar `skip`/`limit`.

**Recomendador del mostrador.** `POST /recomendaciones` le manda a Gemini el catálogo completo (id,
nombre, autor y editorial) y el `gusto` del lector, de 3 a 300 caracteres y no solo espacios. La
API descarta los `libro_id` que no existen en el catálogo (el modelo puede inventarlos) y los
repetidos, y devuelve como máximo 3; `nombre` sale de la base, `motivo` lo escribe Gemini. Si
ninguno sobrevive, responde 200 con `[]`. Necesita `GEMINI_API_KEY` en `backend/.env`; el modelo
es `MODELO_GEMINI` y Gemini tiene 20 segundos para responder.

## Ejemplos

```
GET /salud            → {"mensaje":"Biblioteca Inadaptados, en línea"}
POST /login           username=ximena@inadaptados.mx&password=…
                      → {"access_token":"eyJhbGciOiJIUzI1NiIs…","token_type":"bearer"}
GET /autores          → [{"id":1,"nombre":"Juan Rulfo"},{"id":2,"nombre":"Elena Garro"}]
GET /editoriales      → [{"id":1,"nombre":"Fondo de Cultura Económica"},{"id":2,"nombre":"Joaquín Mortiz"}]
GET /categorias       → [{"id":1,"nombre":"Novela"},{"id":2,"nombre":"Cuento"},{"id":3,"nombre":"Ensayo"}]
GET /resenas?libro_id=1
  → [{"id":1,"usuario_id":2,"libro_id":1,"calificacion":5,"comentario":"Corto y extraño; …","fecha":"2026-12-09"}, …]
GET /bibliotecarios/yo → {"id":1,"nombre":"Ximena Ruvalcaba","turno":"matutino","correo":"ximena@inadaptados.mx"}
GET /usuarios         → [{"id":1,"nombre":"Karla Pedroza","edad":22,"direccion":"Calle Nieto 305"}, …]
GET /prestamos?activos=true
  → [{"id":2,"usuario_id":1,"libro_id":1,"fecha_inicio":"2026-12-09","fecha_entrega":"2026-12-23","fecha_devolucion":null}, …]
POST /prestamos       {"usuario_id":2,"libro_id":2,"fecha_entrega":"2026-12-31"}
                      → 201 {"id":4,"usuario_id":2,"libro_id":2,"fecha_inicio":"2026-12-09","fecha_entrega":"2026-12-31","fecha_devolucion":null}
PATCH /prestamos/4/devolucion
                      → 200 {"id":4,"usuario_id":2,"libro_id":2,"fecha_inicio":"2026-12-09","fecha_entrega":"2026-12-31","fecha_devolucion":"2026-12-09"}
GET /libros?autor_id=1
  → [{"id":1,"nombre":"Pedro Páramo","autor_id":1,"editorial_id":1,"categoria_id":1},
     {"id":2,"nombre":"El llano en llamas","autor_id":1,"editorial_id":1,"categoria_id":2}]
GET /libros/1         → {"id":1,"nombre":"Pedro Páramo","autor_id":1,"editorial_id":1,"categoria_id":1}
POST /libros          {"nombre":"Andamos huyendo Lola","autor_id":2,"editorial_id":2,"categoria_id":2}
                      → 201 {"id":309,"nombre":"Andamos huyendo Lola","autor_id":2,"editorial_id":2,"categoria_id":2}
PUT /libros/309       {"nombre":"Andamos huyendo Lola (2a ed.)","autor_id":2,"editorial_id":2,"categoria_id":2}
                      → 200 {"id":309,"nombre":"Andamos huyendo Lola (2a ed.)","autor_id":2,"editorial_id":2,"categoria_id":2}
DELETE /libros/309    → 204 (cuerpo vacío)
DELETE /libros/1      → 409 {"detail":"El libro 1 tiene 2 préstamos"}
POST /recomendaciones {"gusto":"le gustó Pedro Páramo, quiere algo corto y mexicano"}
  → 200 [{"libro_id":2,"nombre":"El llano en llamas","motivo":"…"}, …]
```

El `motivo` de `/recomendaciones` lo redacta Gemini: cambia de una llamada a otra.

El `id` de un libro nuevo lo asigna la base: no lo mandes en el cuerpo ni supongas su valor.

## Errores

Todos responden `{"detail": "<mensaje>"}`, salvo el 422, donde `detail` es una lista.

| Código | Cuándo | Dónde | `detail` exacto |
|---|---|---|---|
| 400 | El autor no existe | POST, PUT libros | `No existe un autor con ese id: 999999` |
| 400 | La editorial no existe | POST, PUT libros | `No existe una editorial con ese id: 999999` |
| 400 | La categoría no existe | POST, PUT libros | `No existe una categoría con ese id: 999999` |
| 400 | El usuario no existe | POST `/prestamos` | `No existe un usuario con ese id: 999999` |
| 400 | El libro no existe | POST `/prestamos` | `No existe un libro con ese id: 999999` |
| 401 | Correo o contraseña mal | `/login` | `Correo o contraseña incorrectos` |
| 401 | Falta el encabezado `Authorization` (trae `WWW-Authenticate: Bearer`) | POST, PUT, DELETE libros; `/recomendaciones`; GET `/usuarios`, `/bibliotecarios/yo`; GET y POST `/prestamos`; PATCH devolución | `Not authenticated` |
| 401 | Token malformado, vencido, sin `sub` o de un correo que ya no existe | POST, PUT, DELETE libros; `/recomendaciones`; GET `/usuarios`, `/bibliotecarios/yo`; GET y POST `/prestamos`; PATCH devolución | `Token inválido o vencido` |
| 404 | El libro no existe | GET, PUT, DELETE `/libros/{id}` | `No existe un libro con id 999999` |
| 404 | El préstamo no existe | PATCH `/prestamos/{id}/devolucion` | `No existe un préstamo con id 999999` |
| 404 | La ruta no existe y se pidió con `GET` (también `GET /libros/`, con diagonal al final) | cualquiera | `Not Found` |
| 404 | El catálogo no tiene ni un libro (no se llama a Gemini) | `/recomendaciones` | `El catálogo está vacío: no hay libros que recomendar` |
| 405 | La ruta no existe y se pidió con otro método (`POST /nada`), o el método no va con la ruta (`PATCH /libros/1`) | cualquiera | `Method Not Allowed` |
| 409 | Borrar un libro con préstamos | DELETE `/libros/{id}` | `El libro 1 tiene 2 préstamos` |
| 409 | Prestar un libro que tiene un préstamo sin devolver | POST `/prestamos` | `El libro 1 está prestado y no se ha devuelto` |
| 409 | Devolver un préstamo que ya se devolvió | PATCH `/prestamos/{id}/devolucion` | `El préstamo 4 ya se devolvió el 2026-12-09` |
| 422 | Datos que no pasan la validación | ver abajo | lista de Pydantic |
| 502 | Gemini respondió con un error | `/recomendaciones` | `Gemini respondió con un error 500: Internal error` (código y mensaje de Gemini) |
| 502 | Cualquier otra falla con Gemini (sin conexión, respuesta que no es el JSON pedido…) | `/recomendaciones` | `No se pudo obtener una recomendación de Gemini (ConnectError)` (nombre del error) |
| 503 | Falta `GEMINI_API_KEY` en `backend/.env` | `/recomendaciones` | `El recomendador no está configurado: falta GEMINI_API_KEY en backend/.env` |
| 504 | Gemini tardó más de 20 segundos | `/recomendaciones` | `Gemini tardó más de 20 segundos en responder` |

Orden de los chequeos: primero el token (401), luego la validación (422), luego el libro (404) y
al final autor, editorial y categoría (400, en ese orden). En POST `/prestamos`: token (401), validación
(422), usuario y libro (400, en ese orden) y al final si el libro está prestado (409). En la devolución:
token (401), `prestamo_id` numérico (422), préstamo (404) y al final si ya se devolvió (409). En `/recomendaciones`: token (401), validación
(422), catálogo vacío (404) y al final Gemini (503, 504 o 502).

Formato del 422 (mensajes de Pydantic, en inglés):

```
{"detail":[{"type":"string_too_short","loc":["body","nombre"],
            "msg":"String should have at least 1 character","input":"","ctx":{"min_length":1}}]}
```

| Caso | `loc` | `msg` |
|---|---|---|
| `nombre` vacío | `["body","nombre"]` | `String should have at least 1 character` |
| `nombre` solo espacios | `["body","nombre"]` | `Value error, El nombre no puede ser solo espacios` |
| `nombre` de más de 200 | `["body","nombre"]` | `String should have at most 200 characters` |
| `autor_id`, `editorial_id` o `categoria_id` < 1 | `["body","autor_id"]` | `Input should be greater than or equal to 1` |
| Falta un campo | `["body","editorial_id"]` | `Field required` (uno por campo faltante) |
| `limit` > 100 / < 1 | `["query","limit"]` | `Input should be less than or equal to 100` / `… greater than or equal to 1` |
| `skip` < 0 | `["query","skip"]` | `Input should be greater than or equal to 0` |
| `fecha_entrega` hoy o antes | `["body","fecha_entrega"]` | `Value error, La fecha de entrega tiene que ser posterior a hoy` |
| `activos` que no es booleano | `["query","activos"]` | `Input should be a valid boolean, unable to interpret input` |
| `autor_id`, `libro_id` o `prestamo_id` no numérico | `["query","autor_id"]` / `["path","libro_id"]` / `["query","libro_id"]` | `Input should be a valid integer, unable to parse string as an integer` |
| `/login` sin campos o mandado como JSON | `["body","username"]`, `["body","password"]` | `Field required` |
| `gusto` de menos de 3 / más de 300 | `["body","gusto"]` | `String should have at least 3 characters` / `… at most 300 characters` |
| `gusto` solo espacios | `["body","gusto"]` | `Value error, El gusto no puede ser solo espacios` |
