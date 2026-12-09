"""El recomendador del mostrador: le pide a Gemini hasta 3 libros del catálogo para un lector.

Usa el SDK oficial `google-genai`. Todo lo que pueda fallar del lado de Gemini sale de aquí como
`ErrorDelProveedorIA`, con el código HTTP que le toca; ningún error de la librería llega a api.py.
"""

import httpx2
from google import genai
from google.genai import errors, types
from pydantic import BaseModel

from app.config import configuracion
from app.excepciones import ErrorDelProveedorIA
from app.modelos import Libro

SEGUNDOS_DE_ESPERA = 20

INSTRUCCIONES = (
    "Eres el recomendador del mostrador de una biblioteca. La bibliotecaria te cuenta qué busca "
    "un lector y tú le sugieres hasta 3 libros. Solo puedes recomendar libros del catálogo que "
    "te paso, identificados por su id; nunca inventes un id ni un libro. Para cada uno escribe "
    "un motivo de una sola frase, en español, que explique por qué le puede gustar."
)


class Recomendacion(BaseModel):
    libro_id: int
    motivo: str


class Recomendaciones(BaseModel):
    """La forma exacta en la que le pedimos a Gemini que conteste."""

    recomendaciones: list[Recomendacion]


def armar_prompt(gusto: str, libros: list[Libro]) -> str:
    renglones = [
        f"{libro.id} | {libro.nombre} | {libro.autor.nombre} | {libro.editorial.nombre}"
        for libro in libros
    ]
    catalogo = "\n".join(renglones)
    return (
        "Catálogo (id | nombre | autor | editorial):\n"
        f"{catalogo}\n\n"
        f"Lo que busca el lector: {gusto}"
    )


def recomendar(gusto: str, libros: list[Libro]) -> list[Recomendacion]:
    # Hay que revisar la key nosotros: si le pasamos una vacía, el SDK busca GOOGLE_API_KEY o
    # GEMINI_API_KEY en las variables del sistema y usaría una key que no está en el .env.
    if not configuracion.gemini_api_key:
        raise ErrorDelProveedorIA(
            503, "El recomendador no está configurado: falta GEMINI_API_KEY en backend/.env"
        )

    opciones_http = types.HttpOptions(timeout=SEGUNDOS_DE_ESPERA * 1000)  # va en milisegundos
    configuracion_de_la_respuesta = types.GenerateContentConfig(
        system_instruction=INSTRUCCIONES,
        response_mime_type="application/json",
        response_json_schema=Recomendaciones.model_json_schema(),
    )

    # Esta es la frontera con un servicio externo: aquí sí atrapamos cualquier error, para que
    # la API siempre conteste con un código claro en vez de un 500.
    try:
        with genai.Client(
            api_key=configuracion.gemini_api_key, http_options=opciones_http
        ) as cliente:
            respuesta = cliente.models.generate_content(
                model=configuracion.modelo_gemini,
                contents=armar_prompt(gusto, libros),
                config=configuracion_de_la_respuesta,
            )
        return Recomendaciones.model_validate_json(respuesta.text).recomendaciones
    except httpx2.TimeoutException:
        raise ErrorDelProveedorIA(
            504, f"Gemini tardó más de {SEGUNDOS_DE_ESPERA} segundos en responder"
        ) from None
    except errors.APIError as error:
        raise ErrorDelProveedorIA(
            502, f"Gemini respondió con un error {error.code}: {error.message}"
        ) from None
    except Exception as error:
        raise ErrorDelProveedorIA(
            502, f"No se pudo obtener una recomendación de Gemini ({type(error).__name__})"
        ) from None


def obtener_recomendador():
    """La ruta recibe el recomendador con Depends: así las pruebas lo cambian por uno falso."""
    return recomendar
