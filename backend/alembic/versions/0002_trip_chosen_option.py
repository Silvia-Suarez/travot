"""trips.chosen_option_id (destination picked by the user, used to resume the graph)

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("trips", sa.Column("chosen_option_id", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("trips", "chosen_option_id")
