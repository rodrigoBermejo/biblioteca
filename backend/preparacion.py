"""Deja lista una base de la biblioteca: la crea si falta, la migra y la siembra.

Lo usan iniciar.py (base de desarrollo) y tests/conftest.py (base de pruebas).
"""

from pathlib import Path

from alembic import command
from alembic.config import Config
from app.basedatos import crear_base_si_no_existe
from semilla import sembrar
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

ALEMBIC_INI = Path(__file__).resolve().parent / "alembic.ini"


def aplicar_migraciones(url: str) -> None:
    """Equivale a `alembic upgrade head`, pero contra la base de la URL que le pases."""
    configuracion_alembic = Config(ALEMBIC_INI)
    configuracion_alembic.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    command.upgrade(configuracion_alembic, "head")


def preparar_base(url: str) -> None:
    nombre = make_url(url).database
    if crear_base_si_no_existe(url):
        print(f"Base de datos creada: {nombre}")
    aplicar_migraciones(url)

    motor = create_engine(url)
    with Session(motor) as sesion:
        sembrar(sesion)
    motor.dispose()
