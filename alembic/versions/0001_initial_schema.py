"""Initial schema with vector extension and core tables.

Revision ID: 0001_initial_schema
Revises: None
Create Date: 2026-11-15 14:44:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Enable pgvector extension
    op.execute("CREATE EXTENSION IF NOT EXISTS vector;")

    # 1. Person table
    op.create_table(
        "person",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("department", sa.String(length=255), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_person_is_active", "person", ["is_active"])

    # 2. LocationPoint table
    location_type_enum = postgresql.ENUM("ENTRY", "WORKSTATION", name="location_type", create_type=True)
    location_type_enum.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "location_point",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("type", location_type_enum, nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index("ix_location_point_type", "location_point", ["type"])

    # 3. Face table
    op.create_table(
        "face",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("person_id", sa.BigInteger(), nullable=False),
        sa.Column("embedding", Vector(512), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["person_id"], ["person.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_face_person_id", "face", ["person_id"])
    op.create_index(
        "ix_face_embedding_hnsw",
        "face",
        ["embedding"],
        postgresql_using="hnsw",
        postgresql_with={"m": 16, "ef_construction": 64},
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )

    # 4. Record table
    op.create_table(
        "record",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("person_id", sa.BigInteger(), nullable=True),
        sa.Column("location_id", sa.Integer(), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("is_entry", sa.Boolean(), nullable=False),
        sa.Column("confidence_score", sa.Float(), nullable=True),
        sa.Column("access_granted", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["person_id"], ["person.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["location_id"], ["location_point.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_record_person_id", "record", ["person_id"])
    op.create_index("ix_record_location_id", "record", ["location_id"])
    op.create_index("ix_record_timestamp", "record", ["timestamp"])
    op.create_index("ix_record_person_timestamp", "record", ["person_id", "timestamp"])
    op.create_index("ix_record_location_timestamp", "record", ["location_id", "timestamp"])

    # 5. Session table
    session_type_enum = postgresql.ENUM("WORK", "REST", name="session_type", create_type=True)
    session_type_enum.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "session",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("person_id", sa.BigInteger(), nullable=False),
        sa.Column("work_date", sa.Date(), nullable=False),
        sa.Column("type", session_type_enum, nullable=False),
        sa.Column("start_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_time", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["person_id"], ["person.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_session_person_id", "session", ["person_id"])
    op.create_index("ix_session_work_date", "session", ["work_date"])
    op.create_index("ix_session_person_date", "session", ["person_id", "work_date"])
    op.create_index(
        "ix_session_active_person",
        "session",
        ["person_id"],
        postgresql_where=sa.text("end_time IS NULL"),
    )


def downgrade() -> None:
    op.drop_table("session")
    op.execute("DROP TYPE IF EXISTS session_type;")

    op.drop_table("record")

    op.drop_table("face")

    op.drop_table("location_point")
    op.execute("DROP TYPE IF EXISTS location_type;")

    op.drop_table("person")
