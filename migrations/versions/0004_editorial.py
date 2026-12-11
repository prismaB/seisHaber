"""Add editorial metadata, notes, and non-destructive article groups."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision = "0004_editorial"
down_revision = "0003_management_api"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("raw_records", sa.Column("editorial_status", sa.String(16), nullable=False, server_default="NEW"))
    op.add_column("raw_records", sa.Column("editorial_category", sa.String(80), nullable=True))
    op.add_column("raw_records", sa.Column("editorial_tags", mysql.JSON(), nullable=True))
    op.create_index("ix_raw_records_editorial", "raw_records", ["editorial_status", "id"])
    op.create_table(
        "editor_notes",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("article_id", sa.Integer(), sa.ForeignKey("raw_records.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("owner_id", sa.String(128), nullable=True),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
    )
    op.create_index("ix_editor_notes_article", "editor_notes", ["article_id", "id"])
    op.create_table(
        "article_groups",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("pair_key", sa.String(64), nullable=True, unique=True),
        sa.Column("primary_article_id", sa.Integer(), sa.ForeignKey("raw_records.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
    )
    op.create_table(
        "group_articles",
        sa.Column("group_id", sa.Integer(), sa.ForeignKey("article_groups.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("article_id", sa.Integer(), sa.ForeignKey("raw_records.id", ondelete="RESTRICT"), primary_key=True),
    )
    op.create_index("ix_group_articles_article", "group_articles", ["article_id", "group_id"])


def downgrade():
    op.drop_index("ix_group_articles_article", table_name="group_articles")
    op.drop_table("group_articles")
    op.drop_table("article_groups")
    op.drop_index("ix_editor_notes_article", table_name="editor_notes")
    op.drop_table("editor_notes")
    op.drop_index("ix_raw_records_editorial", table_name="raw_records")
    op.drop_column("raw_records", "editorial_tags")
    op.drop_column("raw_records", "editorial_category")
    op.drop_column("raw_records", "editorial_status")
