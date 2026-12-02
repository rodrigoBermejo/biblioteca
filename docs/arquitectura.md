# Arquitectura

Todo el código de la API vive en el paquete `backend/app/`. Cada módulo solo importa a los que están
debajo de él en esta cadena:

```
configuracion.py      lee .env
      │
basedatos.py          motor, Sesion, Base, obtener_sesion()
      │
modelos.py            Autor, Editorial, Libro, Usuario, Prestamo, Bibliotecario
      │
      ├── catalogo.py     Catalogo(sesion): lógica de los libros   (usa excepciones.py)
      ├── esquemas.py     LibroCrear, LibroActualizar, LibroLeer, AutorLeer, EditorialLeer, Token
      └── seguridad.py    bcrypt, JWT y el "gafete" bibliotecario_actual
      │
api.py                las rutas de FastAPI
```

Fuera del paquete, en `backend/`, hay tres cosas que también lo usan: `semilla.py` (los datos de
demo), `tests/` (las pruebas) y `alembic/env.py` (las migraciones, que necesitan ver `app.modelos`).

## Qué hace cada módulo

- **`configuracion.py`** — carga `backend/.env` y ofrece `leer_variable(nombre)`, que truena con un
  mensaje claro si falta una variable. Ahí viven la URL de la base, la clave del JWT y la contraseña
  de la bibliotecaria; ninguna está en el código.
- **`basedatos.py`** — crea el motor de SQLAlchemy, la fábrica de sesiones `Sesion` y la clase `Base`
  de la que heredan los modelos. `obtener_sesion()` abre una sesión por cada petición y la cierra al
  terminar; FastAPI la inyecta con `Depends`.
- **`modelos.py`** — las tablas. Un `Prestamo` une a un `Usuario` con un `Libro`; las listas
  `usuario.libros` y `libro.usuarios` son de solo lectura, así que un préstamo se crea instanciando
  `Prestamo`.
- **`catalogo.py`** — la clase `Catalogo` agrega, lista, busca y cuenta libros. Si un libro no existe lanza
  `LibroNoEncontradoError` en vez de devolver `None`.
- **`esquemas.py`** — lo que la API acepta y devuelve. `LibroActualizar` hereda de `LibroCrear`, por
  eso `PUT` reemplaza el libro completo.
- **`seguridad.py`** — guarda contraseñas con bcrypt, firma tokens JWT de 30 minutos y define
  `bibliotecario_actual`, la dependencia que exige un token válido.
- **`api.py`** — las rutas, y la traducción de errores de dominio a códigos HTTP. Cada ruta, con
  ejemplos y mensajes de error exactos, está en [`contrato-api.md`](contrato-api.md).

## Códigos de respuesta

| Código | Cuándo |
|---|---|
| 200 / 201 / 204 | Todo bien (201 al crear, 204 al borrar) |
| 400 | El autor o la editorial que mandaste no existen |
| 401 | Falta el token, es inválido, venció, no dice de quién es, o el correo ya no existe |
| 404 | El libro no existe |
| 409 | Quisiste borrar un libro que tiene préstamos |
| 422 | Los datos no pasan la validación (nombre vacío, más de 200 caracteres, `skip` negativo…) |

`GET /libros` entrega los libros en tandas: `skip` (desde 0) dice cuántos saltarse y `limit` (de 1 a
100, 10 por omisión) cuántos traer, siempre ordenados por id. Si filtras por `autor_id`, el filtro se
aplica antes de recortar la tanda.
