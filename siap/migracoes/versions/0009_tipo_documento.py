"""Amplia o tipo documental para comportar relatório multiprofissional."""
from alembic import op
import sqlalchemy as sa

revision = '0009'
down_revision = '0008'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('documentos') as batch:
        batch.alter_column('tipo', existing_type=sa.String(20), type_=sa.String(40), existing_nullable=False)


def downgrade():
    if op.get_bind().scalar(sa.text('SELECT COUNT(*) FROM documentos WHERE length(tipo) > 20')):
        raise RuntimeError('Há tipos documentais com mais de 20 caracteres; a redução perderia dados.')
    with op.batch_alter_table('documentos') as batch:
        batch.alter_column('tipo', existing_type=sa.String(40), type_=sa.String(20), existing_nullable=False)
