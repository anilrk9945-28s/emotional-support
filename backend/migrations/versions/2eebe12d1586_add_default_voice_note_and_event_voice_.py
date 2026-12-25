"""Add default voice note and event voice_sample link

Revision ID: 2eebe12d1586
Revises: 62e3d8278e6a
Create Date: 2026-12-25 17:46:17.490131

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '2eebe12d1586'
down_revision = '62e3d8278e6a'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('medication_events', schema=None) as batch_op:
        batch_op.add_column(sa.Column('voice_sample_id', sa.String(length=36), nullable=True))
        batch_op.create_foreign_key(
            'fk_medication_events_voice_sample_id',
            'voice_samples',
            ['voice_sample_id'],
            ['id'],
            ondelete='SET NULL',
        )

    with op.batch_alter_table('voice_samples', schema=None) as batch_op:
        batch_op.add_column(sa.Column('is_default_note', sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade():
    with op.batch_alter_table('voice_samples', schema=None) as batch_op:
        batch_op.drop_column('is_default_note')

    with op.batch_alter_table('medication_events', schema=None) as batch_op:
        batch_op.drop_constraint('fk_medication_events_voice_sample_id', type_='foreignkey')
        batch_op.drop_column('voice_sample_id')
