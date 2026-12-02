import secrets
from datetime import UTC, datetime, timedelta

import pytest
from app.api import app
from app.basedatos import obtener_sesion
from app.config import configuracion
from fastapi.testclient import TestClient
from jose import jwt
from app.modelos import Autor, Bibliotecario, Editorial, Libro
from app.seguridad import ALGORITMO, CLAVE_SECRETA, hashear, verificar_contrasena
from semilla import sembrar_bibliotecaria
from sqlalchemy.engine import make_url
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
    sesion.add_all([autor, editorial])
    sesion.flush()

    sesion.add_all(
        [
            Libro(nombre=f"Libro de pruebas {numero}", autor_id=autor.id, editorial_id=editorial.id)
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
    return {"autor_id": autor.id, "editorial_id": editorial.id}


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
