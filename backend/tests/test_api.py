import secrets
from datetime import UTC, date, datetime, timedelta

import pytest
from app.api import app
from app.basedatos import obtener_sesion
from app.config import configuracion
from app.excepciones import ErrorDelProveedorIA
from app.ia import Recomendacion, obtener_recomendador
from fastapi.testclient import TestClient
from jose import jwt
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
from app.seguridad import ALGORITMO, CLAVE_SECRETA, hashear, verificar_contrasena
from semilla import sembrar_bibliotecaria
from sqlalchemy import func
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

# Datos que solo existen dentro de la transaccion de cada prueba: al terminar
# se deshacen y la base de pruebas queda como estaba. La contrasena se inventa en
# cada corrida: no hay ninguna escrita en el codigo.
CORREO_DE_PRUEBA = "bibliotecaria.de.pruebas@inadaptados.mx"
CONTRASENA_DE_PRUEBA = secrets.token_urlsafe(16)


@pytest.fixture
def sesion(motor_de_pruebas):
    conexion = motor_de_pruebas.connect()
    transaccion = conexion.begin()
    sesion = Session(bind=conexion, join_transaction_mode="create_savepoint")
    yield sesion
    sesion.close()
    transaccion.rollback()
    conexion.close()


@pytest.fixture
def datos(sesion):
    autor = Autor(nombre="Autora de pruebas")
    editorial = Editorial(nombre="Editorial de pruebas")
    categoria = Categoria(nombre="Categoría del fixture")
    sesion.add_all([autor, editorial, categoria])
    sesion.flush()

    sesion.add_all(
        [
            Libro(
                nombre=f"Libro de pruebas {numero}",
                autor_id=autor.id,
                editorial_id=editorial.id,
                categoria_id=categoria.id,
            )
            for numero in range(1, 4)
        ]
    )
    sesion.add(
        Bibliotecario(
            nombre="Bibliotecaria de pruebas",
            turno="matutino",
            correo=CORREO_DE_PRUEBA,
            contrasena_hash=hashear(CONTRASENA_DE_PRUEBA),
        )
    )
    sesion.flush()
    return {"autor_id": autor.id, "editorial_id": editorial.id, "categoria_id": categoria.id}


@pytest.fixture
def cliente(sesion, datos):
    app.dependency_overrides[obtener_sesion] = lambda: sesion
    with TestClient(app) as cliente:
        yield cliente
    app.dependency_overrides.clear()


@pytest.fixture
def encabezados_con_token(cliente):
    respuesta = cliente.post(
        "/login", data={"username": CORREO_DE_PRUEBA, "password": CONTRASENA_DE_PRUEBA}
    )
    return {"Authorization": f"Bearer {respuesta.json()['access_token']}"}


def test_salud_responde_200_con_el_mensaje(cliente):
    respuesta = cliente.get("/salud")

    assert respuesta.status_code == 200
    assert respuesta.json() == {"mensaje": "Biblioteca Inadaptados, en línea"}


def test_la_contrasena_correcta_verifica_y_la_incorrecta_no():
    hash_guardado = hashear("contrasena-correcta")

    assert verificar_contrasena("contrasena-correcta", hash_guardado)
    assert not verificar_contrasena("contrasena-incorrecta", hash_guardado)


def test_login_con_correo_y_contrasena_correctos_responde_200_con_token(cliente):
    respuesta = cliente.post(
        "/login", data={"username": CORREO_DE_PRUEBA, "password": CONTRASENA_DE_PRUEBA}
    )

    assert respuesta.status_code == 200
    assert respuesta.json()["access_token"]
    assert respuesta.json()["token_type"] == "bearer"


def test_login_con_contrasena_incorrecta_responde_401(cliente):
    respuesta = cliente.post(
        "/login", data={"username": CORREO_DE_PRUEBA, "password": "contrasena-equivocada"}
    )

    assert respuesta.status_code == 401


def test_crear_libro_con_token_responde_201_y_devuelve_el_libro(
    cliente, datos, encabezados_con_token
):
    libro = {"nombre": "Libro nuevo", **datos}

    respuesta = cliente.post("/libros", json=libro, headers=encabezados_con_token)

    assert respuesta.status_code == 201
    assert respuesta.json()["nombre"] == "Libro nuevo"


def test_crear_libro_sin_token_responde_401(cliente, datos):
    libro = {"nombre": "Libro sin permiso", **datos}

    respuesta = cliente.post("/libros", json=libro)

    assert respuesta.status_code == 401


def test_crear_libro_con_token_valido_pero_sin_sub_responde_401(cliente, datos):
    # Firmado con nuestra clave y vigente, pero sin decir de quien es el gafete.
    vence = datetime.now(UTC) + timedelta(minutes=5)
    token_sin_sub = jwt.encode({"exp": vence}, CLAVE_SECRETA, algorithm=ALGORITMO)
    libro = {"nombre": "Libro con gafete anonimo", **datos}

    respuesta = cliente.post(
        "/libros", json=libro, headers={"Authorization": f"Bearer {token_sin_sub}"}
    )

    assert respuesta.status_code == 401


def test_pedir_el_libro_999999_que_no_existe_responde_404(cliente):
    respuesta = cliente.get("/libros/999999")

    assert respuesta.status_code == 404


def test_crear_libro_con_nombre_vacio_y_token_responde_422(
    cliente, datos, encabezados_con_token
):
    libro = {"nombre": "", **datos}

    respuesta = cliente.post("/libros", json=libro, headers=encabezados_con_token)

    assert respuesta.status_code == 422


def test_crear_libro_con_nombre_de_201_caracteres_responde_422_y_no_500(
    cliente, datos, encabezados_con_token
):
    libro = {"nombre": "a" * 201, **datos}

    respuesta = cliente.post("/libros", json=libro, headers=encabezados_con_token)

    assert respuesta.status_code == 422


def test_crear_libro_con_categoria_inexistente_responde_400_con_su_mensaje(
    cliente, sesion, datos, encabezados_con_token
):
    inexistente = sesion.query(func.max(Categoria.id)).scalar() + 1000
    libro = {"nombre": "Libro sin categoría real", **datos, "categoria_id": inexistente}

    respuesta = cliente.post("/libros", json=libro, headers=encabezados_con_token)

    assert respuesta.status_code == 400
    assert respuesta.json() == {"detail": f"No existe una categoría con ese id: {inexistente}"}


def test_ver_un_libro_trae_su_categoria_id(cliente, sesion, datos):
    libro = sesion.query(Libro).filter_by(autor_id=datos["autor_id"]).first()

    respuesta = cliente.get(f"/libros/{libro.id}")

    assert respuesta.status_code == 200
    assert respuesta.json()["categoria_id"] == datos["categoria_id"]


def test_listar_libros_con_skip_0_y_limit_2_trae_exactamente_2_libros(cliente):
    respuesta = cliente.get("/libros?skip=0&limit=2")

    assert respuesta.status_code == 200
    assert len(respuesta.json()) == 2


def test_listar_libros_con_skip_igual_al_total_responde_200_con_lista_vacia(
    cliente, sesion
):
    # Saltarse tantos libros como hay deja la tanda vacía, haya los que haya.
    total = sesion.query(Libro).count()

    respuesta = cliente.get(f"/libros?skip={total}")

    assert respuesta.status_code == 200
    assert respuesta.json() == []


def test_las_pruebas_usan_la_base_de_pruebas_y_no_la_de_desarrollo(sesion):
    base_en_uso = sesion.connection().engine.url.database

    assert base_en_uso == make_url(configuracion.url_base_de_pruebas).database
    assert base_en_uso != make_url(configuracion.url_base_de_datos).database


def test_la_base_de_pruebas_llega_sembrada_con_la_bibliotecaria_del_env(cliente):
    # Nadie la sembró a mano: conftest.py lo hizo antes de la primera prueba.
    respuesta = cliente.post(
        "/login",
        data={
            "username": configuracion.correo_bibliotecaria,
            "password": configuracion.contrasena_bibliotecaria,
        },
    )

    assert respuesta.status_code == 200


def test_si_la_contrasena_cambio_en_el_env_la_siembra_la_actualiza(sesion, cliente):
    bibliotecaria = (
        sesion.query(Bibliotecario)
        .filter_by(correo=configuracion.correo_bibliotecaria)
        .one()
    )
    bibliotecaria.contrasena_hash = hashear(secrets.token_urlsafe(16))  # una contraseña vieja
    sesion.flush()

    sembrar_bibliotecaria(sesion)

    respuesta = cliente.post(
        "/login",
        data={
            "username": configuracion.correo_bibliotecaria,
            "password": configuracion.contrasena_bibliotecaria,
        },
    )
    assert respuesta.status_code == 200


# --- La bibliotecaria: una sola, y nunca con su hash en una respuesta ---------------------------


def test_la_base_sembrada_tiene_exactamente_una_bibliotecaria(sesion):
    # Sin el fixture `datos`, que agrega una segunda solo dentro de su transacción.
    assert sesion.query(Bibliotecario).count() == 1


def test_si_el_correo_cambio_en_el_env_la_siembra_no_crea_otra_bibliotecaria(
    sesion, monkeypatch
):
    nuevo_correo = "ximena.nueva@inadaptados.mx"
    monkeypatch.setattr(configuracion, "correo_bibliotecaria", nuevo_correo)

    sembrar_bibliotecaria(sesion)

    bibliotecarias = sesion.query(Bibliotecario).all()
    assert [bibliotecaria.correo for bibliotecaria in bibliotecarias] == [nuevo_correo]


def test_ver_a_la_bibliotecaria_actual_sin_token_responde_401(cliente):
    respuesta = cliente.get("/bibliotecarios/yo")

    assert respuesta.status_code == 401


def test_ver_a_la_bibliotecaria_actual_responde_200_sin_el_hash(cliente, encabezados_con_token):
    respuesta = cliente.get("/bibliotecarios/yo", headers=encabezados_con_token)

    assert respuesta.status_code == 200
    bibliotecaria = respuesta.json()
    assert "contrasena_hash" not in bibliotecaria
    assert bibliotecaria["correo"] == CORREO_DE_PRUEBA
    assert bibliotecaria["nombre"] == "Bibliotecaria de pruebas"
    assert bibliotecaria["turno"] == "matutino"


def test_listar_autores_sin_token_responde_200_ordenados_por_id(cliente, sesion, datos):
    # Postgres guarda al final de la tabla la fila que se actualiza. Al renombrar a la
    # primera autora después de crear la segunda, sin ORDER BY saldrían desordenadas.
    sesion.add(Autor(nombre="Segunda autora de pruebas"))
    sesion.flush()
    sesion.get(Autor, datos["autor_id"]).nombre = "Autora de pruebas renombrada"
    sesion.flush()

    respuesta = cliente.get("/autores")

    assert respuesta.status_code == 200
    ids = [autor["id"] for autor in respuesta.json()]
    assert ids == sorted(ids)
    assert {"id": datos["autor_id"], "nombre": "Autora de pruebas renombrada"} in respuesta.json()


def test_listar_editoriales_sin_token_responde_200_ordenadas_por_id(cliente, sesion, datos):
    # Mismo truco que con los autores: la editorial renombrada queda al final de la tabla.
    sesion.add(Editorial(nombre="Segunda editorial de pruebas"))
    sesion.flush()
    sesion.get(Editorial, datos["editorial_id"]).nombre = "Editorial de pruebas renombrada"
    sesion.flush()

    respuesta = cliente.get("/editoriales")

    assert respuesta.status_code == 200
    ids = [editorial["id"] for editorial in respuesta.json()]
    assert ids == sorted(ids)
    assert {
        "id": datos["editorial_id"],
        "nombre": "Editorial de pruebas renombrada",
    } in respuesta.json()


def test_listar_categorias_sin_token_responde_200_ordenadas_por_id(cliente, sesion):
    # Mismo truco que con autores y editoriales: la categoría renombrada queda al final de la tabla.
    primera = Categoria(nombre="Categoría de pruebas")
    sesion.add(primera)
    sesion.flush()
    sesion.add(Categoria(nombre="Segunda categoría de pruebas"))
    sesion.flush()
    primera.nombre = "Categoría de pruebas renombrada"
    sesion.flush()

    respuesta = cliente.get("/categorias")

    assert respuesta.status_code == 200
    ids = [categoria["id"] for categoria in respuesta.json()]
    assert ids == sorted(ids)
    assert {"id": primera.id, "nombre": "Categoría de pruebas renombrada"} in respuesta.json()


# --- Usuarios y préstamos: datos personales, solo con token -----------------------------------


@pytest.mark.parametrize("ruta", ["/usuarios", "/prestamos"])
def test_listar_usuarios_o_prestamos_sin_token_responde_401(cliente, ruta):
    respuesta = cliente.get(ruta)

    assert respuesta.status_code == 401


def test_listar_usuarios_con_token_responde_200_ordenados_por_id(
    cliente, sesion, encabezados_con_token
):
    # Mismo truco que con autores y editoriales: la usuaria renombrada queda al final de la tabla.
    lectora = Usuario(nombre="Lectora de pruebas", edad=30, direccion="Calle de pruebas 1")
    sesion.add(lectora)
    sesion.flush()
    sesion.add(Usuario(nombre="Segundo lector de pruebas", edad=40, direccion="Calle de pruebas 2"))
    sesion.flush()
    lectora.nombre = "Lectora de pruebas renombrada"
    sesion.flush()

    respuesta = cliente.get("/usuarios", headers=encabezados_con_token)

    assert respuesta.status_code == 200
    ids = [usuario["id"] for usuario in respuesta.json()]
    assert ids == sorted(ids)
    assert {
        "id": lectora.id,
        "nombre": "Lectora de pruebas renombrada",
        "edad": 30,
        "direccion": "Calle de pruebas 1",
    } in respuesta.json()


def test_listar_prestamos_activos_no_trae_los_devueltos(
    cliente, sesion, datos, encabezados_con_token
):
    lectora = Usuario(nombre="Lectora de pruebas", edad=30, direccion="Calle de pruebas 1")
    sesion.add(lectora)
    sesion.flush()
    libro_id = sesion.query(Libro.id).filter_by(autor_id=datos["autor_id"]).first()[0]
    hoy = date.today()
    devuelto = Prestamo(
        usuario_id=lectora.id,
        libro_id=libro_id,
        fecha_inicio=hoy - timedelta(days=10),
        fecha_entrega=hoy - timedelta(days=3),
        fecha_devolucion=hoy - timedelta(days=4),
    )
    activo = Prestamo(usuario_id=lectora.id, libro_id=libro_id, fecha_entrega=hoy + timedelta(days=7))
    sesion.add_all([devuelto, activo])
    sesion.flush()

    def ids(parametros):
        respuesta = cliente.get("/prestamos", params=parametros, headers=encabezados_con_token)
        assert respuesta.status_code == 200
        return {prestamo["id"] for prestamo in respuesta.json()}

    assert activo.id in ids({"activos": "true"})
    assert devuelto.id not in ids({"activos": "true"})
    assert devuelto.id in ids({"activos": "false"})
    assert activo.id not in ids({"activos": "false"})
    assert {activo.id, devuelto.id} <= ids({})


# --- Prestar un libro: POST /prestamos ----------------------------------------------------------


@pytest.fixture
def lectora_y_libro(sesion, datos):
    """Una usuaria nueva y uno de los libros del fixture, que nadie tiene prestado."""
    lectora = Usuario(nombre="Lectora de pruebas", edad=30, direccion="Calle de pruebas 1")
    sesion.add(lectora)
    sesion.flush()
    libro_id = sesion.query(Libro.id).filter_by(autor_id=datos["autor_id"]).first()[0]
    return lectora.id, libro_id


def pedido_de_prestamo(usuario_id, libro_id, dias=14):
    entrega = date.today() + timedelta(days=dias)
    return {"usuario_id": usuario_id, "libro_id": libro_id, "fecha_entrega": entrega.isoformat()}


def test_prestar_un_libro_con_token_responde_201_y_queda_sin_devolver(
    cliente, sesion, lectora_y_libro, encabezados_con_token
):
    usuario_id, libro_id = lectora_y_libro

    respuesta = cliente.post(
        "/prestamos", json=pedido_de_prestamo(usuario_id, libro_id), headers=encabezados_con_token
    )

    assert respuesta.status_code == 201
    assert not sesion.new  # el préstamo se guardó con commit, no quedó pendiente
    prestamo = respuesta.json()
    assert prestamo["usuario_id"] == usuario_id
    assert prestamo["libro_id"] == libro_id
    assert prestamo["fecha_inicio"] == date.today().isoformat()
    assert prestamo["fecha_devolucion"] is None


def test_prestar_sin_token_responde_401(cliente, lectora_y_libro):
    respuesta = cliente.post("/prestamos", json=pedido_de_prestamo(*lectora_y_libro))

    assert respuesta.status_code == 401


def test_prestar_a_un_usuario_que_no_existe_responde_400_con_su_mensaje(
    cliente, lectora_y_libro, encabezados_con_token
):
    _, libro_id = lectora_y_libro

    respuesta = cliente.post(
        "/prestamos", json=pedido_de_prestamo(999999, libro_id), headers=encabezados_con_token
    )

    assert respuesta.status_code == 400
    assert respuesta.json() == {"detail": "No existe un usuario con ese id: 999999"}


def test_prestar_un_libro_que_no_existe_responde_400_con_su_mensaje(
    cliente, lectora_y_libro, encabezados_con_token
):
    usuario_id, _ = lectora_y_libro

    respuesta = cliente.post(
        "/prestamos", json=pedido_de_prestamo(usuario_id, 999999), headers=encabezados_con_token
    )

    assert respuesta.status_code == 400
    assert respuesta.json() == {"detail": "No existe un libro con ese id: 999999"}


def test_prestar_un_libro_que_ya_esta_prestado_responde_409(
    cliente, lectora_y_libro, encabezados_con_token
):
    usuario_id, libro_id = lectora_y_libro
    primera = cliente.post(
        "/prestamos", json=pedido_de_prestamo(usuario_id, libro_id), headers=encabezados_con_token
    )
    assert primera.status_code == 201

    segunda = cliente.post(
        "/prestamos", json=pedido_de_prestamo(usuario_id, libro_id), headers=encabezados_con_token
    )

    assert segunda.status_code == 409
    assert segunda.json() == {"detail": f"El libro {libro_id} está prestado y no se ha devuelto"}


@pytest.mark.parametrize("dias", [0, -1])
def test_prestar_con_fecha_de_entrega_hoy_o_antes_responde_422(
    cliente, lectora_y_libro, encabezados_con_token, dias
):
    respuesta = cliente.post(
        "/prestamos",
        json=pedido_de_prestamo(*lectora_y_libro, dias=dias),
        headers=encabezados_con_token,
    )

    assert respuesta.status_code == 422
    error = respuesta.json()["detail"][0]
    assert error["loc"] == ["body", "fecha_entrega"]
    assert error["msg"] == "Value error, La fecha de entrega tiene que ser posterior a hoy"


# --- Registrar la devolución: PATCH /prestamos/{id}/devolucion ---------------------------------


@pytest.fixture
def prestamo_id(cliente, lectora_y_libro, encabezados_con_token):
    """Un préstamo recién hecho por la API, todavía sin devolver."""
    respuesta = cliente.post(
        "/prestamos", json=pedido_de_prestamo(*lectora_y_libro), headers=encabezados_con_token
    )
    assert respuesta.status_code == 201
    return respuesta.json()["id"]


def test_devolver_un_prestamo_responde_200_con_la_fecha_de_hoy(
    cliente, sesion, prestamo_id, encabezados_con_token
):
    respuesta = cliente.patch(f"/prestamos/{prestamo_id}/devolucion", headers=encabezados_con_token)

    assert respuesta.status_code == 200
    # Si la ruta olvidara el commit, la prueba vería el cambio igual (es la misma sesión), pero
    # el préstamo quedaría como cambio pendiente sin guardar.
    assert not sesion.dirty
    assert respuesta.json()["id"] == prestamo_id
    assert respuesta.json()["fecha_devolucion"] == date.today().isoformat()


def test_devolver_sin_token_responde_401(cliente, prestamo_id):
    respuesta = cliente.patch(f"/prestamos/{prestamo_id}/devolucion")

    assert respuesta.status_code == 401


def test_devolver_dos_veces_el_mismo_prestamo_responde_409(
    cliente, prestamo_id, encabezados_con_token
):
    primera = cliente.patch(f"/prestamos/{prestamo_id}/devolucion", headers=encabezados_con_token)
    assert primera.status_code == 200

    segunda = cliente.patch(f"/prestamos/{prestamo_id}/devolucion", headers=encabezados_con_token)

    assert segunda.status_code == 409
    assert segunda.json() == {
        "detail": f"El préstamo {prestamo_id} ya se devolvió el {date.today().isoformat()}"
    }


def test_devolver_un_prestamo_que_no_existe_responde_404(cliente, encabezados_con_token):
    respuesta = cliente.patch("/prestamos/999999/devolucion", headers=encabezados_con_token)

    assert respuesta.status_code == 404
    assert respuesta.json() == {"detail": "No existe un préstamo con id 999999"}


def test_un_libro_devuelto_se_puede_volver_a_prestar(
    cliente, lectora_y_libro, prestamo_id, encabezados_con_token
):
    devolucion = cliente.patch(f"/prestamos/{prestamo_id}/devolucion", headers=encabezados_con_token)
    assert devolucion.status_code == 200

    respuesta = cliente.post(
        "/prestamos", json=pedido_de_prestamo(*lectora_y_libro), headers=encabezados_con_token
    )

    assert respuesta.status_code == 201
    assert respuesta.json()["id"] != prestamo_id


# --- Reseñas: GET /resenas, público ------------------------------------------------------------


def una_resena(usuario_id, libro_id, calificacion=5):
    return Resena(
        usuario_id=usuario_id,
        libro_id=libro_id,
        calificacion=calificacion,
        comentario="Reseña de pruebas",
    )


def test_listar_resenas_sin_token_filtra_por_libro_y_ordena_por_id(
    cliente, sesion, lectora_y_libro
):
    usuario_id, libro_id = lectora_y_libro
    otro_libro_id = sesion.query(Libro.id).filter(Libro.id != libro_id).first()[0]
    primera, de_otro_libro, segunda = (
        una_resena(usuario_id, libro_id),
        una_resena(usuario_id, otro_libro_id),
        una_resena(usuario_id, libro_id, calificacion=3),
    )
    for resena in (primera, de_otro_libro, segunda):
        sesion.add(resena)
        sesion.flush()
    # El truco de siempre: la reseña que se actualiza queda al final de la tabla.
    primera.comentario = "Reseña de pruebas, corregida"
    sesion.flush()

    respuesta = cliente.get("/resenas", params={"libro_id": libro_id})

    assert respuesta.status_code == 200
    assert [resena["id"] for resena in respuesta.json()] == [primera.id, segunda.id]
    assert respuesta.json()[0]["comentario"] == "Reseña de pruebas, corregida"
    assert respuesta.json()[0]["fecha"] == date.today().isoformat()


@pytest.mark.parametrize("calificacion", [0, 6])
def test_la_base_rechaza_una_calificacion_fuera_de_1_a_5(sesion, lectora_y_libro, calificacion):
    with pytest.raises(IntegrityError, match="resenas_calificacion_de_1_a_5"):
        with sesion.begin_nested():
            sesion.add(una_resena(*lectora_y_libro, calificacion=calificacion))


def test_borrar_un_libro_con_resenas_responde_204_y_se_lleva_sus_resenas(
    cliente, sesion, lectora_y_libro, encabezados_con_token
):
    resena = una_resena(*lectora_y_libro)
    sesion.add(resena)
    sesion.flush()
    resena_id = resena.id
    _, libro_id = lectora_y_libro

    respuesta = cliente.delete(f"/libros/{libro_id}", headers=encabezados_con_token)

    assert respuesta.status_code == 204
    assert sesion.get(Resena, resena_id) is None


# --- Recomendador del mostrador ---------------------------------------------------------------
# Ninguna de estas pruebas habla con Gemini: cambian el recomendador por uno falso con
# dependency_overrides, igual que se cambia la sesión. conftest.py además impide crear un
# cliente real de Gemini.

GUSTO = "le gustó Pedro Páramo, quiere algo corto y mexicano"


def usar_recomendador_falso(funcion):
    app.dependency_overrides[obtener_recomendador] = lambda: funcion


def ids_de_los_libros_de_prueba(sesion, datos):
    libros = sesion.query(Libro).filter_by(autor_id=datos["autor_id"]).order_by(Libro.id)
    return [libro.id for libro in libros]


def test_recomendar_sin_token_responde_401(cliente):
    respuesta = cliente.post("/recomendaciones", json={"gusto": GUSTO})

    assert respuesta.status_code == 401


def test_recomendar_descarta_el_libro_que_el_modelo_invento(
    cliente, sesion, datos, encabezados_con_token
):
    primero, segundo, _ = ids_de_los_libros_de_prueba(sesion, datos)
    inventado = sesion.query(func.max(Libro.id)).scalar() + 1000
    usar_recomendador_falso(
        lambda gusto, libros: [
            Recomendacion(libro_id=primero, motivo="Es corto."),
            Recomendacion(libro_id=inventado, motivo="Este libro no existe."),
            Recomendacion(libro_id=segundo, motivo="Es mexicano."),
        ]
    )

    respuesta = cliente.post(
        "/recomendaciones", json={"gusto": GUSTO}, headers=encabezados_con_token
    )

    assert respuesta.status_code == 200
    assert respuesta.json() == [
        {"libro_id": primero, "nombre": "Libro de pruebas 1", "motivo": "Es corto."},
        {"libro_id": segundo, "nombre": "Libro de pruebas 2", "motivo": "Es mexicano."},
    ]


def test_si_el_proveedor_falla_responde_502_con_su_mensaje(cliente, encabezados_con_token):
    def recomendador_que_falla(gusto, libros):
        raise ErrorDelProveedorIA(502, "Gemini respondió con un error 500: Internal error")

    usar_recomendador_falso(recomendador_que_falla)

    respuesta = cliente.post(
        "/recomendaciones", json={"gusto": GUSTO}, headers=encabezados_con_token
    )

    assert respuesta.status_code == 502
    assert respuesta.json() == {"detail": "Gemini respondió con un error 500: Internal error"}


def test_sin_api_key_responde_503(cliente, encabezados_con_token, monkeypatch):
    # Aquí corre el recomendar() de verdad: sin key ni siquiera crea el cliente de Gemini.
    monkeypatch.setattr(configuracion, "gemini_api_key", "")

    respuesta = cliente.post(
        "/recomendaciones", json={"gusto": GUSTO}, headers=encabezados_con_token
    )

    assert respuesta.status_code == 503
    assert respuesta.json() == {
        "detail": "El recomendador no está configurado: falta GEMINI_API_KEY en backend/.env"
    }


def test_con_el_catalogo_vacio_responde_404_sin_llamar_al_recomendador(
    cliente, sesion, encabezados_con_token
):
    llamadas = []
    usar_recomendador_falso(lambda gusto, libros: llamadas.append(gusto) or [])
    # Se deshace al terminar la prueba, como todo lo demás.
    sesion.query(Prestamo).delete()
    sesion.query(Libro).delete()
    sesion.flush()

    respuesta = cliente.post(
        "/recomendaciones", json={"gusto": GUSTO}, headers=encabezados_con_token
    )

    assert respuesta.status_code == 404
    assert respuesta.json() == {"detail": "El catálogo está vacío: no hay libros que recomendar"}
    assert llamadas == []


@pytest.mark.parametrize("gusto", ["ab", "   ", "a" * 301])
def test_un_gusto_muy_corto_solo_espacios_o_muy_largo_responde_422(
    cliente, encabezados_con_token, gusto
):
    usar_recomendador_falso(lambda gusto, libros: [])

    respuesta = cliente.post(
        "/recomendaciones", json={"gusto": gusto}, headers=encabezados_con_token
    )

    assert respuesta.status_code == 422


def test_recomienda_maximo_3_libros_y_sin_repetir(cliente, sesion, datos, encabezados_con_token):
    cuarto = Libro(nombre="Libro de pruebas 4", **datos)
    sesion.add(cuarto)
    sesion.flush()
    primero, segundo, tercero, cuarto_id = ids_de_los_libros_de_prueba(sesion, datos)
    usar_recomendador_falso(
        lambda gusto, libros: [
            Recomendacion(libro_id=libro_id, motivo=f"Motivo {numero}")
            for numero, libro_id in enumerate([primero, primero, segundo, tercero, cuarto_id])
        ]
    )

    respuesta = cliente.post(
        "/recomendaciones", json={"gusto": GUSTO}, headers=encabezados_con_token
    )

    assert respuesta.status_code == 200
    assert [libro["libro_id"] for libro in respuesta.json()] == [primero, segundo, tercero]
