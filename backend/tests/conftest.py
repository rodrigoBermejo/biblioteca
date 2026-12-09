import pytest
from app import ia
from app.config import configuracion
from preparacion import preparar_base
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url


def es_la_misma_base(url_a: str, url_b: str) -> bool:
    a, b = make_url(url_a), make_url(url_b)
    return (a.host, a.port, a.database) == (b.host, b.port, b.database)


@pytest.fixture(scope="session", autouse=True)
def motor_de_pruebas():
    """Antes de la primera prueba deja lista la base de pruebas: la crea si no existe, le
    aplica las migraciones y la siembra. Así pytest no depende de lo que haya en la base de
    desarrollo ni de que alguien la haya sembrado."""
    url = configuracion.url_base_de_pruebas
    if es_la_misma_base(url, configuracion.url_base_de_datos):
        pytest.exit(
            "URL_BASE_DE_PRUEBAS apunta a la misma base que URL_BASE_DE_DATOS. "
            "Las pruebas necesitan su propia base: cámbiala en backend/.env.",
            returncode=1,
        )

    preparar_base(url)
    motor = create_engine(url)
    yield motor
    motor.dispose()


@pytest.fixture(autouse=True)
def nadie_llama_a_gemini(monkeypatch):
    """Ninguna prueba habla con Gemini de verdad: sin internet y sin gastar créditos.

    Si algo intenta crear un cliente real, se anota y la prueba falla al terminar. No basta con
    lanzar un error ahí mismo: recomendar() lo atraparía y lo convertiría en un 502.
    """
    intentos = []

    def cliente_prohibido(*args, **kwargs):
        intentos.append(kwargs)
        raise RuntimeError("Una prueba intentó crear un cliente real de Gemini")

    monkeypatch.setattr(ia.genai, "Client", cliente_prohibido)
    yield
    assert not intentos, "Una prueba intentó llamar a Gemini de verdad"
