"""Real NHL/KHL games and free predictions (Prediction Pass).

Revision ID: 0003
Revises: 0002
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "real_matches",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("league", sa.String(8), nullable=False),
        sa.Column("source", sa.String(16), nullable=False),
        sa.Column("external_id", sa.String(32), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("home_code", sa.String(8), nullable=False),
        sa.Column("away_code", sa.String(8), nullable=False),
        sa.Column("home_name", sa.String(64), nullable=False),
        sa.Column("away_name", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="scheduled"),
        sa.Column("home_score", sa.SmallInteger()),
        sa.Column("away_score", sa.SmallInteger()),
        sa.Column("winner", sa.String(4)),
        sa.Column("manual", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("settled_at", sa.DateTime(timezone=True)),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint("source", "external_id", name="uq_real_match_source"),
        sa.CheckConstraint("winner IN ('home','away')", name="real_match_winner"),
    )
    op.create_index("ix_real_matches_starts_at", "real_matches", ["starts_at"])
    op.create_table(
        "predictions",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column(
            "user_id", sa.BigInteger(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "real_match_id",
            sa.BigInteger(),
            sa.ForeignKey("real_matches.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("pick", sa.String(4), nullable=False),
        sa.Column("points", sa.SmallInteger()),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint("user_id", "real_match_id", name="uq_prediction_user_match"),
        sa.CheckConstraint("pick IN ('home','away')", name="prediction_pick"),
    )
    op.create_index("ix_predictions_user", "predictions", ["user_id"])


def downgrade() -> None:
    op.drop_table("predictions")
    op.drop_table("real_matches")
