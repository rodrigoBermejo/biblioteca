# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Qué es

API REST de una biblioteca (FastAPI + SQLAlchemy 2 + Alembic + PostgreSQL) construida clase por clase
en el curso de POO 2026-2 de Inadaptados. El código es material didáctico: prioriza claridad y el
estilo que ya existe sobre abstracciones nuevas, y no adelantes temas que todavía no se ven en clase
sin que se pida.

Convención: todo en español. Identificadores sin acentos (`contrasena`, `Prestamo`); textos y
mensajes de error con acentos.

## Reglas del proyecto

- Proyecto escolar del curso de POO de Instituto Inadaptados: la API de una biblioteca con FastAPI,
  SQLAlchemy 2, Alembic, PostgreSQL y pytest. Python 3.14 en Windows.
- Todo el código, los nombres y los mensajes van en español y en snake_case. Las clases siguen en
  PascalCase, como pide PEP 8 (`Autor`, `LibroCrear`). Excepción: los nombres que obliga un estándar
  (`access_token`, `token_type`, `username`, `password`).
- El esquema de la base solo cambia con migraciones de Alembic. Nunca `Base.metadata.create_all`.
- Ningún secreto en el código: la URL de la base, la clave del JWT y la contraseña de la
  bibliotecaria viven en `.env`, y `.env` nunca se sube a git.
- No hay Node ni npm en este proyecto. El front es HTML, CSS y JavaScript sin build, servido por
  FastAPI.
- Antes de dar algo por terminado, corre pytest y enséñale el resultado a Rodrigo. Si una prueba
  falla, no la borres ni la debilites: arregla el código o pregunta.
- Al terminar cada tarea, di qué archivos tocaste y por qué, en máximo cinco viñetas.

## Comandos

Estructura: en la raíz van `iniciar.py`, `CLAUDE.md`, `README.md`, `LICENSE` (MIT), `.gitignore` y `docs/`; el resto
del código vive en `backend/`. El código de la API es el paquete `backend/app/` y se importa como
`from app.basedatos import ...`. El entorno virtual es `.venv/` en la raíz.

La configuración vive en `backend/.env` (plantilla: `backend/.env.example`) y se lee con
pydantic-settings en `backend/app/config.py`. Las rutas son absolutas (`config.RUTA_ENV`,
`alembic.ini` con `prepend_sys_path = %(here)s`), así que nada depende de la carpeta desde la que
se corra.

```bash
py -3.14 -m venv .venv
.venv/Scripts/python.exe -m pip install -r backend/requirements.txt

# PostgreSQL corre en Docker: contenedor dbs-postgres (postgres:18) en localhost:5432.
# El mismo servidor tiene otras bases (por ejemplo "app"); esta API usa "biblioteca" (desarrollo)
# y "biblioteca_pruebas" (pytest). Las dos se crean solas.
.venv/Scripts/python.exe iniciar.py                # crea/migra/siembra la base y levanta la API en :8000
.venv/Scripts/python.exe iniciar.py --desde-cero   # borra la base de desarrollo antes (pide escribir su nombre)

.venv/Scripts/python.exe -m pytest backend         # toda la suite, desde la raíz
.venv/Scripts/python.exe -m pytest backend -k login

# Alembic a mano, desde backend/ (usa URL_BASE_DE_DATOS):
cd backend
../.venv/Scripts/alembic.exe upgrade head --sql    # ver el SQL sin tocar la base
../.venv/Scripts/alembic.exe revision --autogenerate -m "descripcion"
```

Pruebas: `backend/tests/conftest.py` tiene un fixture de sesión `motor_de_pruebas` (autouse) que
antes de la primera prueba llama a `preparacion.preparar_base(URL_BASE_DE_PRUEBAS)`: crea la base,
la migra y la siembra. Si `URL_BASE_DE_PRUEBAS` apunta a la misma base que `URL_BASE_DE_DATOS`,
pytest aborta. Cada prueba de la API abre una transacción sobre ese motor, crea sus propios datos
(autora, editorial, 3 libros y una bibliotecaria con contraseña aleatoria), reemplaza
`obtener_sesion` por esa sesión y al final la deshace. Ninguna prueba supone cuántos libros hay. No
hay linter configurado.

## Arquitectura

Cadena de dependencias en `backend/app/`, de abajo hacia arriba (detalle para humanos en
`docs/arquitectura.md`):

- `config.py` — `Configuracion(BaseSettings)` con `url_base_de_datos`, `url_base_de_pruebas`,
  `clave_secreta` (mín. 32), `minutos_vigencia` (int > 0), `correo_bibliotecaria` y
  `contrasena_bibliotecaria`. El objeto `configuracion` se crea al importar; si algo falta,
  `cargar_configuracion()` lanza `RuntimeError` con los nombres de las variables. Nunca escribas un
  secreto en el código: todo sale de `configuracion`.
- `basedatos.py` — motor, `Sesion` (sessionmaker), `Base` declarativa y `obtener_sesion()`, el
  generador que FastAPI inyecta con `Depends` (una sesión por request). `crear_base_si_no_existe(url)`
  y `borrar_base(url)` (DROP ... WITH (FORCE); se niega con postgres/template0/template1).
- `modelos.py` — `Autor`, `Editorial`, `Categoria`, `Libro`, `Usuario`, `Prestamo`, `Resena`,
  `Bibliotecario`. `Libro.categoria_id` es obligatorio. `Usuario.libros` / `Libro.usuarios` son N:M
  **viewonly** a través de `prestamos`: un préstamo se crea instanciando `Prestamo`, nunca agregando a
  esas listas. `Prestamo.fecha_devolucion` es `None` mientras el libro siga prestado y solo la llena
  `Prestamo.devolver()`. `Resena.calificacion` va de 1 a 5 por `CheckConstraint` y `resenas.libro_id`
  tiene `ON DELETE CASCADE` (las reseñas se borran con su libro).
- `catalogo.py` — clase `Catalogo(sesion)` con la lógica de dominio de libros; lanza
  `LibroNoEncontradoError` (`excepciones.py`) en vez de devolver `None`.
- `circulacion.py` — clase `Circulacion(sesion)`, mismo patrón: `prestar()` (usuario y libro existen,
  libro sin préstamo abierto) y `devolver()`. Lanza `UsuarioNoEncontradoError`, `LibroPrestadoError`,
  `PrestamoNoEncontradoError`; `PrestamoYaDevueltoError` sale de `Prestamo.devolver()`.
- `esquemas.py` — modelos Pydantic de entrada/salida. `LibroActualizar` hereda de `LibroCrear`, así
  que `PUT /libros/{id}` es un reemplazo completo.
- `seguridad.py` — bcrypt para contraseñas, JWT HS256 que dura `MINUTOS_VIGENCIA`, `OAuth2PasswordBearer(tokenUrl="login")`
  y `bibliotecario_actual`, el "gafete": la dependencia que valida el token. Token inválido, vencido,
  sin `sub` o de un correo que no existe → 401.
- `api.py` — rutas. `GET /salud`, `/autores`, `/editoriales`, `/categorias`, `/libros`,
  `/libros/{id}` y `/resenas` son públicas; toda escritura (`POST`, `PUT`, `PATCH`, `DELETE`) y los GET
  con datos personales (`/usuarios`, `/prestamos`, `/bibliotecarios/yo`) piden el gafete. `/` sirve el front
  (`app/web/`: `index.html`, `estilos.css`, `app.js`) con `StaticFiles`, montado al final de
  `api.py`: una ruta nueva se declara antes de ese `app.mount`, o el montaje se la come. El contrato completo, con mensajes de error exactos, está en `docs/contrato-api.md`: si
  cambias una ruta o un mensaje, actualízalo. `POST /recomendaciones` también pide el gafete. `GET /libros` va en tandas: `skip >= 0`, `limit` de 1 a 100 (10 por omisión), ordenado
  por id y con el filtro `autor_id` aplicado antes del recorte. Traduce excepciones de dominio a
  HTTP: 404 (libro o préstamo no existe), 400 (autor, editorial o categoría inexistente; al prestar,
  usuario o libro inexistente), 409 (borrar un libro con préstamos, prestar uno prestado, devolver dos
  veces).

- `ia.py` — `recomendar(gusto, libros)`: el recomendador del mostrador con Gemini (`google-genai`,
  `GEMINI_API_KEY` y `MODELO_GEMINI` del `.env`, opcionales). Salida estructurada con el esquema
  Pydantic `Recomendaciones`; todo error sale como `ErrorDelProveedorIA` (503 sin key, 504 tiempo, 502
  el resto). `POST /recomendaciones` lo recibe con `Depends(obtener_recomendador)` y descarta los ids
  que no existen. Las pruebas lo cambian con `dependency_overrides`; `conftest.py` hace fallar a
  cualquier prueba que intente crear un `genai.Client` real.

`backend/semilla.py` — `sembrar(sesion)`: las categorías que falten (por nombre), el catálogo solo si
no hay libros (el préstamo de Beto ya devuelto: un libro no está prestado dos veces), dos reseñas solo
si no hay ninguna, y a Ximena Ruvalcaba (`CORREO_BIBLIOTECARIA`, turno matutino). **Una sola
bibliotecaria:** no hay ruta para crearla; si el correo del `.env` cambia, se actualiza la que existe en
vez de crear otra, y si su hash no coincide con `CONTRASENA_BIBLIOTECARIA`, lo actualiza: el `.env`
manda. `test_la_base_sembrada_tiene_exactamente_una_bibliotecaria` protege la regla. Se puede correr las veces que
sea. `backend/preparacion.py` — `preparar_base(url)` = crear + `alembic upgrade head` + sembrar;
lo usan `iniciar.py` y `conftest.py`.

`iniciar.py` (raíz) — si no hay `backend/.env` lo copia de la plantilla con `CLAVE_SECRETA` aleatoria
y avisa; `--desde-cero` pide escribir el nombre de la base y la borra; luego `preparar_base` y
`uvicorn.run` en 127.0.0.1:8000. Ctrl+C (y Ctrl+Break en Windows) terminan con "API apagada.".

## Estado actual y trampas

- **Alembic:** `alembic.ini` no tiene `sqlalchemy.url`. `backend/alembic/env.py` usa la URL que le
  mande quien lo llame desde Python (`preparacion.aplicar_migraciones(url)`) y, si nadie manda una,
  `configuracion.url_base_de_datos`; el `%` se escapa como `%%` por configparser. Hace
  `import app.modelos` para que autogenerate vea las tablas; un modelo nuevo tiene que vivir en
  `app/modelos.py` o importarse ahí.
- **Antes de autogenerar, la base debe estar en `head`.** Una vez se autogeneró contra una base
  atrasada y salió una migración que recreaba las 5 tablas de `e2112d6bbbf7`, lo que rompía
  `upgrade head` en una base nueva; se borró. La cadena hoy: `e2112d6bbbf7 -> 31404f4d27b2 ->
  c718d6e62134 (categorias) -> a05da696f13d (libro con categoría, migración de datos a mano) ->
  fe9366a0ae2c (fecha_devolucion) -> c938ff71806f (resenas)`.
  Revisa cada migración generada; el chequeo rápido es que en `alembic upgrade head --sql` cada
  `CREATE TABLE` aparezca una sola vez.
- **Longitudes:** el `max_length` de los esquemas Pydantic debe coincidir con el `String(n)` de la
  columna; si el esquema permite más, Postgres rechaza el valor y la API responde 500 en vez de 422.
- **TestClient usa `httpx2`, no `httpx`.** Starlette deprecó `httpx` en `starlette.testclient`. `httpx2`
  es el oficial (org pydantic, mantenido por Kludex y Tom Christie). Si reaparece un
  `StarletteDeprecationWarning`, no lo silencies: léelo y arregla la dependencia.
- **Uvicorn relanza la señal al apagarse.** Por eso `iniciar.py` atrapa `KeyboardInterrupt` y mapea
  `SIGBREAK` a `signal.default_int_handler`; sin eso, Ctrl+Break en Windows sale con código 3 sin
  despedirse.
- **Gemini y la key vacía:** con `api_key=""` o `None`, `genai.Client` toma `GOOGLE_API_KEY` o
  `GEMINI_API_KEY` de las variables del sistema. Por eso `ia.py` revisa `configuracion.gemini_api_key`
  antes de crear el cliente. `google-genai` 3.8 usa `httpx2`, no `httpx`: el tiempo agotado llega
  como `httpx2.TimeoutException` y `HttpOptions.timeout` va en milisegundos.
- **Imports:** el objeto FastAPI se llama `app` y vive en el paquete `app` (`app.api:app`). Dentro del
  paquete se importa siempre con ruta completa (`from app.modelos import ...`), nunca por nombre suelto.
