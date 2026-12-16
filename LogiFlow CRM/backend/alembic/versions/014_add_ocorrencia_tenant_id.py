"""add tenant_id to ocorrencias

Revision ID: 014
Revises: 013
Create Date: 2026-12-16

Sprint 1 (completar isolamento): a tabela `ocorrencias` não tinha
`tenant_id` — ocorrências persistidas não podiam ser filtradas por
tenant. A coluna nasce nullable para não quebrar linhas legadas;
novas ocorrências são sempre gravadas com o tenant do request.
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '014'
down_revision = '013'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'ocorrencias',
        sa.Column('tenant_id', sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        'fk_ocorrencias_tenant_id', 'ocorrencias', 'tenants', ['tenant_id'], ['id']
    )
    op.create_index('ix_ocorrencias_tenant_id', 'ocorrencias', ['tenant_id'])

    # Manutenções de veículos saem do dict em memória para o banco.
    op.create_table(
        'veiculo_manutencoes',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('veiculo_id', sa.Integer(), nullable=False),
        sa.Column('tenant_id', sa.Integer(), nullable=True),
        sa.Column('tipo', sa.String(50), nullable=False),
        sa.Column('data', sa.DateTime(), nullable=False),
        sa.Column('km_atual', sa.Integer(), nullable=True),
        sa.Column('descricao', sa.Text(), nullable=True),
        sa.Column('valor', sa.Float(), nullable=True),
        sa.Column('oficina', sa.String(255), nullable=True),
        sa.Column('pecas_trocadas', sa.Text(), nullable=True),
        sa.Column('proxima_km', sa.Integer(), nullable=True),
        sa.Column('proxima_data', sa.DateTime(), nullable=True),
        sa.Column('observacoes', sa.Text(), nullable=True),
        sa.Column('registrado_em', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['veiculo_id'], ['veiculos.id']),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_veiculo_manutencoes_veiculo_id', 'veiculo_manutencoes', ['veiculo_id'])
    op.create_index('ix_veiculo_manutencoes_tenant_id', 'veiculo_manutencoes', ['tenant_id'])


def downgrade():
    op.drop_index('ix_veiculo_manutencoes_tenant_id', table_name='veiculo_manutencoes')
    op.drop_index('ix_veiculo_manutencoes_veiculo_id', table_name='veiculo_manutencoes')
    op.drop_table('veiculo_manutencoes')
    op.drop_index('ix_ocorrencias_tenant_id', table_name='ocorrencias')
    op.drop_constraint('fk_ocorrencias_tenant_id', 'ocorrencias', type_='foreignkey')
    op.drop_column('ocorrencias', 'tenant_id')
