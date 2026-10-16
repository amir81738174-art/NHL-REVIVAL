"""Official creators: applications, support points, tournaments, giveaways, notices outbox.

Revision ID: 0024
Revises: 0023
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "0024"
down_revision: str | None = "0023"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NOW = sa.text("now()")


def upgrade() -> None:
    op.create_table(
        "creators",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("title", sa.String(64), nullable=False),
        sa.Column("handle", sa.String(64), nullable=False),
        sa.Column("channel_url", sa.String(200), nullable=False),
        sa.Column(
            "card_template_id",
            sa.String(96),
            sa.ForeignKey("card_templates.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("status", sa.String(8), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.CheckConstraint("status IN ('active','off')", name="creator_status"),
    )
    op.add_column("users", sa.Column("support_creator_id", sa.BigInteger, nullable=True))
    op.add_column("users", sa.Column("support_since", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("came_via_creator_id", sa.BigInteger, nullable=True))
    op.create_foreign_key(
        "fk_users_support_creator",
        "users",
        "creators",
        ["support_creator_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_users_came_via_creator",
        "users",
        "creators",
        ["came_via_creator_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_table(
        "creator_applications",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column(
            "user_id", sa.BigInteger, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("channel", sa.String(200), nullable=False),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("decided_by_tg", sa.BigInteger, nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.CheckConstraint(
            "status IN ('pending','approved','declined')", name="creator_application_status"
        ),
    )
    op.create_index("ix_creator_applications_user_id", "creator_applications", ["user_id"])
    op.create_table(
        "creator_points",
        sa.Column(
            "creator_id",
            sa.BigInteger,
            sa.ForeignKey("creators.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("month", sa.String(7), primary_key=True),
        sa.Column(
            "user_id", sa.BigInteger, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("points", sa.Integer, nullable=False, server_default="0"),
    )
    op.create_table(
        "tournaments",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column(
            "creator_id",
            sa.BigInteger,
            sa.ForeignKey("creators.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(64), nullable=False),
        sa.Column("size", sa.SmallInteger, nullable=False),
        sa.Column("rule", sa.String(16), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="registration"),
        sa.Column("players", sa.SmallInteger, nullable=False, server_default="0"),
        sa.Column("cancel_reason", sa.String(200), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('registration','checkin','running','finished','cancelled')",
            name="tournament_status",
        ),
        sa.CheckConstraint("size IN (8, 16, 32)", name="tournament_size"),
    )
    op.create_index("ix_tournaments_status", "tournaments", ["status", "starts_at"])
    op.create_table(
        "tournament_entries",
        sa.Column(
            "tournament_id",
            sa.BigInteger,
            sa.ForeignKey("tournaments.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "user_id", sa.BigInteger, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("seed", sa.SmallInteger, nullable=True),
        sa.Column("lineup", JSONB, nullable=True),
        sa.Column("place", sa.SmallInteger, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
    )
    op.create_index("ix_tournament_entries_user_id", "tournament_entries", ["user_id"])
    op.create_table(
        "tournament_games",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column(
            "tournament_id",
            sa.BigInteger,
            sa.ForeignKey("tournaments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("round", sa.SmallInteger, nullable=False),
        sa.Column("slot", sa.SmallInteger, nullable=False),
        sa.Column(
            "home_user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "away_user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("status", sa.String(8), nullable=False, server_default="waiting"),
        sa.Column("match_id", sa.BigInteger, nullable=True),
        sa.Column("attempts", sa.SmallInteger, nullable=False, server_default="0"),
        sa.Column("ready_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("winner_user_id", sa.BigInteger, nullable=True),
        sa.Column("score", sa.String(16), nullable=True),
        sa.UniqueConstraint("tournament_id", "round", "slot", name="uq_tournament_game"),
        sa.CheckConstraint(
            "status IN ('waiting','ready','playing','done')", name="tournament_game_status"
        ),
    )
    op.create_index("ix_tournament_games_tournament_id", "tournament_games", ["tournament_id"])
    op.create_index("ix_tournament_games_match_id", "tournament_games", ["match_id"])
    op.create_table(
        "giveaways",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column(
            "creator_id",
            sa.BigInteger,
            sa.ForeignKey("creators.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("prize", sa.String(24), nullable=False),
        sa.Column("winners", sa.SmallInteger, nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="open"),
        sa.Column("entries", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.Column("drawn_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('open','drawn','cancelled')", name="giveaway_status"),
    )
    op.create_index("ix_giveaways_status", "giveaways", ["status", "ends_at"])
    op.create_table(
        "giveaway_entries",
        sa.Column(
            "giveaway_id",
            sa.BigInteger,
            sa.ForeignKey("giveaways.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "user_id", sa.BigInteger, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("won", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("prize_text", sa.String(160), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
    )
    op.create_table(
        "notices",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column(
            "user_id", sa.BigInteger, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("payload", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_notices_unsent", "notices", ["sent_at", "id"])


def downgrade() -> None:
    op.drop_table("notices")
    op.drop_table("giveaway_entries")
    op.drop_table("giveaways")
    op.drop_table("tournament_games")
    op.drop_table("tournament_entries")
    op.drop_table("tournaments")
    op.drop_table("creator_points")
    op.drop_table("creator_applications")
    op.drop_constraint("fk_users_came_via_creator", "users", type_="foreignkey")
    op.drop_constraint("fk_users_support_creator", "users", type_="foreignkey")
    op.drop_column("users", "came_via_creator_id")
    op.drop_column("users", "support_since")
    op.drop_column("users", "support_creator_id")
    op.drop_table("creators")
