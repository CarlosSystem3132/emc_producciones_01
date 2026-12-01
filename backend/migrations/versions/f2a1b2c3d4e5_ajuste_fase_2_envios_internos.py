"""ajuste fase 2 envios internos

Revisión: pendiente
Padre: 'c4f8a2109b37'

Los mensajes internos (avisos al ejecutivo, comunicados, alertas) no tienen
empresa asociada: `outbound_messages.company_id` admite NULL. Las demás
columnas siguen el modelo de `docs/04` §1.4.
"""
from alembic import op
import sqlalchemy as sa

revision = 'f2a1b2c3d4e5'
down_revision = 'c4f8a2109b37'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column('outbound_messages', 'company_id', existing_type=sa.Uuid(), nullable=True)


def downgrade() -> None:
    op.alter_column('outbound_messages', 'company_id', existing_type=sa.Uuid(), nullable=False)
