"""Add users table and dataset ownership.

Revision ID: 20261121_0002
Revises: 20261121_0001
Create Date: 2026-11-21 15:30:00

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20261121_0002"
down_revision: Union[str, None] = "20261121_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

uuid_type = postgresql.UUID(as_uuid=True).with_variant(sa.Uuid(as_uuid=True), "sqlite")


def upgrade() -> None:
    # 1. Create users table
    op.create_table(
        "users",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("is_superuser", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"])
    op.create_index("ix_users_is_deleted", "users", ["is_deleted"])

    # 2. Add owner_id to datasets
    with op.batch_alter_table("datasets") as batch_op:
        batch_op.add_column(sa.Column("owner_id", uuid_type, nullable=True))
        batch_op.create_foreign_key("fk_datasets_owner_id_users", "users", ["owner_id"], ["id"], ondelete="SET NULL")
        batch_op.create_index("ix_datasets_owner_id", ["owner_id"])


def downgrade() -> None:
    with op.batch_alter_table("datasets") as batch_op:
        batch_op.drop_constraint("fk_datasets_owner_id_users", type_="foreignkey")
        batch_op.drop_index("ix_datasets_owner_id")
        batch_op.drop_column("owner_id")

    op.drop_table("users")
