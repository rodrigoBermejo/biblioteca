from basedatos import obtener_sesion
from catalogo import Catalogo
from esquemas import LibroActualizar, LibroCrear, LibroLeer, Token
from excepciones import LibroNoEncontradoError
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from modelos import Autor, Bibliotecario, Editorial, Libro
from seguridad import crear_token, verificar_contrasena
from sqlalchemy.orm import Session

# LLAVE_DE_LA_BIBLIOTECA = "la-llave-para-entrar-a-la-api"


# def revisar_llave(x_api_key: str | None = Header(default=None)):
#     if x_api_key is None:
#         raise HTTPException(status_code=401, detail="Falta tu API KEY")
#     if x_api_key != LLAVE_DE_LA_BIBLIOTECA:
#         raise HTTPException(status_code=401, detail="Esa llave es incorrecta")
#     return x_api_key


app = FastAPI(
    title="Biblioteca Inadaptados",
    version="0.1",  # dependencies=[Depends(revisar_llave)]
)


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
            detail=f"No existe un editorial con ese id: {datos.editorial_id}",
        )


@app.get("/")
def raiz():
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


@app.get("/libros", response_model=list[LibroLeer])
def listar_libros(
    autor_id: int | None = None, sesion: Session = Depends(obtener_sesion)
):
    consulta = sesion.query(Libro).order_by(Libro.id)
    if autor_id is not None:
        consulta = consulta.filter_by(autor_id=autor_id)
    return consulta.all()


@app.get("/libros/{libro_id}", response_model=LibroLeer)
def ver_libro(libro_id: int, sesion: Session = Depends(obtener_sesion)):
    return buscar_libro(libro_id, sesion)


@app.post("/libros", response_model=LibroLeer, status_code=201)
def crear_libro(datos: LibroCrear, sesion: Session = Depends(obtener_sesion)):
    revisar_referencias(datos, sesion)
    return Catalogo(sesion).agregar_libro(**datos.model_dump())


@app.put("/libros/{libro_id}", response_model=LibroLeer)
def actualizar_libro(
    libro_id: int, datos: LibroActualizar, sesion: Session = Depends(obtener_sesion)
):
    libro = buscar_libro(libro_id, sesion)
    revisar_referencias(datos, sesion)
    for campo, valor in datos.model_dump().items():
        setattr(libro, campo, valor)
    sesion.commit()
    return libro


@app.delete("/libros/{libro_id}", status_code=204)
def borrar_libro(libro_id: int, sesion: Session = Depends(obtener_sesion)):
    libro = buscar_libro(libro_id, sesion)
    if libro.prestamos:
        raise HTTPException(
            status_code=409,
            detail=f"El libro {libro_id} tiene {len(libro.prestamos)} préstamos",
        )
    sesion.delete(libro)
    sesion.commit()
