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

Todo se corre **desde la raíz del repo**: los módulos se importan por nombre (`from basedatos import ...`),
`alembic.ini` usa `prepend_sys_path = .` y `pytest.ini` usa `pythonpath = .`.

```bash
py -3.14 -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
cp .env.example .env    # y llena URL_BASE_DE_DATOS, CLAVE_SECRETA y CONTRASENA_BIBLIOTECARIA

# PostgreSQL corre en Docker: contenedor dbs-postgres (postgres:18) en localhost:5432.
# El mismo servidor tiene otras bases (por ejemplo "app"); esta API solo usa "biblioteca".
# basedatos.crear_base_si_no_existe() crea la base si falta.
.venv/Scripts/alembic.exe upgrade head
.venv/Scripts/alembic.exe upgrade head --sql      # ver el SQL sin tocar la base
.venv/Scripts/alembic.exe revision --autogenerate -m "descripcion"

.venv/Scripts/python.exe main.py                       # siembra catálogo y a Ximena; se puede repetir
.venv/Scripts/python.exe -m uvicorn api:app --reload   # docs interactivas en /docs

.venv/Scripts/python.exe -m pytest                     # toda la suite
.venv/Scripts/python.exe -m pytest -k login            # pruebas cuyo nombre contiene "login"
```

Las pruebas (`tests/test_api.py`) corren contra la base `biblioteca` real, ya migrada. Cada prueba
abre una transacción, crea sus propios datos (autora, editorial, 3 libros y una bibliotecaria de
pruebas), reemplaza `obtener_sesion` por esa sesión y al final la deshace: la base queda igual. Ojo:
`test_listar_libros_con_skip_50...` supone menos de 50 libros en la base. No hay linter configurado.

## Arquitectura

Cadena de dependencias, de abajo hacia arriba:

- `configuracion.py` — carga `.env` con python-dotenv; `leer_variable(nombre)` truena con un
  mensaje claro si la variable falta.
- `basedatos.py` — motor, `Sesion` (sessionmaker), `Base` declarativa y `obtener_sesion()`, el
  generador que FastAPI inyecta con `Depends` (una sesión por request).
- `modelos.py` — `Autor`, `Editorial`, `Libro`, `Usuario`, `Prestamo`, `Bibliotecario`.
  `Usuario.libros` / `Libro.usuarios` son N:M **viewonly** a través de `prestamos`: un préstamo se
  crea instanciando `Prestamo`, nunca agregando a esas listas.
- `catalogo.py` — clase `Catalogo(sesion)` con la lógica de dominio de libros; lanza
  `LibroNoEncontradoError` (`excepciones.py`) en vez de devolver `None`.
- `esquemas.py` — modelos Pydantic de entrada/salida. `LibroActualizar` hereda de `LibroCrear`, así
  que `PUT /libros/{id}` es un reemplazo completo.
- `seguridad.py` — bcrypt para contraseñas, JWT HS256 de 30 min, `OAuth2PasswordBearer(tokenUrl="login")`
  y `bibliotecario_actual`, el "gafete": la dependencia que valida el token.
- `api.py` — rutas. `GET /libros` y `GET /libros/{id}` son públicas; `POST`, `PUT` y `DELETE` piden
  el gafete. `GET /libros` va en tandas: `skip >= 0`, `limit` de 1 a 100 (10 por omisión), ordenado
  por id y con el filtro `autor_id` aplicado antes del recorte. Traduce excepciones de dominio a
  HTTP: 404 (libro no existe), 400 (autor o editorial inexistente), 409 (borrar un libro con préstamos).

`main.py` siembra la demo: el catálogo solo si no hay libros, y a Ximena Ruvalcaba
(`ximena@inadaptados.mx`, turno matutino) solo si su correo no existe, con la contraseña de
`CONTRASENA_BIBLIOTECARIA`. Se puede correr las veces que sea.

## Estado actual y trampas

- **Alembic:** `alembic/env.py` toma la URL de `basedatos.URL_BASE_DE_DATOS` (el `sqlalchemy.url` del
  `.ini` se ignora) y hace `import modelos` para que autogenerate vea las tablas; un modelo nuevo
  tiene que vivir en `modelos.py` o importarse ahí.
- **Antes de autogenerar, la base debe estar en `head`.** Una vez se autogeneró contra una base
  atrasada y salió una migración que recreaba las 5 tablas de `e2112d6bbbf7`, lo que rompía
  `upgrade head` en una base nueva; se borró y la cadena quedó `e2112d6bbbf7 -> 31404f4d27b2`.
  Revisa cada migración generada; el chequeo rápido es que en `alembic upgrade head --sql` cada
  `CREATE TABLE` aparezca una sola vez.
- **Longitudes:** el `max_length` de los esquemas Pydantic debe coincidir con el `String(n)` de la
  columna; si el esquema permite más, Postgres rechaza el valor y la API responde 500 en vez de 422.
- **`StarletteDeprecationWarning` en pytest** (`httpx` con TestClient): es un aviso de la librería,
  no una falla; no lo silencies.
