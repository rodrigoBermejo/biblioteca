"""Prepara y levanta la API de la biblioteca en Windows, macOS o Linux.

    python iniciar.py                crea la base si falta, la migra, la siembra y levanta la API
    python iniciar.py --desde-cero   lo mismo, pero antes borra la base de desarrollo

Córrelo con el Python del entorno virtual donde instalaste backend/requirements.txt.
"""

import argparse
import secrets
import signal
import socket
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
BACKEND = RAIZ / "backend"
ARCHIVO_ENV = BACKEND / ".env"
PLANTILLA_ENV = BACKEND / ".env.example"
HOST = "127.0.0.1"
PUERTO = 8000


def salir_con_error(mensaje: str) -> None:
    print(f"\nERROR: {mensaje}")
    sys.exit(1)


def revisar_python() -> None:
    if sys.version_info < (3, 14):
        version = ".".join(map(str, sys.version_info[:3]))
        salir_con_error(f"Este proyecto pide Python 3.14 o más nuevo y estás usando {version}.")


def preparar_env() -> None:
    """Si no hay backend/.env, lo copia de la plantilla con una CLAVE_SECRETA aleatoria."""
    if ARCHIVO_ENV.exists():
        return

    texto = PLANTILLA_ENV.read_text(encoding="utf-8")
    texto = texto.replace("CLAVE_SECRETA=cambia-esto", f"CLAVE_SECRETA={secrets.token_urlsafe(48)}")
    ARCHIVO_ENV.write_text(texto, encoding="utf-8")

    print(f"No había {ARCHIVO_ENV}, así que lo copié de {PLANTILLA_ENV.name}.")
    print("La CLAVE_SECRETA ya es aleatoria. REVISA el archivo antes de seguir usándolo:")
    print("  - URL_BASE_DE_DATOS y URL_BASE_DE_PRUEBAS: usuario y contraseña de tu PostgreSQL.")
    print("  - CONTRASENA_BIBLIOTECARIA: la contraseña con la que vas a iniciar sesión.")
    print("  - GEMINI_API_KEY (opcional): la key de Gemini para el recomendador; ver README.\n")


def importar_backend():
    """Importa el código de backend/ después de tener .env (la configuración se lee al importar)."""
    sys.path.insert(0, str(BACKEND))
    try:
        import uvicorn
        from app.basedatos import borrar_base
        from app.config import configuracion
        from preparacion import preparar_base
    except ModuleNotFoundError as error:
        salir_con_error(
            f"Falta la librería '{error.name}'. Activa tu entorno virtual e instala las "
            "dependencias:\n  python -m pip install -r backend/requirements.txt"
        )
    except RuntimeError as error:  # la configuración del .env está incompleta
        salir_con_error(str(error))
    return uvicorn, configuracion, preparar_base, borrar_base


def confirmar_borrado(nombre: str) -> bool:
    print(f"--desde-cero BORRA la base '{nombre}' con todos sus datos y la vuelve a crear.")
    try:
        respuesta = input(f"Para confirmar escribe el nombre de la base ({nombre}): ")
    except EOFError:
        return False
    return respuesta.strip() == nombre


def puerto_libre(host: str, puerto: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as prueba:
        return prueba.connect_ex((host, puerto)) != 0


def main() -> None:
    lector = argparse.ArgumentParser(description="Prepara y levanta la API de la biblioteca.")
    lector.add_argument(
        "--desde-cero",
        action="store_true",
        help="borra la base de desarrollo y la vuelve a crear (pide confirmación)",
    )
    argumentos = lector.parse_args()

    revisar_python()
    preparar_env()
    uvicorn, configuracion, preparar_base, borrar_base = importar_backend()

    from sqlalchemy.engine import make_url
    from sqlalchemy.exc import OperationalError

    url = configuracion.url_base_de_datos
    nombre = make_url(url).database

    if not puerto_libre(HOST, PUERTO):
        salir_con_error(f"El puerto {PUERTO} ya está ocupado. ¿Ya hay otra API corriendo?")

    try:
        if argumentos.desde_cero:
            if not confirmar_borrado(nombre):
                print("No confirmaste: no borré nada.")
                sys.exit(1)
            borrar_base(url)
            print(f"Base '{nombre}' borrada.")
        preparar_base(url)
    except OperationalError as error:
        salir_con_error(
            "No me pude conectar a PostgreSQL. Revisa que esté corriendo y que el usuario y la "
            f"contraseña de URL_BASE_DE_DATOS en {ARCHIVO_ENV} sean correctos.\n"
            f"Detalle: {error.orig}"
        )

    from app.api import app

    print(f"\nBase '{nombre}' lista. La API queda en http://{HOST}:{PUERTO}")
    print(f"  ¿Está viva?:   http://{HOST}:{PUERTO}/salud")
    print(f"  Documentación: http://{HOST}:{PUERTO}/docs")
    print(f"  Libros:        http://{HOST}:{PUERTO}/libros")
    print("Apágala con Ctrl+C.\n")

    # Uvicorn apaga la API con Ctrl+C y luego vuelve a lanzar la señal; Python la convierte en
    # KeyboardInterrupt. En Windows, Ctrl+Break llega como otra señal que mataría el proceso
    # de golpe: la tratamos igual que Ctrl+C.
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, signal.default_int_handler)
    try:
        uvicorn.run(app, host=HOST, port=PUERTO)
    except KeyboardInterrupt:
        pass
    print("API apagada.")


if __name__ == "__main__":
    main()
