"""initial user and leave_request tables

Revision ID: 0001
Revises:
Create Date: 2026-08-01 00:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    user_role = sa.Enum("employee", "manager", name="user_role")
    leave_status = sa.Enum("pending", "approved", "rejected", name="leave_status")
    message_source = sa.Enum("ai", "template", name="message_source")

    op.create_table(
        "user",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("uuid", sa.UUID(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("role", user_role, nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="user_pkey"),
        sa.UniqueConstraint("uuid", name="user_uuid_key"),
    )
    op.create_index("user_email_idx", "user", ["email"], unique=True)

    op.create_table(
        "leave_request",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("uuid", sa.UUID(), nullable=False),
        sa.Column("employee_id", sa.BigInteger(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column(
            "status",
            leave_status,
            server_default="pending",
            nullable=False,
        ),
        sa.Column("approval_message", sa.Text(), nullable=True),
        sa.Column("message_source", message_source, nullable=True),
        sa.Column("reviewed_by", sa.BigInteger(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "end_date >= start_date",
            name="end_date_start_date",
        ),
        sa.ForeignKeyConstraint(
            ["employee_id"],
            ["user.id"],
            name="leave_request_employee_id_fkey",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by"],
            ["user.id"],
            name="leave_request_reviewed_by_fkey",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="leave_request_pkey"),
        sa.UniqueConstraint("uuid", name="leave_request_uuid_key"),
    )
    op.create_index(
        "leave_request_employee_id_idx", "leave_request", ["employee_id"], unique=False
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("leave_request_employee_id_idx", table_name="leave_request")
    op.drop_table("leave_request")
    op.drop_table("user")
    sa.Enum("employee", "manager", name="user_role").drop(
        op.get_bind(), checkfirst=True
    )
    sa.Enum("pending", "approved", "rejected", name="leave_status").drop(
        op.get_bind(), checkfirst=True
    )
    sa.Enum("ai", "template", name="message_source").drop(
        op.get_bind(), checkfirst=True
    )
