# Biblioteca Inadaptados

API REST de una biblioteca: catálogo de libros, autores y editoriales, préstamos a usuarios y
bibliotecarios que inician sesión con JWT. Se construye clase por clase en el curso de Programación
Orientada a Objetos 2026-2 de Instituto Inadaptados.

Hecha con FastAPI, SQLAlchemy 2, Alembic, PostgreSQL y pytest, sobre Python 3.14.

## Estructura

```
biblioteca/
├── CLAUDE.md            instrucciones para el agente
├── README.md            este archivo
├── docs/
│   └── arquitectura.md  cómo se conectan los módulos y qué hace cada ruta
└── backend/
    ├── app/             el código de la API (paquete de Python)
    │   ├── api.py           rutas de FastAPI
    │   ├── basedatos.py     motor, sesiones y Base de SQLAlchemy
    │   ├── catalogo.py      lógica de dominio de los libros
    │   ├── configuracion.py lee las variables de .env
    │   ├── esquemas.py      modelos de Pydantic (entrada y salida)
    │   ├── excepciones.py   errores de dominio
    │   ├── modelos.py       tablas de la base
    │   └── seguridad.py     contraseñas con bcrypt y tokens JWT
    ├── alembic/         migraciones del esquema
    ├── alembic.ini
    ├── semilla.py       siembra el catálogo de demo y a la bibliotecaria Ximena
    ├── tests/           pruebas con pytest
    ├── pytest.ini
    ├── requirements.txt
    └── .env.example     plantilla de las variables secretas
```

## Cómo correrla

Necesitas Python 3.14 y un PostgreSQL en `localhost:5432` (en clase usamos el contenedor de Docker
`dbs-postgres`). Todos los comandos se corren **desde `backend/`**.

```bash
cd backend

# 1. Entorno virtual y dependencias
py -3.14 -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt

# 2. Variables secretas: copia la plantilla y llena los tres valores
cp .env.example .env

# 3. Crea las tablas
.venv/Scripts/alembic.exe upgrade head

# 4. Siembra los datos de demo (se puede repetir sin duplicar nada)
.venv/Scripts/python.exe semilla.py

# 5. Levanta la API; la documentación interactiva queda en http://127.0.0.1:8000/docs
.venv/Scripts/python.exe -m uvicorn app.api:app --reload
```

## Pruebas

```bash
cd backend
.venv/Scripts/python.exe -m pytest
```

Las pruebas usan la base real, pero cada una trabaja dentro de una transacción que se deshace al
terminar: la base queda como estaba.

## Rutas

| Método | Ruta | ¿Pide token? |
|---|---|---|
| `GET` | `/` | No |
| `POST` | `/login` | No (es la que lo entrega) |
| `GET` | `/libros?skip=0&limit=10&autor_id=` | No |
| `GET` | `/libros/{id}` | No |
| `POST` | `/libros` | Sí |
| `PUT` | `/libros/{id}` | Sí |
| `DELETE` | `/libros/{id}` | Sí |

El detalle de cada módulo y de los códigos de error está en [docs/arquitectura.md](docs/arquitectura.md).
