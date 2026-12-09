from pathlib import Path

from app.basedatos import obtener_sesion
from app.catalogo import Catalogo
from app.circulacion import Circulacion
from app.esquemas import (
    AutorLeer,
    BibliotecarioLeer,
    CategoriaLeer,
    EditorialLeer,
    LibroActualizar,
    LibroCrear,
    LibroLeer,
    PedidoDeRecomendacion,
    PrestamoCrear,
    PrestamoLeer,
    RecomendacionLeer,
    ResenaLeer,
    Token,
    UsuarioLeer,
)
from app.excepciones import (
    ErrorDelProveedorIA,
    LibroNoEncontradoError,
    LibroPrestadoError,
    PrestamoNoEncontradoError,
    PrestamoYaDevueltoError,
    UsuarioNoEncontradoError,
)
from app.ia import obtener_recomendador
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.staticfiles import StaticFiles
from app.modelos import (
    Autor,
    Bibliotecario,
    Categoria,
    Editorial,
    Libro,
    Prestamo,
    Resena,
    Usuario,
)
from app.seguridad import bibliotecario_actual, crear_token, verificar_contrasena
from sqlalchemy.orm import Session

app = FastAPI(title="Biblioteca Inadaptados", version="0.1")

# El front (HTML, CSS y JS sin build) vive junto al código, en app/web/.
RUTA_WEB = Path(__file__).resolve().parent / "web"


def buscar_libro(libro_id: int, sesion: Session) -> Libro:
    try:
        return Catalogo(sesion).buscar(libro_id)
    except LibroNoEncontradoError as error:
        raise HTTPException(status_code=404, detail=str(error))


def revisar_referencias(datos: LibroCrear, sesion: Session) -> None:
    if sesion.get(Autor, datos.autor_id) is None:
        raise HTTPException(
            status_code=400, detail=f"No existe un autor con ese id: {datos.autor_id}"
        )
    if sesion.get(Editorial, datos.editorial_id) is None:
        raise HTTPException(
            status_code=400,
            detail=f"No existe una editorial con ese id: {datos.editorial_id}",
        )
    if sesion.get(Categoria, datos.categoria_id) is None:
        raise HTTPException(
            status_code=400,
            detail=f"No existe una categoría con ese id: {datos.categoria_id}",
        )


@app.get("/salud")
def salud():
    return {"mensaje": "Biblioteca Inadaptados, en línea"}


@app.post("/login", response_model=Token)
def login(
    formulario: OAuth2PasswordRequestForm = Depends(),
    sesion: Session = Depends(obtener_sesion),
):
    bibliotecario = (
        sesion.query(Bibliotecario).filter_by(correo=formulario.username).first()
    )
    if bibliotecario is None or not verificar_contrasena(
        formulario.password, bibliotecario.contrasena_hash
    ):
        raise HTTPException(status_code=401, detail="Correo o contraseña incorrectos")

    return Token(access_token=crear_token(bibliotecario.correo))


@app.get("/bibliotecarios/yo", response_model=BibliotecarioLeer)
def ver_bibliotecario_actual(bibliotecario: Bibliotecario = Depends(bibliotecario_actual)):
    # El gafete ya trae a quien inició sesión: no hace falta buscarlo otra vez.
    return bibliotecario


@app.get("/libros", response_model=list[LibroLeer])
def listar_libros(
    autor_id: int | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=10, ge=1, le=100),
    sesion: Session = Depends(obtener_sesion),
):
    consulta = sesion.query(Libro).order_by(Libro.id)
    if autor_id is not None:
        consulta = consulta.filter_by(autor_id=autor_id)
    return consulta.offset(skip).limit(limit).all()


@app.get("/libros/{libro_id}", response_model=LibroLeer)
def ver_libro(libro_id: int, sesion: Session = Depends(obtener_sesion)):
    return buscar_libro(libro_id, sesion)


@app.post("/libros", response_model=LibroLeer, status_code=201)
def crear_libro(
    datos: LibroCrear,
    sesion: Session = Depends(obtener_sesion),
    bibliotecario: Bibliotecario = Depends(bibliotecario_actual),
):
    revisar_referencias(datos, sesion)
    return Catalogo(sesion).agregar_libro(**datos.model_dump())


@app.put("/libros/{libro_id}", response_model=LibroLeer)
def actualizar_libro(
    libro_id: int,
    datos: LibroActualizar,
    sesion: Session = Depends(obtener_sesion),
    bibliotecario: Bibliotecario = Depends(bibliotecario_actual),
):
    libro = buscar_libro(libro_id, sesion)
    revisar_referencias(datos, sesion)
    for campo, valor in datos.model_dump().items():
        setattr(libro, campo, valor)
    sesion.commit()
    return libro


@app.delete("/libros/{libro_id}", status_code=204)
def borrar_libro(
    libro_id: int,
    sesion: Session = Depends(obtener_sesion),
    bibliotecario: Bibliotecario = Depends(bibliotecario_actual),
):
    libro = buscar_libro(libro_id, sesion)
    if libro.prestamos:
        raise HTTPException(
            status_code=409,
            detail=f"El libro {libro_id} tiene {len(libro.prestamos)} préstamos",
        )
    sesion.delete(libro)
    sesion.commit()


MAXIMO_DE_RECOMENDACIONES = 3


@app.post("/recomendaciones", response_model=list[RecomendacionLeer])
def recomendar_libros(
    datos: PedidoDeRecomendacion,
    sesion: Session = Depends(obtener_sesion),
    bibliotecario: Bibliotecario = Depends(bibliotecario_actual),
    recomendar=Depends(obtener_recomendador),
):
    libros = sesion.query(Libro).order_by(Libro.id).all()
    if not libros:
        raise HTTPException(
            status_code=404, detail="El catálogo está vacío: no hay libros que recomendar"
        )

    try:
        sugerencias = recomendar(datos.gusto, libros)
    except ErrorDelProveedorIA as error:
        raise HTTPException(status_code=error.codigo, detail=str(error))

    # El modelo puede inventar un id o repetirlo: solo pasan los libros que sí están en el
    # catálogo, una vez cada uno y nunca más de tres.
    libros_por_id = {libro.id: libro for libro in libros}
    recomendaciones = []
    for sugerencia in sugerencias:
        libro = libros_por_id.pop(sugerencia.libro_id, None)
        if libro is None:
            continue
        recomendaciones.append(
            RecomendacionLeer(libro_id=libro.id, nombre=libro.nombre, motivo=sugerencia.motivo)
        )
        if len(recomendaciones) == MAXIMO_DE_RECOMENDACIONES:
            break
    return recomendaciones


@app.get("/autores", response_model=list[AutorLeer])
def listar_autores(sesion: Session = Depends(obtener_sesion)):
    return sesion.query(Autor).order_by(Autor.id).all()


@app.get("/editoriales", response_model=list[EditorialLeer])
def listar_editoriales(sesion: Session = Depends(obtener_sesion)):
    return sesion.query(Editorial).order_by(Editorial.id).all()


@app.get("/categorias", response_model=list[CategoriaLeer])
def listar_categorias(sesion: Session = Depends(obtener_sesion)):
    return sesion.query(Categoria).order_by(Categoria.id).all()


@app.get("/resenas", response_model=list[ResenaLeer])
def listar_resenas(libro_id: int | None = None, sesion: Session = Depends(obtener_sesion)):
    consulta = sesion.query(Resena).order_by(Resena.id)
    if libro_id is not None:
        consulta = consulta.filter_by(libro_id=libro_id)
    return consulta.all()


# Usuarios y préstamos traen datos personales (nombre, edad, dirección, qué lee cada quien):
# solo los ve la bibliotecaria, con su gafete.
@app.get("/usuarios", response_model=list[UsuarioLeer])
def listar_usuarios(
    sesion: Session = Depends(obtener_sesion),
    bibliotecario: Bibliotecario = Depends(bibliotecario_actual),
):
    return sesion.query(Usuario).order_by(Usuario.id).all()


@app.get("/prestamos", response_model=list[PrestamoLeer])
def listar_prestamos(
    activos: bool | None = None,
    sesion: Session = Depends(obtener_sesion),
    bibliotecario: Bibliotecario = Depends(bibliotecario_actual),
):
    consulta = sesion.query(Prestamo).order_by(Prestamo.id)
    if activos is True:
        consulta = consulta.filter(Prestamo.fecha_devolucion.is_(None))
    elif activos is False:
        consulta = consulta.filter(Prestamo.fecha_devolucion.is_not(None))
    return consulta.all()


@app.post("/prestamos", response_model=PrestamoLeer, status_code=201)
def prestar_libro(
    datos: PrestamoCrear,
    sesion: Session = Depends(obtener_sesion),
    bibliotecario: Bibliotecario = Depends(bibliotecario_actual),
):
    try:
        return Circulacion(sesion).prestar(**datos.model_dump())
    except (UsuarioNoEncontradoError, LibroNoEncontradoError) as error:
        raise HTTPException(status_code=400, detail=str(error))
    except LibroPrestadoError as error:
        raise HTTPException(status_code=409, detail=str(error))


@app.patch("/prestamos/{prestamo_id}/devolucion", response_model=PrestamoLeer)
def registrar_devolucion(
    prestamo_id: int,
    sesion: Session = Depends(obtener_sesion),
    bibliotecario: Bibliotecario = Depends(bibliotecario_actual),
):
    try:
        return Circulacion(sesion).devolver(prestamo_id)
    except PrestamoNoEncontradoError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except PrestamoYaDevueltoError as error:
        raise HTTPException(status_code=409, detail=str(error))


# Va al final a propósito: FastAPI revisa las rutas en el orden en que se declaran, y este
# montaje en "/" atrapa todo lo que llegue a él. Declarado antes, se comería /libros y /login.
app.mount("/", StaticFiles(directory=RUTA_WEB, html=True), name="web")
