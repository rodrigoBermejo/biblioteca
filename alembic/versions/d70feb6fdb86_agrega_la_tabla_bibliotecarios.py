"""agrega la tabla bibliotecarios

Revision ID: d70feb6fdb86
Revises: e2112d6bbbf7
Create Date: 2026-11-24 20:19:13.853516

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd70feb6fdb86'
down_revision: Union[str, Sequence[str], None] = 'e2112d6bbbf7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Migracion vacia a proposito. Se autogenero contra una BD que todavia no estaba
# en e2112d6bbbf7, asi que volvia a crear las 5 tablas de esa revision y
# `alembic upgrade head` fallaba en una BD nueva (DuplicateTable). La tabla
# bibliotecarios se crea en 31404f4d27b2. Se conserva el archivo para no romper
# la cadena de revisiones de las BD que ya pasaron por aqui.


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
