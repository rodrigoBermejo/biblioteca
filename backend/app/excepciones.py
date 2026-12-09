class LibroNoEncontradoError(Exception):
    pass


class UsuarioNoEncontradoError(Exception):
    pass


class LibroPrestadoError(Exception):
    """El libro tiene un préstamo sin devolver: no se puede prestar otra vez."""


class PrestamoNoEncontradoError(Exception):
    pass


class PrestamoYaDevueltoError(Exception):
    """El préstamo ya tiene fecha de devolución: un libro no se devuelve dos veces."""


class ErrorDelProveedorIA(Exception):
    """Algo salió mal al pedirle la recomendación a Gemini.

    `codigo` es el código HTTP con el que la API le responde a quien preguntó:
    503 si falta la API key, 504 si Gemini tardó demasiado y 502 para cualquier otro error.
    """

    def __init__(self, codigo: int, mensaje: str):
        super().__init__(mensaje)
        self.codigo = codigo
