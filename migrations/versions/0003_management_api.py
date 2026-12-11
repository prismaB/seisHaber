"""Add persistent source settings, saved articles and API collection jobs."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision = "0003_management_api"
down_revision = "0002_summaries"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("raw_records", sa.Column("saved", sa.Boolean(), nullable=False, server_default=sa.text("0")))
    op.create_index("ix_raw_records_saved", "raw_records", ["saved", "id"])
    op.create_table(
        "source_settings",
        sa.Column("source_id", sa.String(128), primary_key=True),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table(
        "collection_jobs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("requested_source", sa.String(128), nullable=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("results", mysql.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
    )
    settings = sa.table("source_settings", sa.column("source_id", sa.String), sa.column("enabled", sa.Boolean))
    op.bulk_insert(settings, [
        {"source_id": source, "enabled": source in {"donanimhaber", "webtekno", "shiftdelete", "webrazzi"}}
        for source in ("donanimhaber", "webtekno", "shiftdelete", "webrazzi", "technopat",
                       "chip", "log", "teknoblog", "hackernews", "cloudflare_blog",
                       "github_blog", "github_releases", "huggingface_blog")
    ])


def downgrade():
    op.drop_table("collection_jobs")
    op.drop_table("source_settings")
    op.drop_index("ix_raw_records_saved", table_name="raw_records")
    op.drop_column("raw_records", "saved")
