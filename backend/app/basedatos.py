from app.config import configuracion
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, sessionmaker

motor = create_engine(configuracion.url_base_de_datos)
Sesion = sessionmaker(bind=motor)

# Bases que vienen con PostgreSQL; nunca se borran.
BASES_DEL_SISTEMA = {"postgres", "template0", "template1"}


class Base(DeclarativeBase):
    pass


def _motor_del_servidor(url: str):
    # Para crear o borrar una base hay que conectarse a otra: la "postgres" que trae el servidor.
    return create_engine(
        make_url(url).set(database="postgres"), isolation_level="AUTOCOMMIT"
    )


def crear_base_si_no_existe(url: str) -> bool:
    """Crea la base de la URL si no existe. Devuelve True si la tuvo que crear."""
    nombre = make_url(url).database
    motor_servidor = _motor_del_servidor(url)

    with motor_servidor.connect() as conexion:
        existe = conexion.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :nombre"),
            {"nombre": nombre},
        ).scalar()
        if not existe:
            conexion.execute(text(f'CREATE DATABASE "{nombre}"'))

    motor_servidor.dispose()
    return not existe


def borrar_base(url: str) -> None:
    """Borra la base de la URL con todos sus datos, aunque alguien siga conectado."""
    nombre = make_url(url).database
    if nombre in BASES_DEL_SISTEMA:
        raise ValueError(f"No borro la base {nombre}: es del sistema de PostgreSQL")

    motor_servidor = _motor_del_servidor(url)
    with motor_servidor.connect() as conexion:
        conexion.execute(text(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)'))
    motor_servidor.dispose()


def obtener_sesion():
    sesion = Sesion()
    try:
        yield sesion
    finally:
        sesion.close()
