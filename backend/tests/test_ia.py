"""Pruebas de recomendar() con un cliente de Gemini falso: sin internet y sin gastar créditos."""

from types import SimpleNamespace

import httpx2
import pytest
from app import ia
from app.config import configuracion
from app.excepciones import ErrorDelProveedorIA
from app.modelos import Autor, Editorial, Libro
from google.genai import errors

GUSTO = "le gustó Pedro Páramo, quiere algo corto y mexicano"


class ClienteFalso:
    """Se hace pasar por genai.Client: se crea, se usa con `with` y responde generate_content."""

    def __init__(self, texto=None, error=None):
        self.texto = texto
        self.error = error
        self.models = self

    def __call__(self, **argumentos):  # genai.Client(api_key=..., http_options=...)
        self.argumentos_del_cliente = argumentos
        return self

    def __enter__(self):
        return self

    def __exit__(self, *detalles):
        return False

    def generate_content(self, **pedido):
        self.pedido = pedido
        if self.error is not None:
            raise self.error
        return SimpleNamespace(text=self.texto)


@pytest.fixture
def libros():
    # Objetos en memoria: recomendar() solo lee id, nombre, autor y editorial.
    rulfo = Autor(nombre="Juan Rulfo")
    fce = Editorial(nombre="Fondo de Cultura Económica")
    return [
        Libro(id=1, nombre="Pedro Páramo", autor=rulfo, editorial=fce),
        Libro(id=2, nombre="El llano en llamas", autor=rulfo, editorial=fce),
    ]


@pytest.fixture
def usar_cliente_falso(monkeypatch):
    monkeypatch.setattr(configuracion, "gemini_api_key", "clave-falsa-de-pruebas")

    def usar(**comportamiento):
        falso = ClienteFalso(**comportamiento)
        monkeypatch.setattr(ia.genai, "Client", falso)
        return falso

    return usar


def test_si_gemini_tarda_demasiado_el_error_es_504(usar_cliente_falso, libros):
    usar_cliente_falso(error=httpx2.ReadTimeout("se acabó el tiempo"))

    with pytest.raises(ErrorDelProveedorIA) as error:
        ia.recomendar(GUSTO, libros)

    assert error.value.codigo == 504


def test_si_gemini_responde_con_un_error_el_error_es_502_con_su_codigo(
    usar_cliente_falso, libros
):
    usar_cliente_falso(
        error=errors.APIError(
            500, {"error": {"code": 500, "message": "Internal error", "status": "INTERNAL"}}
        )
    )

    with pytest.raises(ErrorDelProveedorIA) as error:
        ia.recomendar(GUSTO, libros)

    assert error.value.codigo == 502
    assert str(error.value) == "Gemini respondió con un error 500: Internal error"


def test_si_gemini_no_contesta_json_el_error_es_502(usar_cliente_falso, libros):
    usar_cliente_falso(texto="Claro, te recomiendo Pedro Páramo.")

    with pytest.raises(ErrorDelProveedorIA) as error:
        ia.recomendar(GUSTO, libros)

    assert error.value.codigo == 502


def test_una_respuesta_valida_se_convierte_en_recomendaciones(usar_cliente_falso, libros):
    falso = usar_cliente_falso(
        texto='{"recomendaciones": [{"libro_id": 2, "motivo": "Cuentos cortos de Rulfo."}]}'
    )

    recomendaciones = ia.recomendar(GUSTO, libros)

    assert recomendaciones == [ia.Recomendacion(libro_id=2, motivo="Cuentos cortos de Rulfo.")]
    # El prompt lleva el catálogo completo y el gusto del lector.
    assert "1 | Pedro Páramo | Juan Rulfo | Fondo de Cultura Económica" in falso.pedido["contents"]
    assert "2 | El llano en llamas | Juan Rulfo | Fondo de Cultura Económica" in falso.pedido["contents"]
    assert GUSTO in falso.pedido["contents"]
    # Pide JSON con el esquema de Pydantic, al modelo del .env y con límite de espera.
    assert falso.pedido["model"] == configuracion.modelo_gemini
    assert falso.pedido["config"].response_mime_type == "application/json"
    assert falso.pedido["config"].response_json_schema == ia.Recomendaciones.model_json_schema()
    assert falso.argumentos_del_cliente["http_options"].timeout == 20_000
