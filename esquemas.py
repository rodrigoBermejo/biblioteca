from pydantic import BaseModel, ConfigDict, Field, field_validator


class LibroLeer(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    autor_id: int
    editorial_id: int


class LibroCrear(BaseModel):
    nombre: str = Field(min_length=1, max_length=2000)
    autor_id: int = Field(ge=1)
    editorial_id: int = Field(ge=1)

    @field_validator("nombre")
    @classmethod
    def no_solo_espacios(cls, valor: str) -> str:
        if not valor.strip():
            raise ValueError("El nombre no puede ser solo espacios")
        return valor


class LibroActualizar(LibroCrear):
    pass


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
