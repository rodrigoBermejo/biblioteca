from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AutorLeer(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str


class EditorialLeer(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str


class CategoriaLeer(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str


class UsuarioLeer(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    edad: int
    direccion: str


class PrestamoLeer(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    usuario_id: int
    libro_id: int
    fecha_inicio: date
    fecha_entrega: date
    fecha_devolucion: date | None


class ResenaLeer(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    usuario_id: int
    libro_id: int
    calificacion: int
    comentario: str
    fecha: date


class PrestamoCrear(BaseModel):
    usuario_id: int = Field(ge=1)
    libro_id: int = Field(ge=1)
    fecha_entrega: date

    @field_validator("fecha_entrega")
    @classmethod
    def despues_de_hoy(cls, valor: date) -> date:
        if valor <= date.today():
            raise ValueError("La fecha de entrega tiene que ser posterior a hoy")
        return valor


class LibroLeer(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    autor_id: int
    editorial_id: int
    categoria_id: int


class LibroCrear(BaseModel):
    nombre: str = Field(min_length=1, max_length=200)
    autor_id: int = Field(ge=1)
    editorial_id: int = Field(ge=1)
    categoria_id: int = Field(ge=1)

    @field_validator("nombre")
    @classmethod
    def no_solo_espacios(cls, valor: str) -> str:
        if not valor.strip():
            raise ValueError("El nombre no puede ser solo espacios")
        return valor


class LibroActualizar(LibroCrear):
    pass


class PedidoDeRecomendacion(BaseModel):
    gusto: str = Field(min_length=3, max_length=300)

    @field_validator("gusto")
    @classmethod
    def no_solo_espacios(cls, valor: str) -> str:
        if not valor.strip():
            raise ValueError("El gusto no puede ser solo espacios")
        return valor


class RecomendacionLeer(BaseModel):
    libro_id: int
    nombre: str
    motivo: str


class BibliotecarioLeer(BaseModel):
    """Sin contrasena_hash: el hash nunca sale de la base."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    turno: str
    correo: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
