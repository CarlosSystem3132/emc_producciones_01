"""fase 3 documentos y difusion

Revisión: pendiente
Padre: 'f2a1b2c3d4e5'

Fase 3 (docs/04 §1.4–§1.5): tablas `campaigns` (campañas de difusión por
lotes, AF-06) y `approvals` (aprobación humana de documentos, AF-07). Además
`outbound_messages.campaign_id` y `outbound_messages.document_id` pasan a ser
claves foráneas reales.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = 'a7c3e5f1b2d4'
down_revision = 'f2a1b2c3d4e5'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'campaigns',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('name', sa.String(120), nullable=False),
        sa.Column('segment', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default='{}'),
        sa.Column('template_version_id', sa.Uuid(),
                  sa.ForeignKey('template_versions.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('sender_account_id', sa.Uuid(),
                  sa.ForeignKey('sender_accounts.id', ondelete='SET NULL'), nullable=True),
        sa.Column('status', sa.String(20), nullable=False, server_default='borrador'),
        sa.Column('daily_cap', sa.Integer(), nullable=False, server_default='50'),
        sa.Column('batch_size', sa.Integer(), nullable=False, server_default='10'),
        sa.Column('interval_min', sa.Integer(), nullable=False, server_default='20'),
        sa.Column('interval_max', sa.Integer(), nullable=False, server_default='40'),
        sa.Column('window', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default='{}'),
        sa.Column('followup_days', sa.Integer(), nullable=True),
        sa.Column('starts_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint(
            "status IN ('borrador','programada','en_curso','pausada','finalizada','cancelada')",
            name='ck_campaigns_status',
        ),
    )
    op.create_table(
        'approvals',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('entity_type', sa.String(40), nullable=False),
        sa.Column('entity_id', sa.String(40), nullable=False),
        sa.Column('requested_by_kind', sa.String(20), nullable=False),
        sa.Column('status', sa.String(20), nullable=False, server_default='pendiente'),
        sa.Column('decided_by', sa.Uuid(),
                  sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('decided_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('notes', sa.String(1000), nullable=False, server_default=''),
        sa.CheckConstraint(
            "status IN ('pendiente','aprobado','rechazado')", name='ck_approvals_status'
        ),
    )
    op.create_index('ix_approvals_entity', 'approvals', ['entity_type', 'entity_id'])

    op.create_foreign_key(
        'fk_outbound_campaign', 'outbound_messages', 'campaigns',
        ['campaign_id'], ['id'], ondelete='SET NULL',
    )
    op.create_foreign_key(
        'fk_outbound_document', 'outbound_messages', 'documents',
        ['document_id'], ['id'], ondelete='SET NULL',
    )
    op.create_index('ix_outbound_campaign', 'outbound_messages', ['campaign_id'])


def downgrade() -> None:
    op.drop_index('ix_outbound_campaign', table_name='outbound_messages')
    op.drop_constraint('fk_outbound_document', 'outbound_messages', type_='foreignkey')
    op.drop_constraint('fk_outbound_campaign', 'outbound_messages', type_='foreignkey')
    op.drop_index('ix_approvals_entity', table_name='approvals')
    op.drop_table('approvals')
    op.drop_table('campaigns')
