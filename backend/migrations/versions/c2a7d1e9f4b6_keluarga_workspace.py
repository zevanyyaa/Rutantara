"""keluarga workspace + anggota + lokasi terjadwal

Revision ID: c2a7d1e9f4b6
Revises: 908a846da5ac
Create Date: 2026-12-12 00:00:00.000000
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "c2a7d1e9f4b6"
down_revision = "908a846da5ac"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "keluarga",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("nama", sa.String(length=120), nullable=False),
        sa.Column("owner_user_id", sa.String(length=36), nullable=False),
        sa.Column("kode_undangan", sa.String(length=12), nullable=False),
        sa.Column("interval_jam", sa.Integer(), nullable=False),
        sa.Column("berbagi_otomatis", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name=op.f("fk_keluarga_owner_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_keluarga")),
        sa.UniqueConstraint("kode_undangan", name=op.f("uq_keluarga_kode_undangan")),
    )
    op.create_index(op.f("ix_keluarga_owner_user_id"), "keluarga", ["owner_user_id"], unique=False)
    op.create_index(op.f("ix_keluarga_kode_undangan"), "keluarga", ["kode_undangan"], unique=True)

    op.create_table(
        "anggota_keluarga",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("keluarga_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=True),
        sa.Column("nama", sa.String(length=120), nullable=False),
        sa.Column("telepon", sa.String(length=32), nullable=True),
        sa.Column("peran", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("izin_lokasi_bencana", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["keluarga_id"],
            ["keluarga.id"],
            name=op.f("fk_anggota_keluarga_keluarga_id_keluarga"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_anggota_keluarga_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_anggota_keluarga")),
    )
    op.create_index(
        op.f("ix_anggota_keluarga_keluarga_id"),
        "anggota_keluarga",
        ["keluarga_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_anggota_keluarga_user_id"), "anggota_keluarga", ["user_id"], unique=False
    )

    op.create_table(
        "lokasi_keluarga",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("keluarga_id", sa.String(length=36), nullable=False),
        sa.Column("lat", sa.Float(), nullable=False),
        sa.Column("lon", sa.Float(), nullable=False),
        sa.Column("akurasi_m", sa.Float(), nullable=True),
        sa.Column("sumber", sa.String(length=16), nullable=False),
        sa.Column("dimulai_pada", sa.DateTime(timezone=True), nullable=False),
        sa.Column("diperbarui_pada", sa.DateTime(timezone=True), nullable=False),
        sa.Column("berakhir_pada", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["keluarga_id"],
            ["keluarga.id"],
            name=op.f("fk_lokasi_keluarga_keluarga_id_keluarga"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_lokasi_keluarga_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_lokasi_keluarga")),
        sa.UniqueConstraint(
            "user_id", "keluarga_id", name="uq_lokasi_keluarga_user_keluarga"
        ),
    )
    op.create_index(
        op.f("ix_lokasi_keluarga_user_id"), "lokasi_keluarga", ["user_id"], unique=False
    )
    op.create_index(
        op.f("ix_lokasi_keluarga_keluarga_id"),
        "lokasi_keluarga",
        ["keluarga_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_lokasi_keluarga_berakhir_pada"),
        "lokasi_keluarga",
        ["berakhir_pada"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_lokasi_keluarga_berakhir_pada"), table_name="lokasi_keluarga")
    op.drop_index(op.f("ix_lokasi_keluarga_keluarga_id"), table_name="lokasi_keluarga")
    op.drop_index(op.f("ix_lokasi_keluarga_user_id"), table_name="lokasi_keluarga")
    op.drop_table("lokasi_keluarga")

    op.drop_index(op.f("ix_anggota_keluarga_user_id"), table_name="anggota_keluarga")
    op.drop_index(op.f("ix_anggota_keluarga_keluarga_id"), table_name="anggota_keluarga")
    op.drop_table("anggota_keluarga")

    op.drop_index(op.f("ix_keluarga_kode_undangan"), table_name="keluarga")
    op.drop_index(op.f("ix_keluarga_owner_user_id"), table_name="keluarga")
    op.drop_table("keluarga")
