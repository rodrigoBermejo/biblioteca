from pathlib import Path

from pydantic import Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/.env, sin importar desde qué carpeta se corra el programa.
RUTA_ENV = Path(__file__).resolve().parent.parent / ".env"


class Configuracion(BaseSettings):
    """Lee cada variable del .env (o del sistema) y revisa que tenga el tipo correcto.

    Los atributos van en snake_case; pydantic-settings los busca en el .env en mayúsculas:
    url_base_de_datos <- URL_BASE_DE_DATOS.
    """

    model_config = SettingsConfigDict(env_file=RUTA_ENV, env_file_encoding="utf-8", extra="ignore")

    url_base_de_datos: str
    url_base_de_pruebas: str
    clave_secreta: str = Field(min_length=32)
    minutos_vigencia: int = Field(gt=0)
    correo_bibliotecaria: str
    contrasena_bibliotecaria: str
    # Opcionales: sin key la API arranca igual y solo /recomendaciones responde 503.
    gemini_api_key: str = ""
    modelo_gemini: str = "gemini-3.5-flash-lite"


def cargar_configuracion(archivo_env: Path = RUTA_ENV) -> Configuracion:
    try:
        return Configuracion(_env_file=archivo_env)
    except ValidationError as error:
        variables = sorted({str(detalle["loc"][0]).upper() for detalle in error.errors()})
        raise RuntimeError(
            f"Revisa {archivo_env}: faltan o tienen un valor inválido estas variables: "
            f"{', '.join(variables)}. Usa .env.example como guía."
        ) from None


configuracion = cargar_configuracion()
