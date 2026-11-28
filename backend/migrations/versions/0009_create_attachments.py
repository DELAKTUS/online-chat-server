"""Create attachments."""

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "attachments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "chat_id", sa.Integer(), sa.ForeignKey("chats.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "uploader_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("message_seq", sa.BigInteger(), nullable=True),
        sa.Column("storage_key", sa.Uuid(), nullable=False),
        sa.Column("original_name", sa.String(255), nullable=False),
        sa.Column("size", sa.BigInteger(), nullable=False),
        sa.Column("mime", sa.String(100), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["chat_id", "message_seq"],
            ["messages.chat_id", "messages.seq"],
            ondelete="SET NULL (message_seq)",
            name="fk_attachments_message",
        ),
        sa.UniqueConstraint("chat_id", "message_seq", name="uq_attachments_message"),
        sa.UniqueConstraint("storage_key", name="uq_attachments_storage_key"),
        sa.CheckConstraint("size <= 20971520", name="ck_attachments_size"),
        sa.CheckConstraint(
            "mime NOT LIKE 'image/%' OR size <= 3145728", name="ck_attachments_image_size"
        ),
        sa.CheckConstraint("octet_length(comment) <= 3072", name="ck_attachments_comment_size"),
        sa.CheckConstraint(
            "message_seq IS NULL OR sent_at IS NOT NULL", name="ck_attachments_bound_is_sent"
        ),
    )
    op.create_index("ix_attachments_uploader_id", "attachments", ["uploader_id"])
    op.create_index(
        "ix_attachments_pending_created_at",
        "attachments",
        ["created_at"],
        postgresql_where=sa.text("sent_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("ix_attachments_pending_created_at", table_name="attachments")
    op.drop_index("ix_attachments_uploader_id", table_name="attachments")
    op.drop_table("attachments")
