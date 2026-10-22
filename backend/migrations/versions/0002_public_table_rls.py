"""Protect public tables used exclusively through the backend."""
from alembic import op
from rls_security import protect_public_tables

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade():
    if op.get_bind().dialect.name == 'postgresql':
        from alembic import context
        if context.is_offline_mode():
            raise RuntimeError('RLS migration requires online role and table inspection. Generate baseline SQL with target 0001.')
        protect_public_tables(op.get_bind())


def downgrade():
    # Intentionally retain protection: a rollback must not reopen public access.
    pass
