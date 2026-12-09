# Biblioteca Inadaptados

API REST de una biblioteca: catálogo de libros, autores y editoriales, préstamos a usuarios y
bibliotecarios que inician sesión con un token JWT. Se construye clase por clase en el curso de
Programación Orientada a Objetos 2026-2 de Instituto Inadaptados, con FastAPI, SQLAlchemy 2,
Alembic, PostgreSQL y pytest.

## Requisitos

- **Python 3.14** o más nuevo.
- **PostgreSQL** corriendo en tu computadora (o en Docker), con un usuario que pueda crear bases de
  datos. No hace falta crear ninguna base a mano: el proyecto las crea.

Funciona igual en Windows, macOS y Linux.

## Instalación en cuatro pasos

Desde la carpeta del proyecto (`biblioteca/`):

1. **Crea el entorno virtual.**
   ```bash
   python -m venv .venv          # en Windows también sirve: py -3.14 -m venv .venv
   ```
2. **Actívalo.** Hazlo cada vez que abras una terminal nueva para el proyecto.
   ```bash
   .venv\Scripts\activate        # Windows
   source .venv/bin/activate     # macOS y Linux
   ```
   Si PowerShell responde `running scripts is disabled on this system` (o "la ejecución de scripts
   está deshabilitada"), permite los scripts locales una sola vez y vuelve a activarlo:
   ```powershell
   Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
   ```
3. **Instala las dependencias.**
   ```bash
   python -m pip install -r backend/requirements.txt
   ```
4. **Configura `backend/.env`.** Copia `backend/.env.example` como `backend/.env` y cambia tres cosas:
   - el usuario y la contraseña de tu PostgreSQL en `URL_BASE_DE_DATOS` y `URL_BASE_DE_PRUEBAS`;
   - `CONTRASENA_BIBLIOTECARIA`, la contraseña con la que vas a iniciar sesión;
   - `CLAVE_SECRETA`: la plantilla trae `cambia-esto` y el programa no arranca con una clave de menos
     de 32 caracteres. Genera una y pégala:
     ```bash
     python -c "import secrets; print(secrets.token_urlsafe(48))"
     ```

   Si te saltas este paso, `iniciar.py` copia la plantilla por ti la primera vez, le genera la
   `CLAVE_SECRETA` y te avisa para que revises el resto del archivo.

## Cómo correrlo

Con el entorno virtual activado:

```bash
python iniciar.py
```

`iniciar.py` crea la base si no existe, le aplica las migraciones (`alembic upgrade head`), siembra
los datos de demo solo si está vacía y levanta la API:

| Dirección | Qué es |
|---|---|
| http://127.0.0.1:8000/salud | Responde si la API está viva |
| http://127.0.0.1:8000/docs | Documentación interactiva: ahí puedes probar cada ruta |
| http://127.0.0.1:8000/libros | El catálogo |

Se apaga con **Ctrl+C**.

Para empezar con una base limpia, borrando todos los datos de desarrollo (te pide que escribas el
nombre de la base para confirmar):

```bash
python iniciar.py --desde-cero
```

Para usar las rutas protegidas, inicia sesión en `/docs` (botón **Authorize**) con el
`CORREO_BIBLIOTECARIA` y la `CONTRASENA_BIBLIOTECARIA` de tu `.env`.

## Cómo probarlo

Con el entorno virtual activado, desde la raíz del proyecto:

```bash
python -m pytest backend
```

Las pruebas leen el mismo `backend/.env` del paso 4: sin él no corre ninguna y pytest te dice qué
variables faltan. Usan **su propia base** (`URL_BASE_DE_PRUEBAS`), nunca la de desarrollo. Antes de
la primera prueba, `backend/tests/conftest.py` la crea si no existe, le aplica las migraciones y la
siembra: no tienes que preparar nada. Puedes correrlas aunque la API esté arriba.

## Variables del `.env`

Viven en `backend/.env`. Ese archivo tiene secretos y **nunca se sube a git**; la plantilla es
`backend/.env.example`.

| Variable | Para qué sirve | Ejemplo |
|---|---|---|
| `URL_BASE_DE_DATOS` | Base de desarrollo, la que usa la API | `postgresql+psycopg://postgres:postgres@localhost:5432/biblioteca` |
| `URL_BASE_DE_PRUEBAS` | Base que usa pytest; tiene que ser otra base | `postgresql+psycopg://postgres:postgres@localhost:5432/biblioteca_pruebas` |
| `CLAVE_SECRETA` | Firma los tokens. Aleatoria, de al menos 32 caracteres | sale de `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `MINUTOS_VIGENCIA` | Minutos que dura un token antes de vencer | `30` |
| `CORREO_BIBLIOTECARIA` | Correo de la bibliotecaria que se siembra | `ximena@inadaptados.mx` |
| `CONTRASENA_BIBLIOTECARIA` | Su contraseña para iniciar sesión | la que tú elijas |
| `GEMINI_API_KEY` | Key de Gemini para el recomendador. **Opcional**: sin ella la API arranca y solo `/recomendaciones` responde 503 | la tuya (ver abajo) |
| `MODELO_GEMINI` | Modelo de Gemini que usa el recomendador | `gemini-3.5-flash-lite` |

Si falta una variable obligatoria o tiene un valor inválido, el programa no arranca y te dice cuál es.

### Cómo conseguir la key de Gemini

1. Entra a [Google AI Studio](https://aistudio.google.com/apikey) con tu cuenta de Google.
2. Da clic en **Create API key** y cópiala.
3. Pégala en `backend/.env` como `GEMINI_API_KEY=tu-key` y reinicia la API.

La key es tuya y es un secreto: va solo en `backend/.env`, nunca en el código, en una prueba ni en
un mensaje. Las pruebas no la necesitan: usan un recomendador falso y no gastan créditos.

## Estructura

```
biblioteca/
├── iniciar.py           prepara la base y levanta la API
├── README.md · CLAUDE.md · LICENSE · .gitignore
├── docs/
│   ├── arquitectura.md  cómo se conectan los módulos
│   ├── contrato-api.md  cada ruta, con ejemplos y mensajes de error exactos
│   ├── BACKLOG.md       pendientes de la entrega final, con su evidencia
│   └── PLAN.md          los pasos para resolverlos
└── backend/
    ├── app/             el código de la API
    │   ├── api.py           rutas de FastAPI
    │   ├── basedatos.py     motor, sesiones, y crear o borrar una base
    │   ├── catalogo.py      lógica de dominio de los libros
    │   ├── circulacion.py   préstamos y devoluciones
    │   ├── config.py        lee el .env con pydantic-settings
    │   ├── esquemas.py      modelos de Pydantic (entrada y salida)
    │   ├── excepciones.py   errores de dominio
    │   ├── ia.py            el recomendador: le pide a Gemini hasta 3 libros del catálogo
    │   ├── modelos.py       tablas de la base
    │   ├── seguridad.py     contraseñas con bcrypt y tokens JWT
    │   └── web/             el front: index.html, estilos.css y app.js
    ├── alembic/ · alembic.ini   migraciones del esquema
    ├── preparacion.py   crea, migra y siembra una base (lo usan iniciar.py y las pruebas)
    ├── semilla.py       los datos de demo
    ├── tests/           pruebas con pytest; conftest.py prepara la base de pruebas
    ├── requirements.txt
    └── .env.example
```

## Rutas

| Método | Ruta | ¿Pide token? |
|---|---|---|
| `GET` | `/salud` | No |
| `POST` | `/login` | No (es la que lo entrega) |
| `GET` | `/autores` | No |
| `GET` | `/editoriales` | No |
| `GET` | `/categorias` | No |
| `GET` | `/libros?skip=0&limit=10&autor_id=` | No |
| `GET` | `/libros/{id}` | No |
| `POST` | `/libros` | Sí |
| `PUT` | `/libros/{id}` | Sí |
| `DELETE` | `/libros/{id}` | Sí |
| `GET` | `/resenas?libro_id=` | No |
| `GET` | `/usuarios` | Sí (datos personales) |
| `GET` | `/prestamos?activos=` | Sí (datos personales) |
| `POST` | `/prestamos` | Sí |
| `PATCH` | `/prestamos/{id}/devolucion` | Sí |
| `GET` | `/bibliotecarios/yo` | Sí |
| `POST` | `/recomendaciones` | Sí |

El modelo tiene ocho entidades: `Autor`, `Editorial`, `Categoria`, `Libro`, `Usuario`, `Prestamo`,
`Resena` y `Bibliotecario`. Un préstamo sigue abierto mientras su `fecha_devolucion` sea nula; un libro
prestado no se vuelve a prestar hasta que se registra su devolución. Hay una sola bibliotecaria: la
siembra el `.env` y no hay ruta para crear otra.

En `/` está el front: abre <http://127.0.0.1:8000/> para ver el catálogo y entrar al panel con el
correo y la contraseña de la bibliotecaria del `.env`. Es HTML, CSS y JavaScript sin build, en
`backend/app/web/`, y FastAPI lo sirve con `StaticFiles`. Cada ruta con ejemplos y mensajes de error
exactos está en [docs/contrato-api.md](docs/contrato-api.md); cómo se conectan los módulos, en
[docs/arquitectura.md](docs/arquitectura.md).

## Licencia

[MIT](LICENSE): puedes usar, copiar, modificar y compartir este código, también en tus propios
proyectos, siempre que conserves el aviso de copyright.
