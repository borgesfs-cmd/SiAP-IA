"""Materiais privados da avaliação, no mesmo banco operacional."""
from alembic import op
import sqlalchemy as sa

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("avaliacoes", sa.Column("fluxo_entrada", sa.String(30), nullable=False, server_default="avaliacao"))
    op.create_table("anexos_avaliacao",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("avaliacao_id", sa.Integer(), sa.ForeignKey("avaliacoes.id"), nullable=False),
        sa.Column("aplicacao_id", sa.Integer(), sa.ForeignKey("aplicacoes_instrumento.id"), nullable=True),
        sa.Column("categoria", sa.String(40), nullable=False),
        sa.Column("descricao", sa.String(500), nullable=False),
        sa.Column("tipo", sa.String(100), nullable=False),
        sa.Column("extensao", sa.String(10), nullable=False),
        sa.Column("tamanho", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("conteudo", sa.LargeBinary(), nullable=False),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_anexos_avaliacao_avaliacao_id", "anexos_avaliacao", ["avaliacao_id"])


def downgrade():
    op.drop_index("ix_anexos_avaliacao_avaliacao_id", table_name="anexos_avaliacao")
    op.drop_table("anexos_avaliacao")
    op.drop_column("avaliacoes", "fluxo_entrada")
