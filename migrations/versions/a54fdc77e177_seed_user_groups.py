"""seed user groups

Revision ID: a54fdc77e177
Revises: fbc95dd6f6e3
Create Date: 2026-12-19 14:53:31.089782

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a54fdc77e177'
down_revision: Union[str, Sequence[str], None] = 'fbc95dd6f6e3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute(
        "INSERT INTO user_groups (name) VALUES ('USER'), ('MODERATOR'), ('ADMIN')"
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute(
        "DELETE FROM user_groups WHERE name IN ('USER', 'MODERATOR', 'ADMIN')"
    )
