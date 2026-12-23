"""Initial database schema baseline."""

from collections.abc import Sequence

# revision identifiers
revision: str = "da60d1595e57"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Baseline for the existing database schema."""


def downgrade() -> None:
    """No schema changes to reverse."""
