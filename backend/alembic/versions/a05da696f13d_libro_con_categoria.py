"""libro con categoria

Revision ID: a05da696f13d
Revises: c718d6e62134
Create Date: 2026-12-09 11:29:53.037889

Autogenerada y ajustada a mano. Lo generado agregaba categoria_id como NOT NULL de un jalón, y eso
truena en una base que ya tiene libros: Postgres no sabe qué categoría ponerles. Se hace en tres
movimientos:

1. Se agrega la columna permitiendo NULL.
2. Si ya hay libros, se crea la categoría "Sin categoría" y se les asigna. En una base vacía (un
   clon nuevo) no se crea: la semilla pone las categorías de verdad.
3. Ya sin NULL, la columna se vuelve obligatoria y se agrega la llave foránea.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a05da696f13d'
down_revision: Union[str, Sequence[str], None] = 'c718d6e62134'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CATEGORIA_POR_OMISION = "Sin categoría"
LLAVE_FORANEA = "libros_categoria_id_fkey"


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('libros', sa.Column('categoria_id', sa.Integer(), nullable=True))

    op.execute(
        sa.text(
            "INSERT INTO categorias (nombre) SELECT :nombre "
            "WHERE EXISTS (SELECT 1 FROM libros) "
            "ON CONFLICT (nombre) DO NOTHING"
        ).bindparams(nombre=CATEGORIA_POR_OMISION)
    )
    op.execute(
        sa.text(
            "UPDATE libros SET categoria_id = "
            "(SELECT id FROM categorias WHERE nombre = :nombre) "
            "WHERE categoria_id IS NULL"
        ).bindparams(nombre=CATEGORIA_POR_OMISION)
    )

    op.alter_column('libros', 'categoria_id', nullable=False)
    op.create_foreign_key(LLAVE_FORANEA, 'libros', 'categorias', ['categoria_id'], ['id'])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(LLAVE_FORANEA, 'libros', type_='foreignkey')
    op.drop_column('libros', 'categoria_id')
    # Ningún libro la usa ya; si alguien le colgó otra cosa, la llave foránea lo impediría.
    op.execute(
        sa.text("DELETE FROM categorias WHERE nombre = :nombre").bindparams(
            nombre=CATEGORIA_POR_OMISION
        )
    )
