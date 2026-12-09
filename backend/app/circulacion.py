from app.excepciones import (
    LibroNoEncontradoError,
    LibroPrestadoError,
    PrestamoNoEncontradoError,
    UsuarioNoEncontradoError,
)
from app.modelos import Libro, Prestamo, Usuario


class Circulacion:
    """El mostrador de préstamos: presta libros y recibe devoluciones.

    Como `Catalogo`, guarda la sesión y lanza excepciones del dominio en vez de devolver
    `None`; quien la usa (la API) decide qué código HTTP corresponde a cada una.
    """

    def __init__(self, sesion):
        self._sesion = sesion

    def prestar(self, usuario_id, libro_id, fecha_entrega):
        if self._sesion.get(Usuario, usuario_id) is None:
            raise UsuarioNoEncontradoError(f"No existe un usuario con ese id: {usuario_id}")
        if self._sesion.get(Libro, libro_id) is None:
            raise LibroNoEncontradoError(f"No existe un libro con ese id: {libro_id}")
        if self.prestamo_activo(libro_id) is not None:
            raise LibroPrestadoError(f"El libro {libro_id} está prestado y no se ha devuelto")

        prestamo = Prestamo(usuario_id=usuario_id, libro_id=libro_id, fecha_entrega=fecha_entrega)
        self._sesion.add(prestamo)
        self._sesion.commit()
        return prestamo

    def prestamo_activo(self, libro_id):
        """El préstamo de ese libro que todavía no se devuelve, o None si está en el estante."""
        return (
            self._sesion.query(Prestamo)
            .filter(Prestamo.libro_id == libro_id, Prestamo.fecha_devolucion.is_(None))
            .first()
        )

    def devolver(self, prestamo_id):
        prestamo = self._sesion.get(Prestamo, prestamo_id)
        if prestamo is None:
            raise PrestamoNoEncontradoError(f"No existe un préstamo con id {prestamo_id}")
        prestamo.devolver()
        self._sesion.commit()
        return prestamo
