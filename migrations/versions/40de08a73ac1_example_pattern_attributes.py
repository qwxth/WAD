"""Provide initial attribute definitions for the lab."""

from alembic import op

revision = "40de08a73ac1"
down_revision = "51c49ad87d30"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        "INSERT INTO pattern_attributes (name) VALUES "
        "('Канал трафика'), ('Окно наблюдения') ON CONFLICT (name) DO NOTHING"
    )


def downgrade():
    """Keep definitions and any values that have been entered for them."""
