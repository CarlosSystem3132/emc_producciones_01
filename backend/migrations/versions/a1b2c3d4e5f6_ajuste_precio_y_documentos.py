"""ajuste precio paquetes y ciclo de documentos

Revisión: 'a1b2c3d4e5f6'
Padre: 'a7c3e5f1b2d4'

Alinea el esquema con `docs/04` (versión 1.4):
- Precio de paquetes individuales: dropea `packages.stands_count` y
  `lead_items.package_group_id` (un paquete = un stand; `docs/04` §1.8).
- Documentos sin aprobación por documento: estados `generado|enviado|anulado`;
  dropea `documents.approved_by`, `documents.approved_at` y la tabla `approvals`.
- Retira funcionalidad excluida (`docs/01` §3): tablas `announcements` y
  `announcement_reads` (comunicados).
"""
from alembic import op
import sqlalchemy as sa

revision = 'a1b2c3d4e5f6'
down_revision = 'a7c3e5f1b2d4'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # --- Precio de paquetes individuales ---
    op.drop_constraint('ck_packages_stands_count', 'packages', type_='check')
    op.drop_column('packages', 'stands_count')
    op.drop_column('lead_items', 'package_group_id')

    # --- Comunicados (excluido) ---
    op.drop_table('announcement_reads')
    op.drop_table('announcements')

    # --- Aprobación por documento (excluida) ---
    op.drop_index('ix_approvals_entity', table_name='approvals')
    op.drop_table('approvals')
    op.drop_column('documents', 'approved_by')
    op.drop_column('documents', 'approved_at')

    # --- Ciclo de documentos: generado | enviado | anulado ---
    op.execute(
        "UPDATE documents SET status = 'generado' "
        "WHERE status IN ('borrador','en_revision','aprobado')"
    )
    op.drop_constraint('ck_documents_status', 'documents', type_='check')
    op.create_check_constraint(
        'ck_documents_status', 'documents',
        "status IN ('generado','enviado','anulado')",
    )
    op.alter_column('documents', 'status', server_default='generado')


def downgrade() -> None:
    op.alter_column('documents', 'status', server_default='borrador')
    op.drop_constraint('ck_documents_status', 'documents', type_='check')
    op.create_check_constraint(
        'ck_documents_status', 'documents',
        "status IN ('borrador','en_revision','aprobado','enviado','anulado')",
    )
    op.execute("UPDATE documents SET status = 'aprobado' WHERE status = 'generado'")
    op.add_column('documents', sa.Column('approved_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('documents', sa.Column('approved_by', sa.Uuid(), nullable=True))
    op.create_table(
        'approvals',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('entity_type', sa.String(40), nullable=False),
        sa.Column('entity_id', sa.String(40), nullable=False),
        sa.Column('requested_by_kind', sa.String(20), nullable=False, server_default='usuario'),
        sa.Column('status', sa.String(20), nullable=False, server_default='pendiente'),
        sa.Column('decided_by', sa.Uuid(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('decided_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('notes', sa.String(1000), nullable=False, server_default=''),
    )
    op.create_index('ix_approvals_entity', 'approvals', ['entity_type', 'entity_id'])
    op.create_table(
        'announcements',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('title', sa.String(200), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('audience', sa.String(20), nullable=False),
        sa.Column('audience_user_id', sa.Uuid(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('priority', sa.String(10), nullable=False, server_default='normal'),
        sa.Column('starts_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('ends_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('published_by', sa.Uuid(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    )
    op.create_table(
        'announcement_reads',
        sa.Column('announcement_id', sa.Uuid(), sa.ForeignKey('announcements.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('user_id', sa.Uuid(), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('read_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    )
    op.add_column('lead_items', sa.Column('package_group_id', sa.Uuid(), nullable=True))
    op.add_column('packages', sa.Column('stands_count', sa.Integer(), server_default='1', nullable=False))
    op.create_check_constraint('ck_packages_stands_count', 'packages', 'stands_count >= 1')
