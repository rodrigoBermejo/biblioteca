# Contrato de la API — Biblioteca Inadaptados

Base: `http://127.0.0.1:8000` (mismo origen que el front). Todo es JSON salvo `POST /login`.
Sacado de `backend/app/` y de `/openapi.json`; los ejemplos y mensajes son respuestas reales
(FastAPI 0.162.0, Pydantic 2.14.2).

**Token:** `POST /login` recibe un formulario `application/x-www-form-urlencoded` (no JSON) con
`username` (el correo) y `password`. El token dura `MINUTOS_VIGENCIA` minutos (30 en
`backend/.env.example`) y se manda como
`Authorization: Bearer <access_token>`. Solo `POST`, `PUT` y `DELETE` de libros lo piden.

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
| GET | `/libros` | no | query `skip` (≥0, def. 0), `limit` (1–100, def. 10), `autor_id` (opcional) | 200, lista ordenada por id |
| GET | `/libros/{libro_id}` | no | `libro_id` entero | 200 |
| POST | `/libros` | sí | JSON `{nombre, autor_id, editorial_id}` | 201, el libro creado |
| PUT | `/libros/{libro_id}` | sí | JSON `{nombre, autor_id, editorial_id}` (reemplazo completo) | 200, el libro actualizado |
| DELETE | `/libros/{libro_id}` | sí | — | 204, sin cuerpo |

Reglas del cuerpo de un libro: `nombre` de 1 a 200 caracteres y no solo espacios; `autor_id` y
`editorial_id` enteros ≥ 1 que existan. `autor_id` se filtra antes de aplicar `skip`/`limit`.

## Ejemplos

```
GET /salud            → {"mensaje":"Biblioteca Inadaptados, en línea"}
POST /login           username=ximena@inadaptados.mx&password=…
                      → {"access_token":"eyJhbGciOiJIUzI1NiIs…","token_type":"bearer"}
GET /autores          → [{"id":1,"nombre":"Juan Rulfo"},{"id":2,"nombre":"Elena Garro"}]
GET /editoriales      → [{"id":1,"nombre":"Fondo de Cultura Económica"},{"id":2,"nombre":"Joaquín Mortiz"}]
GET /libros?autor_id=1
  → [{"id":1,"nombre":"Pedro Páramo","autor_id":1,"editorial_id":1},
     {"id":2,"nombre":"El llano en llamas","autor_id":1,"editorial_id":1}]
GET /libros/1         → {"id":1,"nombre":"Pedro Páramo","autor_id":1,"editorial_id":1}
POST /libros          {"nombre":"Andamos huyendo Lola","autor_id":2,"editorial_id":2}
                      → 201 {"id":309,"nombre":"Andamos huyendo Lola","autor_id":2,"editorial_id":2}
PUT /libros/309       {"nombre":"Andamos huyendo Lola (2a ed.)","autor_id":2,"editorial_id":2}
                      → 200 {"id":309,"nombre":"Andamos huyendo Lola (2a ed.)","autor_id":2,"editorial_id":2}
DELETE /libros/309    → 204 (cuerpo vacío)
DELETE /libros/1      → 409 {"detail":"El libro 1 tiene 2 préstamos"}
```

El `id` de un libro nuevo lo asigna la base: no lo mandes en el cuerpo ni supongas su valor.

## Errores

Todos responden `{"detail": "<mensaje>"}`, salvo el 422, donde `detail` es una lista.

| Código | Cuándo | Dónde | `detail` exacto |
|---|---|---|---|
| 400 | El autor no existe | POST, PUT libros | `No existe un autor con ese id: 999999` |
| 400 | La editorial no existe | POST, PUT libros | `No existe una editorial con ese id: 999999` |
| 401 | Correo o contraseña mal | `/login` | `Correo o contraseña incorrectos` |
| 401 | Falta el encabezado `Authorization` (trae `WWW-Authenticate: Bearer`) | POST, PUT, DELETE libros | `Not authenticated` |
| 401 | Token malformado, vencido, sin `sub` o de un correo que ya no existe | POST, PUT, DELETE libros | `Token inválido o vencido` |
| 404 | El libro no existe | GET, PUT, DELETE `/libros/{id}` | `No existe un libro con id 999999` |
| 404 | La ruta no existe y se pidió con `GET` (también `GET /libros/`, con diagonal al final) | cualquiera | `Not Found` |
| 405 | La ruta no existe y se pidió con otro método (`POST /nada`), o el método no va con la ruta (`PATCH /libros/1`) | cualquiera | `Method Not Allowed` |
| 409 | Borrar un libro con préstamos | DELETE `/libros/{id}` | `El libro 1 tiene 2 préstamos` |
| 422 | Datos que no pasan la validación | ver abajo | lista de Pydantic |

Orden de los chequeos: primero el token (401), luego la validación (422), luego el libro (404) y
al final autor y editorial (400, primero el autor).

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
| `autor_id` o `editorial_id` < 1 | `["body","autor_id"]` | `Input should be greater than or equal to 1` |
| Falta un campo | `["body","editorial_id"]` | `Field required` (uno por campo faltante) |
| `limit` > 100 / < 1 | `["query","limit"]` | `Input should be less than or equal to 100` / `… greater than or equal to 1` |
| `skip` < 0 | `["query","skip"]` | `Input should be greater than or equal to 0` |
| `autor_id` o `libro_id` no numérico | `["query","autor_id"]` / `["path","libro_id"]` | `Input should be a valid integer, unable to parse string as an integer` |
| `/login` sin campos o mandado como JSON | `["body","username"]`, `["body","password"]` | `Field required` |
