"""Add shared pattern attribute definitions and per-pattern values."""

import sqlalchemy as sa
from alembic import op

revision = "51c49ad87d30"
down_revision = "82379bbef013"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "pattern_attributes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.UniqueConstraint("name", name="uq_pattern_attribute_name"),
    )
    op.create_table(
        "pattern_attribute_values",
        sa.Column("pattern_id", sa.Integer(), sa.ForeignKey("load_patterns.id"), primary_key=True),
        sa.Column("attribute_id", sa.Integer(), sa.ForeignKey("pattern_attributes.id"), primary_key=True),
        sa.Column("value", sa.String(500), nullable=False),
    )


def downgrade():
    op.drop_table("pattern_attribute_values")
    op.drop_table("pattern_attributes")
