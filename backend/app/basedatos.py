from app.configuracion import leer_variable
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, sessionmaker

URL_BASE_DE_DATOS = leer_variable("URL_BASE_DE_DATOS")

motor = create_engine(URL_BASE_DE_DATOS)
Sesion = sessionmaker(bind=motor)


class Base(DeclarativeBase):
    pass


def crear_base_si_no_existe():
    url = make_url(URL_BASE_DE_DATOS)
    nombre = url.database

    motor_admin = create_engine(
        url.set(database="postgres"), isolation_level="AUTOCOMMIT"
    )

    with motor_admin.connect() as conexion:
        existe = conexion.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :nombre"),
            {"nombre": nombre},
        ).scalar()

        if not existe:
            conexion.execute(text(f'CREATE DATABASE "{nombre}"'))
            print(f"Base de datos creada: {nombre}")

    motor_admin.dispose()


def obtener_sesion():
    sesion = Sesion()
    try:
        yield sesion
    finally:
        sesion.close()
