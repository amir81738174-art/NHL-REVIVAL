"""Clans wait for the New Year update: every clan made before it is removed, its owner gets back
the coins he paid for it (once, through the coin ledger). Data only, the schema stays.

Revision ID: 0038
Revises: 0037
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0038"
down_revision: str | None = "0037"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREFIX = "clan:create:"


def upgrade() -> None:
    bind = op.get_bind()
    paid = bind.execute(
        sa.text(
            "SELECT id, user_id, delta, source_key FROM coin_ledger "
            "WHERE source_key LIKE :p AND delta < 0 ORDER BY id"
        ),
        {"p": PREFIX + "%"},
    ).all()
    for _id, user_id, delta, key in paid:
        refund_key = "clan:refund:" + key[len(PREFIX) :]
        done = bind.execute(
            sa.text("SELECT 1 FROM coin_ledger WHERE user_id = :u AND source_key = :k"),
            {"u": user_id, "k": refund_key},
        ).first()
        if done:
            continue
        coins = bind.execute(
            sa.text("SELECT coins FROM users WHERE id = :u FOR UPDATE"), {"u": user_id}
        ).scalar_one()
        after = coins - delta
        bind.execute(
            sa.text(
                "INSERT INTO coin_ledger (user_id, delta, balance_after, reason, source_key) "
                "VALUES (:u, :d, :a, 'clan_refund', :k)"
            ),
            {"u": user_id, "d": -delta, "a": after, "k": refund_key},
        )
        bind.execute(sa.text("UPDATE users SET coins = :a WHERE id = :u"), {"a": after, "u": user_id})
    bind.execute(sa.text("DELETE FROM clan_points"))
    bind.execute(sa.text("DELETE FROM clan_members"))
    bind.execute(sa.text("DELETE FROM clans"))
    bind.execute(sa.text("UPDATE users SET clan_left_at = NULL WHERE clan_left_at IS NOT NULL"))
    bind.execute(
        sa.text("DELETE FROM notices WHERE kind IN ('clan_kicked', 'clan_owner') AND sent_at IS NULL")
    )


def downgrade() -> None:
    pass  # the removed clans are not restored
