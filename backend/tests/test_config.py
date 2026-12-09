import secrets

import pytest
from app.config import cargar_configuracion

NOMBRES = [
    "URL_BASE_DE_DATOS",
    "URL_BASE_DE_PRUEBAS",
    "CLAVE_SECRETA",
    "MINUTOS_VIGENCIA",
    "CORREO_BIBLIOTECARIA",
    "CONTRASENA_BIBLIOTECARIA",
    "GEMINI_API_KEY",
    "MODELO_GEMINI",
]


@pytest.fixture
def sin_variables_del_sistema(monkeypatch):
    # Que solo cuente el .env de la prueba, no lo que haya en la terminal.
    for nombre in NOMBRES:
        monkeypatch.delenv(nombre, raising=False)


def escribir_env(carpeta, **valores):
    completos = {
        "URL_BASE_DE_DATOS": "postgresql+psycopg://usuario:clave@localhost:5432/biblioteca",
        "URL_BASE_DE_PRUEBAS": "postgresql+psycopg://usuario:clave@localhost:5432/biblioteca_pruebas",
        "CLAVE_SECRETA": secrets.token_urlsafe(48),
        "MINUTOS_VIGENCIA": "30",
        "CORREO_BIBLIOTECARIA": "ximena@inadaptados.mx",
        "CONTRASENA_BIBLIOTECARIA": secrets.token_urlsafe(12),
    }
    completos.update(valores)
    archivo = carpeta / ".env"
    archivo.write_text(
        "".join(f"{nombre}={valor}\n" for nombre, valor in completos.items() if valor is not None),
        encoding="utf-8",
    )
    return archivo


def test_un_env_completo_se_lee_con_sus_tipos(tmp_path, sin_variables_del_sistema):
    configuracion = cargar_configuracion(escribir_env(tmp_path, MINUTOS_VIGENCIA="45"))

    assert configuracion.minutos_vigencia == 45
    assert configuracion.correo_bibliotecaria == "ximena@inadaptados.mx"


def test_si_falta_la_clave_secreta_truena_diciendo_cual_falta(tmp_path, sin_variables_del_sistema):
    with pytest.raises(RuntimeError, match="CLAVE_SECRETA"):
        cargar_configuracion(escribir_env(tmp_path, CLAVE_SECRETA=None))


def test_una_clave_secreta_corta_no_se_acepta(tmp_path, sin_variables_del_sistema):
    with pytest.raises(RuntimeError, match="CLAVE_SECRETA"):
        cargar_configuracion(escribir_env(tmp_path, CLAVE_SECRETA="cambia-esto"))


def test_minutos_de_vigencia_que_no_son_numero_no_se_aceptan(tmp_path, sin_variables_del_sistema):
    with pytest.raises(RuntimeError, match="MINUTOS_VIGENCIA"):
        cargar_configuracion(escribir_env(tmp_path, MINUTOS_VIGENCIA="treinta"))


def test_sin_gemini_api_key_la_configuracion_carga_igual(tmp_path, sin_variables_del_sistema):
    # La key es opcional: sin ella la API arranca y solo el recomendador responde 503.
    configuracion = cargar_configuracion(escribir_env(tmp_path))

    assert configuracion.gemini_api_key == ""
    assert configuracion.modelo_gemini
