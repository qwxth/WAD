"""Record publication date and require a password hash for every user."""

import sqlalchemy as sa
from alembic import op

revision = "82379bbef013"
down_revision = "c907c2d3140a"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("load_patterns", sa.Column("published_at", sa.DateTime(), nullable=True))
    # Historical publication dates are unknown. They remain NULL.
    # Disable password authentication for old seed accounts that had no password.
    op.execute("UPDATE users SET password_hash = '!' WHERE password_hash IS NULL")
    op.alter_column("users", "password_hash", existing_type=sa.String(255), nullable=False)


def downgrade():
    op.alter_column("users", "password_hash", existing_type=sa.String(255), nullable=True)
    op.execute("UPDATE users SET password_hash = NULL WHERE password_hash = '!'")
    op.drop_column("load_patterns", "published_at")
