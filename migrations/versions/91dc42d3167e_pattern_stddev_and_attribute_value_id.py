"""Store request-count deviation and give attribute values their own key."""

import sqlalchemy as sa
from alembic import op

revision = "91dc42d3167e"
down_revision = "40de08a73ac1"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("load_patterns", sa.Column("request_count_stddev", sa.Float(), nullable=True))
    op.add_column("pattern_attribute_values", sa.Column("id", sa.Integer(), sa.Identity(), nullable=False))
    op.create_unique_constraint(
        "uq_pattern_attribute_value", "pattern_attribute_values", ["pattern_id", "attribute_id"]
    )
    op.drop_constraint("pattern_attribute_values_pkey", "pattern_attribute_values", type_="primary")
    op.create_primary_key("pattern_attribute_values_pkey", "pattern_attribute_values", ["id"])


def downgrade():
    op.drop_constraint("pattern_attribute_values_pkey", "pattern_attribute_values", type_="primary")
    op.create_primary_key(
        "pattern_attribute_values_pkey", "pattern_attribute_values", ["pattern_id", "attribute_id"]
    )
    op.drop_constraint("uq_pattern_attribute_value", "pattern_attribute_values", type_="unique")
    op.drop_column("pattern_attribute_values", "id")
    op.drop_column("load_patterns", "request_count_stddev")
