"""Add workspace profiles, source files, records, matches, and findings."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_workspace_finance"
down_revision: str | None = "0001_identity_workspaces"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("organizations", sa.Column("industry", sa.String(100), nullable=True))
    op.add_column(
        "organizations",
        sa.Column("financial_year_start_month", sa.Integer(), nullable=False, server_default="4"),
    )
    op.add_column(
        "organizations", sa.Column("currency", sa.String(3), nullable=False, server_default="INR")
    )
    op.add_column("organizations", sa.Column("gstin", sa.String(15), nullable=True))

    op.create_table(
        "source_files",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("uploaded_by", sa.Uuid(), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("source_type", sa.String(32), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("raw_content", sa.LargeBinary(), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False),
        sa.Column("valid_row_count", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('validated', 'imported')", name="ck_source_file_status"),
        sa.CheckConstraint(
            "source_type IN ('bank_transaction', 'sales_invoice', 'purchase_bill', 'expense')",
            name="ck_source_file_type",
        ),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploaded_by"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "sha256", name="uq_source_file_org_hash"),
    )
    op.create_index("ix_source_file_org_created", "source_files", ["organization_id", "created_at"])
    op.create_table(
        "staged_financial_rows",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source_file_id", sa.Uuid(), nullable=False),
        sa.Column("row_number", sa.Integer(), nullable=False),
        sa.Column("values", sa.JSON(), nullable=False),
        sa.Column("errors", sa.JSON(), nullable=False),
        sa.Column("is_valid", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["source_file_id"], ["source_files.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_file_id", "row_number", name="uq_staged_file_row"),
    )
    op.create_index(
        "ix_staged_source_valid", "staged_financial_rows", ["source_file_id", "is_valid"]
    )
    op.create_table(
        "financial_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("source_file_id", sa.Uuid(), nullable=False),
        sa.Column("source_row_number", sa.Integer(), nullable=False),
        sa.Column("record_type", sa.String(32), nullable=False),
        sa.Column("record_date", sa.Date(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("description", sa.String(500), nullable=False),
        sa.Column("reference", sa.String(150), nullable=True),
        sa.Column("counterparty", sa.String(200), nullable=True),
        sa.Column("amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("direction", sa.String(6), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "record_type IN ('bank_transaction', 'sales_invoice', 'purchase_bill', 'expense')",
            name="ck_financial_record_type",
        ),
        sa.CheckConstraint("amount != 0", name="ck_financial_record_amount_nonzero"),
        sa.CheckConstraint(
            "record_type != 'bank_transaction' OR amount >= 0",
            name="ck_bank_transaction_amount_nonnegative",
        ),
        sa.CheckConstraint("length(currency) = 3", name="ck_currency_len"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_file_id"], ["source_files.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_file_id", "source_row_number", name="uq_record_source_row"),
    )
    op.create_index(
        "ix_financial_record_org_date", "financial_records", ["organization_id", "record_date"]
    )
    op.create_index(
        "ix_financial_record_org_type_date",
        "financial_records",
        ["organization_id", "record_type", "record_date"],
    )
    op.create_table(
        "reconciliation_matches",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("bank_record_id", sa.Uuid(), nullable=False),
        sa.Column("matched_record_id", sa.Uuid(), nullable=False),
        sa.Column("confidence", sa.Numeric(4, 3), nullable=False),
        sa.Column("reasons", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("confidence >= 0 AND confidence <= 1", name="ck_match_confidence"),
        sa.CheckConstraint(
            "status IN ('suggested', 'confirmed', 'dismissed')", name="ck_match_status"
        ),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["bank_record_id"], ["financial_records.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["matched_record_id"], ["financial_records.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("bank_record_id", "matched_record_id", name="uq_match_record_pair"),
    )
    op.create_index("ix_match_org_status", "reconciliation_matches", ["organization_id", "status"])
    op.create_table(
        "findings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("finding_type", sa.String(50), nullable=False),
        sa.Column("severity", sa.String(20), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.String(1000), nullable=False),
        sa.Column("amount", sa.Numeric(18, 2), nullable=True),
        sa.Column("currency", sa.String(3), nullable=True),
        sa.Column("evidence_record_ids", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "severity IN ('critical', 'high', 'medium', 'low', 'informational')",
            name="ck_finding_severity",
        ),
        sa.CheckConstraint(
            "status IN ('open', 'in_review', 'resolved', 'dismissed')",
            name="ck_finding_status",
        ),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "fingerprint", name="uq_finding_org_fingerprint"),
    )
    op.create_index("ix_finding_org_status", "findings", ["organization_id", "status"])


def downgrade() -> None:
    op.drop_index("ix_finding_org_status", table_name="findings")
    op.drop_table("findings")
    op.drop_index("ix_match_org_status", table_name="reconciliation_matches")
    op.drop_table("reconciliation_matches")
    op.drop_index("ix_financial_record_org_type_date", table_name="financial_records")
    op.drop_index("ix_financial_record_org_date", table_name="financial_records")
    op.drop_table("financial_records")
    op.drop_index("ix_staged_source_valid", table_name="staged_financial_rows")
    op.drop_table("staged_financial_rows")
    op.drop_index("ix_source_file_org_created", table_name="source_files")
    op.drop_table("source_files")
    op.drop_column("organizations", "gstin")
    op.drop_column("organizations", "currency")
    op.drop_column("organizations", "financial_year_start_month")
    op.drop_column("organizations", "industry")
