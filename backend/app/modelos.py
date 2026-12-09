from datetime import date

from app.basedatos import Base
from app.excepciones import PrestamoYaDevueltoError
from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship


class Autor(Base):
    __tablename__ = "autores"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(100), unique=True)

    libros: Mapped[list["Libro"]] = relationship(
        back_populates="autor", order_by="Libro.id"
    )

    def __repr__(self):
        return f"<Autor {self.id}: {self.nombre}>"


class Editorial(Base):
    __tablename__ = "editoriales"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(100), unique=True)

    libros: Mapped[list["Libro"]] = relationship(
        back_populates="editorial", order_by="Libro.id"
    )

    def __repr__(self):
        return f"<Editorial {self.id}: {self.nombre}>"


class Categoria(Base):
    __tablename__ = "categorias"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(50), unique=True)

    libros: Mapped[list["Libro"]] = relationship(
        back_populates="categoria", order_by="Libro.id"
    )

    def __repr__(self):
        return f"<Categoria {self.id}: {self.nombre}>"


class Libro(Base):
    __tablename__ = "libros"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(200))
    autor_id: Mapped[int] = mapped_column(ForeignKey("autores.id"))
    editorial_id: Mapped[int] = mapped_column(ForeignKey("editoriales.id"))
    categoria_id: Mapped[int] = mapped_column(ForeignKey("categorias.id"))

    autor: Mapped["Autor"] = relationship(back_populates="libros")
    editorial: Mapped["Editorial"] = relationship(back_populates="libros")
    categoria: Mapped["Categoria"] = relationship(back_populates="libros")

    prestamos: Mapped[list["Prestamo"]] = relationship(
        back_populates="libro", order_by="Prestamo.id"
    )

    usuarios: Mapped[list["Usuario"]] = relationship(
        secondary="prestamos", back_populates="libros", viewonly=True
    )

    def mostrar(self):
        return f"{self.nombre} - {self.autor.nombre} ({self.editorial.nombre})"

    def __repr__(self):
        return f"<Libro {self.id}: {self.nombre}>"


class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(100))
    edad: Mapped[int]
    direccion: Mapped[str] = mapped_column(String(200))

    prestamos: Mapped[list["Prestamo"]] = relationship(
        back_populates="usuario", order_by="Prestamo.id"
    )

    libros: Mapped[list["Libro"]] = relationship(
        secondary="prestamos", back_populates="usuarios", viewonly=True
    )

    def __repr__(self):
        return f"<Usuario {self.id}: {self.nombre}>"


class Prestamo(Base):
    __tablename__ = "prestamos"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    libro_id: Mapped[int] = mapped_column(ForeignKey("libros.id"))
    fecha_inicio: Mapped[date] = mapped_column(default=date.today)
    fecha_entrega: Mapped[date]
    # None mientras el libro siga prestado; la fecha en que volvió, cuando se devuelve.
    fecha_devolucion: Mapped[date | None]

    usuario: Mapped["Usuario"] = relationship(back_populates="prestamos")
    libro: Mapped["Libro"] = relationship(back_populates="prestamos")

    def devolver(self):
        """Marca hoy como el día en que el libro volvió al estante."""
        if self.fecha_devolucion is not None:
            raise PrestamoYaDevueltoError(
                f"El préstamo {self.id} ya se devolvió el {self.fecha_devolucion.isoformat()}"
            )
        self.fecha_devolucion = date.today()

    def __repr__(self):
        return f"<Prestamo usuario={self.usuario_id} libro={self.libro_id}>"


class Bibliotecario(Base):
    __tablename__ = "bibliotecarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(100))
    turno: Mapped[str] = mapped_column(String(20))
    correo: Mapped[str] = mapped_column(String(120), unique=True)
    contrasena_hash: Mapped[str] = mapped_column(String(80))

    def __repr__(self):
        return f"<Bibliotecario {self.id}:{self.correo}>"
