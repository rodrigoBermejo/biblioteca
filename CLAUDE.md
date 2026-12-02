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

Estructura: en la raíz solo van `CLAUDE.md`, `README.md`, `.gitignore` y `docs/`; todo el código vive
en `backend/`. El código de la API es el paquete `backend/app/` y se importa como `from app.basedatos
import ...`.

Todo se corre **desde `backend/`**: `alembic.ini` usa `prepend_sys_path = .`, `pytest.ini` usa
`pythonpath = .` y `configuracion.py` encuentra `backend/.env` buscando hacia arriba desde `app/`.

```bash
cd backend
py -3.14 -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
cp .env.example .env    # y llena URL_BASE_DE_DATOS, CLAVE_SECRETA y CONTRASENA_BIBLIOTECARIA

# PostgreSQL corre en Docker: contenedor dbs-postgres (postgres:18) en localhost:5432.
# El mismo servidor tiene otras bases (por ejemplo "app"); esta API solo usa "biblioteca".
# app.basedatos.crear_base_si_no_existe() crea la base si falta.
.venv/Scripts/alembic.exe upgrade head
.venv/Scripts/alembic.exe upgrade head --sql      # ver el SQL sin tocar la base
.venv/Scripts/alembic.exe revision --autogenerate -m "descripcion"

.venv/Scripts/python.exe semilla.py                        # siembra catálogo y a Ximena; se puede repetir
.venv/Scripts/python.exe -m uvicorn app.api:app --reload   # docs interactivas en /docs

.venv/Scripts/python.exe -m pytest                         # toda la suite
.venv/Scripts/python.exe -m pytest -k login                # pruebas cuyo nombre contiene "login"
```

Las pruebas (`backend/tests/test_api.py`) corren contra la base `biblioteca` real, ya migrada. Cada
prueba abre una transacción, crea sus propios datos (autora, editorial, 3 libros y una bibliotecaria
de pruebas), reemplaza `obtener_sesion` por esa sesión y al final la deshace: la base queda igual.
Ninguna prueba supone cuántos libros hay en la base. No hay linter configurado.

## Arquitectura

Cadena de dependencias en `backend/app/`, de abajo hacia arriba (detalle para humanos en
`docs/arquitectura.md`):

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
  y `bibliotecario_actual`, el "gafete": la dependencia que valida el token. Token inválido, vencido,
  sin `sub` o de un correo que no existe → 401.
- `api.py` — rutas. `GET /salud`, `GET /autores`, `GET /editoriales`, `GET /libros` y
  `GET /libros/{id}` son públicas; `POST`, `PUT` y `DELETE` piden el gafete. `/` queda libre para el
  front. El contrato completo, con mensajes de error exactos, está en `docs/contrato-api.md`: si
  cambias una ruta o un mensaje, actualízalo. `GET /libros` va en tandas: `skip >= 0`, `limit` de 1 a 100 (10 por omisión), ordenado
  por id y con el filtro `autor_id` aplicado antes del recorte. Traduce excepciones de dominio a
  HTTP: 404 (libro no existe), 400 (autor o editorial inexistente), 409 (borrar un libro con préstamos).

`backend/semilla.py` siembra la demo: el catálogo solo si no hay libros, y a Ximena Ruvalcaba
(`ximena@inadaptados.mx`, turno matutino) solo si su correo no existe, con la contraseña de
`CONTRASENA_BIBLIOTECARIA`. Se puede correr las veces que sea.

## Estado actual y trampas

- **Alembic:** `backend/alembic/env.py` toma la URL de `app.basedatos.URL_BASE_DE_DATOS` (el
  `sqlalchemy.url` del `.ini` se ignora) y hace `import app.modelos` para que autogenerate vea las
  tablas; un modelo nuevo tiene que vivir en `app/modelos.py` o importarse ahí.
- **Antes de autogenerar, la base debe estar en `head`.** Una vez se autogeneró contra una base
  atrasada y salió una migración que recreaba las 5 tablas de `e2112d6bbbf7`, lo que rompía
  `upgrade head` en una base nueva; se borró y la cadena quedó `e2112d6bbbf7 -> 31404f4d27b2`.
  Revisa cada migración generada; el chequeo rápido es que en `alembic upgrade head --sql` cada
  `CREATE TABLE` aparezca una sola vez.
- **Longitudes:** el `max_length` de los esquemas Pydantic debe coincidir con el `String(n)` de la
  columna; si el esquema permite más, Postgres rechaza el valor y la API responde 500 en vez de 422.
- **TestClient usa `httpx2`, no `httpx`.** Starlette deprecó `httpx` en `starlette.testclient`. `httpx2`
  es el oficial (org pydantic, mantenido por Kludex y Tom Christie). Si reaparece un
  `StarletteDeprecationWarning`, no lo silencies: léelo y arregla la dependencia.
- **Imports:** el objeto FastAPI se llama `app` y vive en el paquete `app` (`app.api:app`). Dentro del
  paquete se importa siempre con ruta completa (`from app.modelos import ...`), nunca por nombre suelto.
