"""Track spreadsheet formats and worksheet provenance."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_xlsx_imports"
down_revision: str | None = "0002_workspace_finance"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "source_files",
        sa.Column("source_format", sa.String(8), nullable=False, server_default="csv"),
    )
    op.add_column("source_files", sa.Column("source_sheet", sa.String(100), nullable=True))


def downgrade() -> None:
    op.drop_column("source_files", "source_sheet")
    op.drop_column("source_files", "source_format")
