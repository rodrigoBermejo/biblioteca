# Plan de trabajo — entrega final

Cada paso dura 45 minutos o menos, se hace solo con el OK del anterior y deja la suite en verde.
Los pendientes que resuelve cada paso están en [BACKLOG.md](BACKLOG.md).

**Dónde se trabaja:** en la carpeta del proyecto, rama `feat/entrega-final` (nunca directo en
`main`). Los comandos de comprobación se corren desde la raíz con el Python del entorno virtual:

```powershell
$py = ".venv\Scripts\python.exe"
& $py -m pytest backend
```

**Reglas de cada paso que cambia el modelo**, en este orden: modelo → migración con
`alembic revision --autogenerate` (se revisa antes de aplicarla: cada `CREATE TABLE` una sola vez) →
esquemas → rutas → pruebas → docs (`docs/contrato-api.md` si cambia una ruta). Si la tabla ya tiene
datos y la columna nueva es obligatoria, **se detiene ahí** y se decide un valor por omisión o que sea
nula.

**Número de pruebas:** hoy son 35. Cada paso dice cuántas deben salir al terminarlo.

---

## Paso 1 · Categorías

- **Objetivo:** existe la entidad `Categoria` y se puede leer con `GET /categorias`.
- **Concepto del curso:** una clase de Python mapeada a una tabla (ORM) y su migración autogenerada.
- **Archivos:** `backend/app/modelos.py`, `backend/alembic/versions/<nueva>_agrega_categorias.py`,
  `backend/app/esquemas.py`, `backend/app/api.py`, `backend/semilla.py`, `backend/tests/test_api.py`,
  `docs/contrato-api.md`.

1. En `modelos.py`, clase `Categoria` con `__tablename__ = "categorias"`, `id` y `nombre`
   (`String(50)`, único), igual que `Autor`.
2. Desde `backend/`: `alembic revision --autogenerate -m "agrega categorias"`. Revisar que solo crea
   `categorias`. Aplicarla con `alembic upgrade head`.
3. En `esquemas.py`, `CategoriaLeer` (`id`, `nombre`, `from_attributes=True`).
4. En `api.py`, `GET /categorias` público, ordenado por id, antes del `app.mount`.
5. En `semilla.py`, `sembrar_categorias(sesion)`: Novela, Cuento y Ensayo, solo si no hay ninguna.
6. Prueba: `test_listar_categorias_sin_token_responde_200_ordenadas_por_id` (mismo truco del
   renombrado que usan autores y editoriales).

- **Comprobación:** `& $py -m pytest backend` → `36 passed`. `curl.exe http://127.0.0.1:8000/categorias`
  con la API arriba → lista con Novela, Cuento, Ensayo.
- **Commit:** `feat: entidad Categoria con GET /categorias`

## Paso 2 · Cada libro tiene categoría

- **Objetivo:** `Libro.categoria_id` obligatorio, validado al crear y editar.
- **Concepto del curso:** relación 1:N (`ForeignKey` + `relationship`) y migración con datos.
- **Archivos:** `modelos.py`, `alembic/versions/<nueva>_libro_con_categoria.py`, `esquemas.py`,
  `api.py`, `catalogo.py`, `semilla.py`, `tests/test_api.py`, `docs/contrato-api.md`.

1. En `Libro`: `categoria_id: Mapped[int] = mapped_column(ForeignKey("categorias.id"))` y la relación
   `categoria`; en `Categoria`, `libros` con `back_populates`.
2. `alembic revision --autogenerate -m "libro con categoria"`. **PARADA:** la base de desarrollo tiene
   4 libros y la de pruebas 3; una columna `NOT NULL` sin valor rompe la migración. Se decide con
   Rodrigo. Propuesta: editar la migración a mano en tres movimientos — agregar la columna nula,
   insertar la categoría "Sin categoría" y asignársela a los libros que ya existen, y luego volverla
   `NOT NULL`. El `downgrade` quita la columna y esa categoría.
3. `LibroCrear` y `LibroLeer` con `categoria_id` (`ge=1`). `revisar_referencias` responde 400
   `No existe una categoría con ese id: N`. `Catalogo.agregar_libro` recibe `categoria_id`.
4. Semilla: cada libro de demo con su categoría (Pedro Páramo → Novela, El llano en llamas → Cuento,
   Los recuerdos del porvenir → Novela).
5. Fixture `datos`: crea una categoría de pruebas y devuelve su `categoria_id`. Es un dato nuevo que
   ahora pide el cuerpo; ninguna aserción cambia.
6. Pruebas nuevas: crear un libro con categoría inexistente → 400 con su mensaje; `GET /libros/{id}`
   trae `categoria_id`.

- **Comprobación:** `& $py -m pytest backend` → `38 passed`. Desde `backend/`:
  `..\.venv\Scripts\alembic.exe current` → la revisión nueva con `(head)`.
- **Commit:** `feat: categoria_id obligatorio en Libro, con migración de los libros existentes`

## Paso 3 · El front pide la categoría

- **Objetivo:** el panel vuelve a poder crear y editar libros, ahora eligiendo categoría.
- **Concepto del curso:** el front como cliente que respeta el contrato de la API.
- **Archivos:** `backend/app/web/index.html`, `backend/app/web/app.js`.

1. `index.html`: un `<select id="campo-categoria_id">` con su `label` y su `error-categoria_id`, junto
   a Autor y Editorial; en el detalle, un `<dd id="detalle-categoria">`.
2. `app.js`: cargar `/categorias` con `/autores` y `/editoriales` (línea 141), agregar `categoria_id`
   a `CAMPOS_DEL_LIBRO` (línea 25) y a las etiquetas (línea 18), llenar el select y mandarlo en el
   cuerpo (línea 600), mostrarlo en el detalle (línea 396).
3. Probar en el navegador: catálogo, detalle, login, alta con y sin categoría, edición.

- **Comprobación:** `& $py -m pytest backend` → `38 passed` (no cambia). En
  `http://127.0.0.1:8000/#/panel`, crear un libro eligiendo categoría → aparece en la lista; abrir su
  detalle → muestra la categoría.
- **Commit:** `feat(front): elegir y mostrar la categoría de un libro`

## Paso 4 · Devoluciones en el modelo, y GET de usuarios y préstamos

- **Objetivo:** `Prestamo.fecha_devolucion` (nula mientras no se devuelve) y lectura de usuarios y
  préstamos con token.
- **Concepto del curso:** atributo opcional (`Mapped[date | None]`): `None` significa "sigue prestado".
- **Archivos:** `modelos.py`, `alembic/versions/<nueva>_prestamo_con_fecha_devolucion.py`,
  `esquemas.py`, `api.py`, `semilla.py`, `tests/test_api.py`, `docs/contrato-api.md`.

1. `fecha_devolucion: Mapped[date | None]`. Autogenerar: debe salir un solo `add_column` con
   `nullable=True` (los 3 préstamos que ya existen quedan "sin devolver"; no hay parada).
2. `UsuarioLeer` y `PrestamoLeer`.
3. `GET /usuarios` y `GET /prestamos` (este con `?activos=true` opcional), los dos con
   `Depends(bibliotecario_actual)` porque traen datos personales.
4. Semilla: el préstamo de Beto ya devuelto, para que Pedro Páramo no esté prestado a dos personas a
   la vez.
5. Pruebas: `GET /usuarios` y `GET /prestamos` sin token → 401 (2 casos); con token → 200; `GET /prestamos?activos=true` no trae
   los devueltos.

- **Comprobación:** `& $py -m pytest backend` → `42 passed`.
- **Commit:** `feat: fecha_devolucion en Prestamo y GET de usuarios y préstamos con token`

## Paso 5 · Prestar un libro

- **Objetivo:** `POST /prestamos` crea un préstamo respetando las reglas del mostrador.
- **Concepto del curso:** encapsulamiento — una clase de dominio `Circulacion(sesion)`, como
  `Catalogo`, que lanza excepciones propias en vez de devolver `None`.
- **Archivos:** `backend/app/circulacion.py` (nuevo), `excepciones.py`, `esquemas.py`, `api.py`,
  `tests/test_api.py`, `docs/contrato-api.md`, `docs/arquitectura.md`.

1. Excepciones: `UsuarioNoEncontradoError`, `LibroPrestadoError`.
2. `Circulacion.prestar(usuario_id, libro_id, fecha_entrega)`: el usuario y el libro existen, el libro
   no tiene un préstamo sin `fecha_devolucion`.
3. `PrestamoCrear` (`usuario_id`, `libro_id`, `fecha_entrega` posterior a hoy → si no, 422).
4. `POST /prestamos` con token: 201; usuario o libro inexistente → 400; libro prestado → 409.
5. Pruebas: crear → 201; sin token → 401; usuario o libro inexistente → 400 (2 pruebas); libro ya
   prestado → 409; `fecha_entrega` hoy o ayer → 422 (2 casos).

- **Comprobación:** `& $py -m pytest backend` → `49 passed`. Con la API arriba y un token:
  `curl.exe -X POST http://127.0.0.1:8000/prestamos -H "Authorization: Bearer TOKEN" -H "Content-Type: application/json" -d '{\"usuario_id\":2,\"libro_id\":2,\"fecha_entrega\":\"2026-12-31\"}'`
  → 201.
- **Commit:** `feat: POST /prestamos con la clase Circulacion`

## Paso 6 · Registrar la devolución

- **Objetivo:** `PATCH /prestamos/{id}/devolucion` marca la fecha de hoy.
- **Concepto del curso:** el estado de un objeto cambia por un método suyo, no desde afuera.
- **Archivos:** `circulacion.py`, `excepciones.py`, `api.py`, `tests/test_api.py`, `docs/contrato-api.md`.

1. Excepciones: `PrestamoNoEncontradoError`, `PrestamoYaDevueltoError`.
2. `Circulacion.devolver(prestamo_id)` pone `fecha_devolucion = date.today()`.
3. Ruta con token: 200 con el préstamo; no existe → 404; ya devuelto → 409.
4. Pruebas: devolver → 200 con la fecha de hoy; sin token → 401; devolver dos veces → 409; préstamo inexistente → 404;
   tras devolverlo, el mismo libro se puede volver a prestar → 201.

- **Comprobación:** `& $py -m pytest backend` → `54 passed`.
- **Commit:** `feat: registrar la devolución de un préstamo`

## Paso 7 · Reseñas

- **Objetivo:** existe `Resena` (un usuario califica un libro) y se lee con `GET /resenas`.
- **Concepto del curso:** una tabla intermedia con datos propios (como `Prestamo`) y una regla que
  vive en la base (`CheckConstraint` de 1 a 5).
- **Archivos:** `modelos.py`, `alembic/versions/<nueva>_agrega_resenas.py`, `esquemas.py`, `api.py`,
  `semilla.py`, `tests/test_api.py`, `docs/contrato-api.md`.

1. `Resena`: `usuario_id`, `libro_id`, `calificacion` (1 a 5, `CheckConstraint`), `comentario`
   (`String(500)`), `fecha` (hoy por omisión).
2. Autogenerar y revisar que la migración trae el `CheckConstraint`; si no, agregarlo a mano.
3. `ResenaLeer`; `GET /resenas` público con `?libro_id=` opcional, ordenado por id.
4. Semilla: dos reseñas, solo si no hay ninguna.
5. Pruebas: filtro por `libro_id`; la base rechaza una calificación de 0 o de 6 (`IntegrityError`, 2
   casos); borrar un libro con reseñas → 204 y se las lleva (`ON DELETE CASCADE` en la llave foránea:
   sin él, borrar un libro reseñado respondería 500).

- **Comprobación:** `& $py -m pytest backend` → `58 passed`.
- **Commit:** `feat: entidad Resena con GET /resenas`

## Paso 8 · El bibliotecario

- **Objetivo:** un GET para la entidad `Bibliotecario` y la regla "uno solo" protegida por una prueba.
- **Concepto del curso:** reutilizar la dependencia `bibliotecario_actual` (el gafete) como dato.
- **Archivos:** `esquemas.py`, `api.py`, `tests/test_api.py`, `docs/contrato-api.md`.

1. `BibliotecarioLeer` sin `contrasena_hash` (`id`, `nombre`, `turno`, `correo`).
2. `GET /bibliotecarios/yo` con token: devuelve al que inició sesión.
3. Semilla: si el `.env` cambia de correo, `sembrar_bibliotecaria` actualiza a la bibliotecaria que ya
   existe en vez de crear una segunda.
4. Pruebas: sin token → 401; con token → 200 y la respuesta no trae `contrasena_hash`; la base de
   pruebas, recién sembrada y sin el fixture `datos`, tiene exactamente 1 bibliotecario; cambiar el
   correo del `.env` y volver a sembrar no crea otra.

- **Comprobación:** `& $py -m pytest backend` → `62 passed`.
- **Commit:** `feat: GET /bibliotecarios/yo y prueba del bibliotecario único`

## Paso 9 · Documentación y cierre

- **Objetivo:** README, contrato, arquitectura y CLAUDE.md dicen exactamente lo que hace el código.
- **Archivos:** `README.md`, `docs/contrato-api.md`, `docs/arquitectura.md`, `CLAUDE.md`,
  `docs/BACKLOG.md`.

1. Tabla de rutas y estructura del README con todo lo nuevo.
2. Arquitectura: `circulacion.py` y los modelos nuevos en la cadena.
3. CLAUDE.md: entidades y rutas nuevas.
4. BACKLOG: marcar lo resuelto.
5. Recorrer la lista de la entrega desde un clon limpio (bases `biblioteca_readme*`).

- **Comprobación:** `& $py -m pytest backend` → `62 passed`; `alembic heads` → una sola cabeza;
  `alembic check` → `No new upgrade operations detected.`
- **Commit:** `docs: README, contrato y arquitectura de la entrega final`
