from app.modelos import Libro
from app.excepciones import LibroNoEncontradoError


class Catalogo:
    def __init__(self, sesion):
        self._sesion = sesion

    def agregar_libro(self, nombre, autor_id, editorial_id, categoria_id):
        libro = Libro(
            nombre=nombre,
            autor_id=autor_id,
            editorial_id=editorial_id,
            categoria_id=categoria_id,
        )
        self._sesion.add(libro)
        self._sesion.commit()
        return libro

    def listar_libros(self):
        for libro in self._sesion.query(Libro).order_by(Libro.id).all():
            print(libro.mostrar())

    def buscar(self, libro_id):
        libro = self._sesion.get(Libro, libro_id)
        if libro is None:
            raise LibroNoEncontradoError(f"No existe un libro con id {libro_id}")
        return libro

    def total_libros(self):
        return self._sesion.query(Libro).count()
