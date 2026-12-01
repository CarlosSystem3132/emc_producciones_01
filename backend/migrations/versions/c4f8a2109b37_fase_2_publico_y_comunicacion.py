"""fase 2 publico y comunicacion

Revisión: 'c4f8a2109b37'
Padre: '7391f4a2d0db'

Tablas de `docs/04` §1.4 que necesita la Fase 2: documentos (constancia),
plantillas y layouts (la constancia es un documento con su versión de plantilla),
chat con preguntas frecuentes y comunicados.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = 'c4f8a2109b37'
down_revision = '7391f4a2d0db'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('layouts',
    sa.Column('name', sa.String(length=120), nullable=False),
    sa.Column('theme', postgresql.JSONB(astext_type=sa.Text()), server_default='{}', nullable=False),
    sa.Column('version', sa.Integer(), server_default='1', nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('name', name='uq_layouts_name')
    )
    op.create_table('templates',
    sa.Column('kind', sa.String(length=30), nullable=False),
    sa.Column('name', sa.String(length=120), nullable=False),
    sa.Column('channel', sa.String(length=20), nullable=False),
    sa.Column('layout_ref', sa.String(length=120), nullable=True),
    sa.Column('is_default', sa.Boolean(), server_default='false', nullable=False),
    sa.Column('status', sa.String(length=20), server_default='borrador', nullable=False),
    sa.Column('current_version_id', sa.Uuid(), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("kind IN ('constancia','invitacion','invitacion_comercial','propuesta','contrato','nutricion')", name='ck_templates_kind'),
    sa.CheckConstraint("channel IN ('pdf','correo_texto')", name='ck_templates_channel'),
    sa.CheckConstraint("status IN ('borrador','activa','archivada')", name='ck_templates_status'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('template_versions',
    sa.Column('template_id', sa.Uuid(), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('subject', sa.String(length=255), nullable=True),
    sa.Column('body', postgresql.JSONB(astext_type=sa.Text()), server_default='[]', nullable=False),
    sa.Column('variables_used', postgresql.JSONB(astext_type=sa.Text()), server_default='[]', nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('approved_by', sa.Uuid(), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['template_id'], ['templates.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['approved_by'], ['users.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('template_id', 'version', name='uq_template_versions_template_version')
    )
    op.create_foreign_key(
        'fk_templates_current_version', 'templates', 'template_versions',
        ['current_version_id'], ['id'], ondelete='SET NULL',
    )
    op.create_table('documents',
    sa.Column('kind', sa.String(length=30), nullable=False),
    sa.Column('lead_id', sa.Uuid(), nullable=True),
    sa.Column('company_id', sa.Uuid(), nullable=False),
    sa.Column('template_version_id', sa.Uuid(), nullable=False),
    sa.Column('data_snapshot', postgresql.JSONB(astext_type=sa.Text()), server_default='{}', nullable=False),
    sa.Column('edited_blocks', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('status', sa.String(length=20), server_default='borrador', nullable=False),
    sa.Column('file_key', sa.String(length=255), nullable=True),
    sa.Column('created_by_kind', sa.String(length=20), server_default='sistema', nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('approved_by', sa.Uuid(), nullable=True),
    sa.Column('approved_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('sent_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('code', sa.String(length=30), nullable=False),
    sa.Column('valid_until', sa.DateTime(timezone=True), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("kind IN ('constancia','invitacion','invitacion_comercial','propuesta','contrato','nutricion')", name='ck_documents_kind'),
    sa.CheckConstraint("status IN ('borrador','en_revision','aprobado','enviado','anulado')", name='ck_documents_status'),
    sa.CheckConstraint("created_by_kind IN ('agente','usuario','sistema')", name='ck_documents_created_by_kind'),
    sa.ForeignKeyConstraint(['lead_id'], ['leads.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['company_id'], ['companies.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['template_version_id'], ['template_versions.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['approved_by'], ['users.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('code', name='uq_documents_code')
    )
    op.create_index('ix_documents_lead_status', 'documents', ['lead_id', 'status'])
    op.execute("CREATE SEQUENCE IF NOT EXISTS document_code_seq")

    op.create_table('conversations',
    sa.Column('session_id', sa.String(length=64), nullable=False),
    sa.Column('lead_id', sa.Uuid(), nullable=True),
    sa.Column('intent', sa.String(length=40), server_default='', nullable=False),
    sa.Column('status', sa.String(length=20), server_default='abierta', nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("status IN ('abierta','derivada','cerrada')", name='ck_conversations_status'),
    sa.ForeignKeyConstraint(['lead_id'], ['leads.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_conversations_session', 'conversations', ['session_id'])
    op.create_table('chat_messages',
    sa.Column('conversation_id', sa.Uuid(), nullable=False),
    sa.Column('role', sa.String(length=20), nullable=False),
    sa.Column('content', sa.Text(), nullable=False),
    sa.Column('provider', sa.String(length=40), nullable=True),
    sa.Column('model', sa.String(length=80), nullable=True),
    sa.Column('tokens', sa.Integer(), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("role IN ('usuario','asistente','sistema')", name='ck_chat_messages_role'),
    sa.ForeignKeyConstraint(['conversation_id'], ['conversations.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('faq_items',
    sa.Column('question', sa.Text(), nullable=False),
    sa.Column('answer', sa.Text(), nullable=False),
    sa.Column('keywords', postgresql.ARRAY(sa.Text()), server_default='{}', nullable=False),
    sa.Column('language', sa.String(length=10), server_default='es', nullable=False),
    sa.Column('active', sa.Boolean(), server_default='true', nullable=False),
    sa.Column('search', postgresql.TSVECTOR(), sa.Computed(
        "to_tsvector('spanish', coalesce(question, '') || ' ' || coalesce(answer, ''))",
        persisted=True,
    ), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_faq_items_search', 'faq_items', ['search'], postgresql_using='gin')

    op.create_table('announcements',
    sa.Column('title', sa.String(length=200), nullable=False),
    sa.Column('body', sa.Text(), nullable=False),
    sa.Column('audience', sa.String(length=20), nullable=False),
    sa.Column('audience_user_id', sa.Uuid(), nullable=True),
    sa.Column('priority', sa.String(length=10), server_default='normal', nullable=False),
    sa.Column('starts_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('ends_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('published_by', sa.Uuid(), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("audience IN ('todos','ejecutivo')", name='ck_announcements_audience'),
    sa.CheckConstraint("priority IN ('normal','alta')", name='ck_announcements_priority'),
    sa.ForeignKeyConstraint(['audience_user_id'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['published_by'], ['users.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('announcement_reads',
    sa.Column('announcement_id', sa.Uuid(), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('read_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['announcement_id'], ['announcements.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('announcement_id', 'user_id')
    )


def downgrade() -> None:
    op.drop_table('announcement_reads')
    op.drop_table('announcements')
    op.drop_index('ix_faq_items_search', table_name='faq_items')
    op.drop_table('faq_items')
    op.drop_table('chat_messages')
    op.drop_index('ix_conversations_session', table_name='conversations')
    op.drop_table('conversations')
    op.execute("DROP SEQUENCE IF EXISTS document_code_seq")
    op.drop_index('ix_documents_lead_status', table_name='documents')
    op.drop_table('documents')
    op.drop_constraint('fk_templates_current_version', 'templates', type_='foreignkey')
    op.drop_table('template_versions')
    op.drop_table('templates')
    op.drop_table('layouts')
