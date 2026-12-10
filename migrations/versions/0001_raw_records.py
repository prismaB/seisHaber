"""Create collection run tracking and versioned raw record storage."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision = "0001_raw_records"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "source_runs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("source_id", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("started_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("collected_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("invalid_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_source_runs_source_started", "source_runs", ["source_id", "started_at", "id"])

    op.create_table(
        "raw_records",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("source_id", sa.String(length=128), nullable=False),
        sa.Column("source_item_id", mysql.VARCHAR(length=512, collation="utf8mb4_bin"), nullable=True),
        sa.Column("canonical_url", mysql.VARCHAR(length=600, collation="utf8mb4_bin"), nullable=True),
        sa.Column(
            "source_item_identity",
            mysql.VARCHAR(length=512, collation="utf8mb4_bin"),
            sa.Computed("CASE WHEN source_item_id IS NOT NULL THEN source_item_id ELSE NULL END", persisted=True),
            nullable=True,
        ),
        sa.Column(
            "canonical_identity",
            mysql.VARCHAR(length=600, collation="utf8mb4_bin"),
            sa.Computed("CASE WHEN source_item_id IS NULL THEN canonical_url ELSE NULL END", persisted=True),
            nullable=True,
        ),
        sa.Column("schema_version", sa.Integer(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("published_at", sa.DateTime(), nullable=True),
        sa.Column("collected_at", sa.DateTime(), nullable=False),
        sa.Column("raw_payload", mysql.JSON(), nullable=True),
        sa.Column("collection_status", sa.String(length=16), server_default="collected", nullable=False),
        sa.Column("collection_error", sa.Text(), nullable=True),
        sa.Column("inspection_status", sa.String(length=16), server_default="pending", nullable=False),
        sa.Column("inspection_error", sa.Text(), nullable=True),
        sa.Column("first_seen_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("collection_count", sa.Integer(), server_default="1", nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_id", "source_item_identity", name="uq_raw_source_item"),
        sa.UniqueConstraint("source_id", "canonical_identity", name="uq_raw_source_url"),
    )
    op.create_index("ix_raw_records_source_collected", "raw_records", ["source_id", "collected_at", "id"])
    op.create_index("ix_raw_records_inspection", "raw_records", ["inspection_status", "id"])

    op.create_table(
        "inspected_articles",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("raw_record_id", sa.Integer(), nullable=False),
        sa.Column("inspection_schema_version", sa.Integer(), nullable=False),
        sa.Column("source_id", sa.String(length=128), nullable=False),
        sa.Column("canonical_url", sa.String(length=600), nullable=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("normalized_payload", mysql.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["raw_record_id"], ["raw_records.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("raw_record_id", "inspection_schema_version", name="uq_inspected_raw_version"),
    )
    op.create_index("ix_inspected_source_created", "inspected_articles", ["source_id", "created_at", "id"])


def downgrade() -> None:
    op.drop_index("ix_inspected_source_created", table_name="inspected_articles")
    op.drop_table("inspected_articles")
    op.drop_index("ix_raw_records_inspection", table_name="raw_records")
    op.drop_index("ix_raw_records_source_collected", table_name="raw_records")
    op.drop_table("raw_records")
    op.drop_index("ix_source_runs_source_started", table_name="source_runs")
    op.drop_table("source_runs")
