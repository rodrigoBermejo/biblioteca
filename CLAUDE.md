# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Qué es

API REST de una biblioteca (FastAPI + SQLAlchemy 2 + Alembic + PostgreSQL) construida clase por clase
en el curso de POO 2026-2 de Inadaptados. El código es material didáctico: prioriza claridad y el
estilo que ya existe sobre abstracciones nuevas, y no adelantes temas que todavía no se ven en clase
(por ejemplo, proteger rutas con auth) sin que se pida.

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

Hoy el código todavía no cumple todas estas reglas: `basedatos.py` y `seguridad.py` tienen la URL de
la base y `CLAVE_SECRETA` escritas en el código, no hay `.env` ni pruebas, y `pytest` no está en
`requirements.txt`. Las reglas mandan: no copies ese patrón en código nuevo.

## Comandos

Todo se corre **desde la raíz del repo**: los módulos se importan por nombre (`from basedatos import ...`)
y `alembic.ini` usa `prepend_sys_path = .`.

```bash
py -3.14 -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt

# Requiere PostgreSQL en localhost:5432, usuario/contraseña postgres, BD "biblioteca"
# (URL fija en basedatos.py). basedatos.crear_base_si_no_existe() crea la BD si falta.
.venv/Scripts/alembic.exe upgrade head
.venv/Scripts/alembic.exe upgrade head --sql      # ver el SQL sin tocar la BD (no necesita Postgres)
.venv/Scripts/alembic.exe revision --autogenerate -m "descripcion"

.venv/Scripts/python.exe -m uvicorn api:app --reload   # docs interactivas en /docs
.venv/Scripts/python.exe main.py                       # demo/seed por consola
```

No hay suite de pruebas ni linter configurado.

## Arquitectura

Cadena de dependencias, de abajo hacia arriba:

- `basedatos.py` — motor, `Sesion` (sessionmaker), `Base` declarativa y `obtener_sesion()`, el
  generador que FastAPI inyecta con `Depends` (una sesión por request).
- `modelos.py` — `Autor`, `Editorial`, `Libro`, `Usuario`, `Prestamo`, `Bibliotecario`.
  `Usuario.libros` / `Libro.usuarios` son N:M **viewonly** a través de `prestamos`: un préstamo se
  crea instanciando `Prestamo`, nunca agregando a esas listas.
- `catalogo.py` — clase `Catalogo(sesion)` con la lógica de dominio de libros; lanza
  `LibroNoEncontradoError` (`excepciones.py`) en vez de devolver `None`.
- `esquemas.py` — modelos Pydantic de entrada/salida. `LibroActualizar` hereda de `LibroCrear`, así
  que `PUT /libros/{id}` es un reemplazo completo.
- `seguridad.py` — bcrypt para contraseñas, JWT HS256 de 30 min, `OAuth2PasswordBearer(tokenUrl="login")`.
- `api.py` — rutas. Traduce excepciones de dominio a HTTP: 404 (libro no existe), 400 (autor o
  editorial inexistente), 409 (borrar un libro con préstamos).

`main.py` es un script de demostración que siembra datos; no es idempotente (`Autor.nombre` es
unique), así que una segunda corrida contra la misma BD falla. `huella.py` es una demo suelta de bcrypt.

## Estado actual y trampas

- **Auth a medias:** `POST /login` emite el token, pero `seguridad.bibliotecario_actual` no está
  conectado a ninguna ruta: el CRUD de `/libros` es público. La API key de `api.py` está comentada.
- **Secretos todavía en el código** (`CLAVE_SECRETA`, credenciales de la BD): es deuda pendiente
  respecto a las reglas del proyecto, no un patrón a seguir.
- **Alembic:** `alembic/env.py` toma la URL de `basedatos.URL_BASE_DE_DATOS` (el `sqlalchemy.url` del
  `.ini` se ignora) y hace `import modelos` para que autogenerate vea las tablas; un modelo nuevo
  tiene que vivir en `modelos.py` o importarse ahí.
- **Antes de autogenerar, la BD debe estar en `head`.** La revisión `d70feb6fdb86` se generó contra
  una BD atrasada, recreaba las 5 tablas de `e2112d6bbbf7` y rompía `upgrade head` en una BD nueva;
  quedó vacía a propósito. Revisa cada migración generada; el chequeo rápido es que en
  `alembic upgrade head --sql` cada `CREATE TABLE` aparezca una sola vez.
