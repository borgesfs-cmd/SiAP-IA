"""Baterias de pesquisa e organização do acervo, sem alteração de dados existentes."""
from alembic import op
import sqlalchemy as sa

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "baterias_pesquisa",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nome", sa.String(120), nullable=False),
        sa.Column("nome_chave", sa.String(240), nullable=False),
        sa.Column("revisao", sa.Integer(), nullable=False),
        sa.Column("descricao", sa.Text(), nullable=False),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("nome_chave", "revisao"),
    )
    op.create_table(
        "itens_bateria_pesquisa",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("bateria_id", sa.Integer(), sa.ForeignKey("baterias_pesquisa.id"), nullable=False),
        sa.Column("versao_id", sa.Integer(), sa.ForeignKey("versoes_instrumento.id"), nullable=False),
        sa.Column("ordem", sa.Integer(), nullable=False),
        sa.UniqueConstraint("bateria_id", "versao_id"),
        sa.UniqueConstraint("bateria_id", "ordem"),
    )


def downgrade():
    op.drop_table("itens_bateria_pesquisa")
    op.drop_table("baterias_pesquisa")
