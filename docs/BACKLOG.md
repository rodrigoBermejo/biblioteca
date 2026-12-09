# Backlog — entrega final

Pendientes medidos el 2026-12-08 contra la lista de la entrega, sobre `main` en `678d295`.
El orden en que se resuelven está en [PLAN.md](PLAN.md).

**Prioridad.** P0: sin esto no se entrega. P1: se entrega, pero alguien que siga el README o lea la
documentación tropieza. P2: mejora que la lista no pide.
**Tamaño.** S: menos de 20 min · M: 20 a 45 min · L: más de 45 min (se parte en pasos).

**Estado de partida:** `pytest backend` → `35 passed`; `alembic heads` → `31404f4d27b2 (head)`, una
sola cabeza; `alembic check` → `No new upgrade operations detected.`

**Estado al cerrar (2026-12-09, rama `feat/entrega-final`):** todos los P0 y P1 resueltos.
`pytest backend` → `62 passed`; `alembic heads` → `c938ff71806f (head)`, una sola cabeza;
`alembic check` → `No new upgrade operations detected.` Queda abierto solo H12 (P2, fuera de la
entrega). Commits: H1 `c38ac9e`, H2 `00fa649`, H8 `aa75984`, H3 y H7 `cdf8e77`, H6 `d2f4638` y
`d8933f1`, H4 `72389fb`, H13 `b3dda74`; H5 se repartió entre esos pasos y H11 se fue documentando en
cada uno.

## Resumen

| ID | Prioridad | Título | Tamaño | Depende de | Paso |
|---|---|---|---|---|---|
| H1 | P0 | Falta la entidad `Categoria` | S | — | 1 · **resuelto** |
| H2 | P0 | `Libro` no tiene `categoria_id` | M | H1 | 2 · **resuelto** |
| H8 | P0 | El front no manda `categoria_id` al crear un libro | M | H2 | 3 · **resuelto** |
| H3 | P0 | `Prestamo` no tiene `fecha_devolucion` | S | — | 4 · **resuelto** |
| H7 | P0 | La semilla presta el mismo libro a dos personas a la vez | S | H3 | 4 · **resuelto** |
| H5 | P0 | Faltan GET de categorías, usuarios, préstamos, reseñas y bibliotecario | M | H1, H3, H4 | 1, 4, 7, 8 · **resuelto** |
| H6 | P0 | No se puede crear un préstamo ni registrar su devolución | L | H3 | 5, 6 · **resuelto** |
| H4 | P0 | Falta la entidad `Resena` | M | — | 7 · **resuelto** |
| H13 | P0 | "Un solo bibliotecario" no está protegido por ninguna prueba | S | — | 8 · **resuelto** |
| H14 | P1 | Un clon nuevo instala otra versión de `opentelemetry-api` y pytest sale con un warning | S | — | Fase 2 · **resuelto** |
| H10 | P1 | El README falla si se sigue al pie de la letra | S | — | Fase 2 · **resuelto** |
| H9 | P1 | pytest en un clon sin `backend/.env` no corre ninguna prueba | S | — | Fase 2 · **resuelto** |
| H11 | P1 | Contrato, arquitectura y CLAUDE.md sin las entidades nuevas | M | H1–H8 | cada paso y 9 · **resuelto** |
| H12 | P2 | Sin `POST /resenas` ni vista de préstamos en el front | L | H4, H6 | fuera de la entrega |


**Resueltos en Fase 2 (2026-12-09)** — H9, H10 y H14. Verificado en un clon nuevo con el README
corregido, seguido al pie de la letra: `opentelemetry-api` 1.45.3, `python -m pytest backend` →
`35 passed` sin warning, `python iniciar.py` levanta la API y `GET /salud`, `/libros`, `/autores`,
`/editoriales` y `/` → 200. El clon y sus bases `biblioteca_readme*` se borraron al terminar.

---

## H1 · Falta la entidad `Categoria` — P0 · S

- **Evidencia:** `backend/app/modelos.py` define seis clases (`Autor`, `Editorial`, `Libro`, `Usuario`,
  `Prestamo`, `Bibliotecario`); `grep -n "class " backend/app/modelos.py` no muestra `Categoria`.
- **Cómo resolverlo:**
  1. Clase `Categoria` (`categorias`: `id`, `nombre` `String(50)` único).
  2. `alembic revision --autogenerate -m "agrega categorias"`, revisar y aplicar.
  3. `CategoriaLeer` y `GET /categorias` público, ordenado por id.
  4. Semilla: Novela, Cuento y Ensayo si no hay ninguna.
  5. Prueba del listado ordenado.
- **Criterio de aceptación:** `pytest backend -k categorias` → `1 passed`;
  `curl.exe http://127.0.0.1:8000/categorias` → `[{"id":1,"nombre":"Novela"},...]`.
- **Depende de:** nada.

## H2 · `Libro` no tiene `categoria_id` — P0 · M

- **Evidencia:** `backend/app/modelos.py:36-45`: `Libro` tiene `autor_id` y `editorial_id`, nada más.
  La tabla ya tiene datos: `biblioteca` 4 libros, `biblioteca_pruebas` 3. Una columna obligatoria sin
  valor por omisión hace fallar la migración.
- **Cómo resolverlo:**
  1. `categoria_id` con `ForeignKey("categorias.id")` y la relación en los dos lados.
  2. Autogenerar la migración y **detenerse**: decidir valor por omisión o columna nula.
  3. Propuesta: columna nula → insertar "Sin categoría" → asignarla a los libros existentes →
     `NOT NULL`.
  4. `LibroCrear`/`LibroLeer` con `categoria_id`; 400 si la categoría no existe.
  5. Semilla y fixture `datos` con categoría; pruebas del 400 y del campo en la respuesta.
- **Criterio de aceptación:** `pytest backend` → `38 passed`; desde `backend/`, `alembic current`
  → la revisión nueva `(head)`; `alembic check` → `No new upgrade operations detected.`
- **Depende de:** H1.

## H8 · El front no manda `categoria_id` al crear un libro — P0 · M

- **Evidencia:** `backend/app/web/app.js:25`
  `const CAMPOS_DEL_LIBRO = ["nombre", "autor_id", "editorial_id"];` y `app.js:599-601` arma el cuerpo
  solo con esos tres. En cuanto H2 vuelva obligatorio `categoria_id`, el alta del panel responde 422.
- **Cómo resolverlo:**
  1. `select` de categoría en el formulario (`index.html`, junto a Autor y Editorial).
  2. Cargar `/categorias` con los auxiliares (`app.js:141`).
  3. Mandar `categoria_id` en el cuerpo y mostrar la categoría en el detalle.
  4. Probar en el navegador alta, edición y detalle.
- **Criterio de aceptación:** en `http://127.0.0.1:8000/#/panel` se crea un libro con categoría y su
  detalle la muestra; la consola del navegador no tiene errores.
- **Depende de:** H2.

## H3 · `Prestamo` no tiene `fecha_devolucion` — P0 · S

- **Evidencia:** `backend/app/modelos.py:82-89`: solo `fecha_inicio` y `fecha_entrega`. Hay 3
  préstamos en cada base; como la columna nueva es nula, no hace falta valor por omisión.
- **Cómo resolverlo:**
  1. `fecha_devolucion: Mapped[date | None]`.
  2. Autogenerar: un solo `add_column` con `nullable=True`.
  3. `PrestamoLeer` con el campo.
- **Criterio de aceptación:** `pytest backend` → `42 passed` (con H5 de usuarios y préstamos);
  `alembic check` limpio.
- **Depende de:** nada.

## H7 · La semilla presta el mismo libro a dos personas a la vez — P0 · S

- **Evidencia:** `backend/semilla.py:33` presta Pedro Páramo a Karla y `semilla.py:35` a Beto, los
  dos sin devolver. En cuanto exista la regla "un libro prestado no se presta otra vez" (H6), los
  datos de demo la contradicen.
- **Cómo resolverlo:**
  1. El préstamo de Beto se siembra ya devuelto (`fecha_inicio`, `fecha_entrega` y
     `fecha_devolucion` en el pasado).
  2. Prueba: en la base sembrada ningún libro tiene más de un préstamo activo.
  3. La base de desarrollo ya sembrada conserva el dato viejo: solo se corrige con
     `iniciar.py --desde-cero`, y eso lo decide Rodrigo.
- **Criterio de aceptación:** `GET /prestamos?activos=true` con token, en una base recién creada, no
  repite ningún `libro_id`.
- **Depende de:** H3.

## H5 · Faltan GET de varias entidades — P0 · M

- **Evidencia:** las rutas GET de `backend/app/api.py` son `/salud` (49), `/libros` (70),
  `/libros/{libro_id}` (83), `/autores` (166) y `/editoriales` (171). No hay GET de `Categoria`,
  `Usuario`, `Prestamo`, `Resena` ni `Bibliotecario`.
- **Decisión de Rodrigo (2026-12-08):** las de datos personales piden token: `/usuarios`, `/prestamos`
  y `/bibliotecarios/yo`. `/categorias` y `/resenas` son públicas, como `/autores`.
- **Cómo resolverlo:**
  1. `GET /categorias` (paso 1).
  2. `GET /usuarios` y `GET /prestamos?activos=` con token (paso 4).
  3. `GET /resenas?libro_id=` (paso 7).
  4. `GET /bibliotecarios/yo` con token, sin `contrasena_hash` (paso 8).
  5. Una prueba por ruta, y una de 401 en las que piden token.
- **Criterio de aceptación:** `curl.exe` a cada ruta responde 200 (con token donde lo pide) y `401`
  sin token en las protegidas.
- **Depende de:** H1, H3, H4.

## H6 · No se puede crear un préstamo ni registrar su devolución — P0 · L

- **Evidencia:** ninguna ruta de `backend/app/api.py` empieza con `/prestamos`. La única forma de crear
  un préstamo hoy es la semilla.
- **Cómo resolverlo:** (L: se parte en los pasos 5 y 6)
  1. Clase de dominio `Circulacion(sesion)` en `backend/app/circulacion.py`, como `Catalogo`.
  2. `prestar()`: usuario y libro existen (si no, 400), el libro no está prestado (si no, 409).
  3. `POST /prestamos` con token; `fecha_entrega` posterior a hoy (si no, 422).
  4. `devolver()`: el préstamo existe (si no, 404) y no se devolvió antes (si no, 409).
  5. `PATCH /prestamos/{id}/devolucion` con token.
  6. Pruebas de cada código de respuesta y de que un libro devuelto se vuelve a prestar.
- **Criterio de aceptación:** `pytest backend` → `54 passed`; con token, `POST /prestamos` → 201 y
  `PATCH /prestamos/{id}/devolucion` → 200 con `fecha_devolucion` de hoy; repetir el PATCH → 409.
- **Depende de:** H3.

## H4 · Falta la entidad `Resena` — P0 · M

- **Evidencia:** no hay clase `Resena` en `backend/app/modelos.py` ni tabla `resenas` en ninguna
  migración (`backend/alembic/versions/` tiene dos archivos: `e2112d6bbbf7` y `31404f4d27b2`).
- **Cómo resolverlo:**
  1. `Resena`: `usuario_id`, `libro_id`, `calificacion` 1–5 (`CheckConstraint`), `comentario`
     `String(500)`, `fecha`.
  2. Autogenerar y revisar que trae el `CheckConstraint`.
  3. `ResenaLeer` y `GET /resenas?libro_id=`.
  4. Semilla con dos reseñas si no hay ninguna.
  5. Pruebas: filtro por libro; la base rechaza una calificación de 6.
- **Criterio de aceptación:** `pytest backend` → `58 passed`; `curl.exe
  "http://127.0.0.1:8000/resenas?libro_id=1"` → solo reseñas de ese libro.
- **Depende de:** nada (se hace después de H6 para no mezclar migraciones).

## H13 · "Un solo bibliotecario" no está protegido por ninguna prueba — P0 · S

- **Evidencia:** el modelo (`backend/app/modelos.py:98-105`) acepta varias filas; hoy hay una sola
  porque la semilla siembra una (`backend/semilla.py:48-73`) y no existe ruta para crear otra. Ninguna
  prueba lo verifica.
- **Decisión de Rodrigo (2026-12-08):** se cumple por diseño (sin ruta para crear bibliotecarios) y
  una prueba lo protege; no se agrega una restricción en la base. El fixture `datos` sigue creando su
  bibliotecaria de pruebas dentro de su transacción.
- **Cómo resolverlo:**
  1. Prueba que cuenta los bibliotecarios en la base de pruebas sembrada, sin el fixture `datos` → 1.
  2. Documentarlo en el contrato y en el README.
- **Criterio de aceptación:** `pytest backend -k bibliotecario` incluye esa prueba en verde.
- **Depende de:** nada.

## H14 · Un clon nuevo instala otra versión de `opentelemetry-api` — P1 · S

- **Evidencia:** `requirements.txt` fija `fastapi==0.162.0`, pero no fija `opentelemetry-api`, que
  `fastapi` jala como dependencia (`pip show opentelemetry-api` → `Required-by: fastapi`). En el
  entorno de desarrollo quedó `1.45.3`; en un clon instalado hoy, `1.46.1`. Con esa versión,
  `pytest backend` → `35 passed, 1 warning`: `DeprecationWarning: The opentelemetry._logs module is
  deprecated since version 1.46.0` desde `fastapi\telemetry\_api.py:10`. El entorno de desarrollo no
  muestra el warning: los dos entornos ya no son iguales.
- **Cómo resolverlo:**
  1. Fijar `opentelemetry-api==1.45.3` en `backend/requirements.txt`, la versión con la que corre el
     proyecto hoy, con un comentario que explique por qué.
  2. No silenciar el warning en `pytest.ini`: se deja de ver porque se arregla la causa.
  3. Reinstalar en el clon y volver a correr pytest.
- **Criterio de aceptación:** en un clon nuevo, `python -m pytest backend` → `35 passed` sin
  `warning`.
- **Depende de:** nada.

## H10 · El README falla si se sigue al pie de la letra — P1 · S

Medido siguiéndolo en un clon limpio (`git clone . "$env:TEMP\biblioteca-readme"`, bases
`biblioteca_readme` y `biblioteca_readme_pruebas`) en PowerShell:

- **Evidencia:**
  1. Paso 4 dice "copia `.env.example` como `.env` y pon el usuario y la contraseña". Hecho eso,
     `python iniciar.py` → `ERROR: ... faltan o tienen un valor inválido estas variables:
     CLAVE_SECRETA` (la plantilla trae `CLAVE_SECRETA=cambia-esto`, de 11 caracteres; el mínimo es 32).
     El paso no dice que hay que generarla.
  2. Paso 2, `.venv\Scripts\activate` en PowerShell con la política por omisión de Windows
     (`-ExecutionPolicy Restricted`) → `Activate.ps1 cannot be loaded because running scripts is
     disabled on this system`. El README no dice qué hacer.
  3. `README.md:111-112`, la estructura lista `docs/arquitectura.md` pero no `docs/contrato-api.md`.
- **Cómo resolverlo:**
  1. Paso 4: generar `CLAVE_SECRETA` con el comando de la tabla, o saltarse el paso y dejar que
     `iniciar.py` lo haga.
  2. Nota para PowerShell: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` una sola vez.
  3. Agregar `contrato-api.md` (y `BACKLOG.md`, `PLAN.md`) a la estructura.
- **Criterio de aceptación:** en un clon nuevo, siguiendo el README sin improvisar, `python iniciar.py`
  levanta la API y `curl.exe http://127.0.0.1:8000/salud` → `{"mensaje":"Biblioteca Inadaptados, en
  línea"}`.
- **Depende de:** nada.

## H9 · pytest en un clon sin `backend/.env` no corre ninguna prueba — P1 · S

- **Evidencia:** en el clon, sin `backend/.env`: `python -m pytest backend` → sale con código 4 y
  `RuntimeError: Revisa ...\backend\.env: faltan o tienen un valor inválido estas variables:
  CLAVE_SECRETA, CONTRASENA_BIBLIOTECARIA, CORREO_BIBLIOTECARIA, MINUTOS_VIGENCIA, URL_BASE_DE_DATOS,
  URL_BASE_DE_PRUEBAS`. El mensaje es claro, pero el README no dice que pytest necesita el `.env`.
- **Cómo resolverlo:**
  1. En "Cómo probarlo", decir que las pruebas usan el mismo `backend/.env` (paso 4 o el primer
     `python iniciar.py`).
  2. No se genera un `.env` desde las pruebas: tiene secretos y lo decide quien instala.
- **Criterio de aceptación:** el README, seguido en orden, nunca llega a pytest sin `.env`.
- **Depende de:** H10.

## H11 · Contrato, arquitectura y CLAUDE.md sin las entidades nuevas — P1 · M

- **Evidencia:** `docs/contrato-api.md:28-39` (tabla de endpoints) y `docs/arquitectura.md:11`
  (`modelos.py  Autor, Editorial, Libro, Usuario, Prestamo, Bibliotecario`) describen el estado de hoy.
  CLAUDE.md pide actualizar el contrato cada vez que cambia una ruta.
- **Cómo resolverlo:**
  1. Cada paso actualiza el contrato de sus rutas.
  2. El paso 9 actualiza arquitectura, CLAUDE.md y la tabla de rutas del README.
  3. Releer cada documento contra el código.
- **Criterio de aceptación:** cada ruta de `GET /openapi.json` aparece en `docs/contrato-api.md`.
- **Depende de:** H1–H8.

## H12 · Sin `POST /resenas` ni vista de préstamos en el front — P2 · L

- **Evidencia:** la lista de la entrega pide un GET por entidad y préstamos con devolución, no altas de
  reseñas ni pantallas de préstamos.
- **Cómo resolverlo (si se retoma):**
  1. `POST /resenas` con token, validando calificación 1–5 en Pydantic y en la base.
  2. Vista "Préstamos" en el panel: activos, prestar y devolver.
  3. Filtro por categoría en el catálogo.
- **Criterio de aceptación:** pendiente de definir si se retoma.
- **Depende de:** H4, H6.

## H15 · La regla "un libro no se presta dos veces" la cuida la API, no la base — P2 · S

- **Evidencia:** `Circulacion.prestar()` revisa que no haya un préstamo abierto antes de crear otro
  (`backend/app/circulacion.py`). Dos peticiones exactamente al mismo tiempo podrían pasar las dos esa
  revisión. Con una sola bibliotecaria en el mostrador es improbable, pero la base no lo impide.
- **Por qué no se hizo:** la forma segura es un índice único parcial
  (`CREATE UNIQUE INDEX ... ON prestamos (libro_id) WHERE fecha_devolucion IS NULL`), y la base de
  desarrollo de Rodrigo todavía tiene a Pedro Páramo con dos préstamos abiertos (datos sembrados antes
  de la regla): esa migración fallaría ahí. Arreglar esos datos es decisión de Rodrigo (H16).
- **Cómo resolverlo:** después de H16, migración con el índice parcial y una prueba que intente
  insertar dos préstamos abiertos del mismo libro y espere `IntegrityError`.
- **Depende de:** H16.

## H16 · La base de desarrollo conserva datos de antes de las reglas nuevas — P2 · S

- **Evidencia (medido el 2026-12-09):** en `biblioteca`, Pedro Páramo tiene dos préstamos sin
  `fecha_devolucion` (Karla y Beto), y hay un libro id 5 "Libro de prueba del front (2a ed.)" creado al
  probar el front; los 4 libros que existían antes del paso 2 quedaron en la categoría "Sin categoría".
  Una base nueva (clon o `--desde-cero`) ya sale bien: el préstamo de Beto devuelto y cada libro en su
  categoría.
- **Cómo resolverlo:** `python iniciar.py --desde-cero` (borra y vuelve a sembrar la base de
  desarrollo; pide escribir su nombre). Es decisión de Rodrigo: borra lo que haya capturado a mano.
- **Depende de:** nada.
