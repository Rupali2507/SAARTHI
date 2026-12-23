"""Initial database schema baseline."""

from typing import Sequence, Union

from alembic import op


# revision identifiers
revision: str = "da60d1595e57"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Baseline for the existing database schema."""
    pass


def downgrade() -> None:
    """No schema changes to reverse."""
    pass