# Arquitectura

Todo el código de la API vive en el paquete `backend/app/`. Cada módulo solo importa a los que están
debajo de él en esta cadena:

```
config.py             lee .env
      │
basedatos.py          motor, Sesion, Base, obtener_sesion()
      │
modelos.py            Autor, Editorial, Categoria, Libro, Usuario, Prestamo, Resena, Bibliotecario
      │
      ├── catalogo.py     Catalogo(sesion): lógica de los libros   (usa excepciones.py)
      ├── circulacion.py  Circulacion(sesion): prestar y devolver   (usa excepciones.py)
      ├── esquemas.py     LibroCrear, LibroActualizar, LibroLeer, AutorLeer, EditorialLeer,
      │                   CategoriaLeer, UsuarioLeer, PrestamoCrear, PrestamoLeer, ResenaLeer,
      │                   BibliotecarioLeer,
      │                   PedidoDeRecomendacion, RecomendacionLeer, Token
      ├── ia.py           recomendar(gusto, libros): le pide a Gemini hasta 3 libros
      └── seguridad.py    bcrypt, JWT y el "gafete" bibliotecario_actual
      │
api.py                las rutas de FastAPI, y al final el front (web/) montado en /
```

Fuera del paquete, en `backend/`, hay cosas que también lo usan:

- `semilla.py` — los datos de demo. `sembrar(sesion)` siembra las categorías que falten, el catálogo
  (con usuarios y préstamos) solo si no hay libros, dos reseñas solo si no hay ninguna, y a la
  bibliotecaria del `.env`. Hay una sola bibliotecaria: si el correo del `.env` cambia, se actualiza la
  que ya existe en vez de crear otra; si cambia la contraseña, se actualiza su hash.
- `preparacion.py` — `preparar_base(url)`: crea la base si falta, le aplica las migraciones y la
  siembra. Lo usan `iniciar.py` (con la base de desarrollo) y `tests/conftest.py` (con la de pruebas).
- `alembic/env.py` — las migraciones, que necesitan ver `app.modelos`.
- `tests/` — las pruebas.

Y en la raíz, `iniciar.py` junta todo: revisa el `.env`, prepara la base y levanta uvicorn.

## Las dos bases

| Base | Variable | La usa |
|---|---|---|
| Desarrollo (`biblioteca`) | `URL_BASE_DE_DATOS` | la API, `iniciar.py`, `semilla.py` y `alembic` desde la terminal |
| Pruebas (`biblioteca_pruebas`) | `URL_BASE_DE_PRUEBAS` | pytest, a través de `tests/conftest.py` |

Cada prueba trabaja dentro de una transacción que se deshace al terminar, así que la base de pruebas
solo conserva lo sembrado. Si las dos URL apuntan a la misma base, pytest se niega a correr.

## Qué hace cada módulo

- **`config.py`** — la clase `Configuracion` hereda de `BaseSettings` (pydantic-settings) y lee
  `backend/.env`. Cada variable tiene tipo: `MINUTOS_VIGENCIA` tiene que ser un número y
  `CLAVE_SECRETA` medir al menos 32 caracteres. Si algo falta o está mal, truena diciendo qué
  variable revisar. El resto del código usa el objeto `configuracion`; ningún secreto está escrito
  en el código.
- **`basedatos.py`** — crea el motor de SQLAlchemy, la fábrica de sesiones `Sesion` y la clase `Base`
  de la que heredan los modelos. `obtener_sesion()` abre una sesión por cada petición y la cierra al
  terminar; FastAPI la inyecta con `Depends`. También sabe crear una base (`crear_base_si_no_existe`)
  y borrarla (`borrar_base`, que nunca toca las bases del sistema de PostgreSQL).
- **`modelos.py`** — las tablas. Un `Prestamo` une a un `Usuario` con un `Libro`; las listas
  `usuario.libros` y `libro.usuarios` son de solo lectura, así que un préstamo se crea instanciando
  `Prestamo`. `fecha_devolucion` vale `None` mientras el libro siga prestado, y el método
  `Prestamo.devolver()` es lo único que la llena. Una `Resena` también une a un usuario con un libro,
  con datos propios: la calificación (la base solo acepta de 1 a 5, con un `CheckConstraint`), un
  comentario y la fecha. Las reseñas se borran junto con su libro: lo hace la base, con
  `ON DELETE CASCADE` en `resenas.libro_id`.
- **`catalogo.py`** — la clase `Catalogo` agrega, lista, busca y cuenta libros. Si un libro no existe lanza
  `LibroNoEncontradoError` en vez de devolver `None`.
- **`circulacion.py`** — la clase `Circulacion`, el mostrador de préstamos, con el mismo patrón que
  `Catalogo`. `prestar()` revisa que el usuario y el libro existan y que el libro no tenga un préstamo
  sin devolver (`fecha_devolucion` nula); si algo falla lanza `UsuarioNoEncontradoError`,
  `LibroNoEncontradoError` o `LibroPrestadoError`, y la API las traduce a 400 y 409. `devolver()` busca
  el préstamo (`PrestamoNoEncontradoError` → 404) y le pide a ese `Prestamo` que se devuelva: el método
  `Prestamo.devolver()` pone la fecha de hoy, o lanza `PrestamoYaDevueltoError` (→ 409) si ya la tenía.
- **`esquemas.py`** — lo que la API acepta y devuelve. `LibroActualizar` hereda de `LibroCrear`, por
  eso `PUT` reemplaza el libro completo.
- **`seguridad.py`** — guarda contraseñas con bcrypt, firma tokens JWT que duran `MINUTOS_VIGENCIA` y define
  `bibliotecario_actual`, la dependencia que exige un token válido.
- **`ia.py`** — el recomendador del mostrador. `recomendar(gusto, libros)` le manda a Gemini (SDK
  `google-genai`) el catálogo y el gusto del lector, y pide la respuesta como JSON con el esquema de
  Pydantic `Recomendaciones`. Nunca deja escapar un error de la librería: lo convierte en
  `ErrorDelProveedorIA` con su código (503 sin key, 504 si tarda más de 20 s, 502 cualquier otro).
  La ruta lo recibe con `Depends(obtener_recomendador)`, así que las pruebas lo cambian por uno falso.
- **`api.py`** — las rutas, y la traducción de errores de dominio a códigos HTTP. Cada ruta, con
  ejemplos y mensajes de error exactos, está en [`contrato-api.md`](contrato-api.md). Al final
  monta `app/web/` en `/` con `StaticFiles`; va al final porque FastAPI revisa las rutas en orden y
  ese montaje atrapa todo lo que llegue hasta él.
- **`web/`** — el front: `index.html`, `estilos.css` y `app.js`, sin build ni frameworks. Es una
  sola página con cuatro vistas que se eligen por el hash de la URL (`#/`, `#/libros/5`, `#/login`,
  `#/panel`). Llama a la API con rutas relativas y solo con lo que dice el contrato; guarda el token en
  `sessionStorage` y, si una escritura responde 401, regresa al login con un aviso y guarda lo que se
  estaba capturando.

## Códigos de respuesta

| Código | Cuándo |
|---|---|
| 200 / 201 / 204 | Todo bien (201 al crear, 204 al borrar) |
| 400 | El autor, la editorial o la categoría que mandaste no existen; o, al prestar, el usuario o el libro |
| 401 | Falta el token, es inválido, venció, no dice de quién es, o el correo ya no existe |
| 404 | El libro o el préstamo no existen, o el catálogo está vacío al pedir una recomendación |
| 409 | Quisiste borrar un libro que tiene préstamos, prestar uno que no se ha devuelto, o devolver dos veces el mismo préstamo |
| 422 | Los datos no pasan la validación (nombre vacío, más de 200 caracteres, `skip` negativo, fecha de entrega que no es posterior a hoy…) |
| 502 / 503 / 504 | Gemini falló, falta `GEMINI_API_KEY`, o Gemini tardó más de 20 segundos |

`GET /libros` entrega los libros en tandas: `skip` (desde 0) dice cuántos saltarse y `limit` (de 1 a
100, 10 por omisión) cuántos traer, siempre ordenados por id. Si filtras por `autor_id`, el filtro se
aplica antes de recortar la tanda.
