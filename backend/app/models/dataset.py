import uuid
from typing import Any, TYPE_CHECKING
from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, JSONBType, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin, UUIDType

if TYPE_CHECKING:
    from app.models.quality import QualityAnalysis, QualityProfile
    from app.models.repair import RepairExecution
    from app.models.user import User


class Dataset(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Table 1: datasets - Root dataset catalogue entry."""

    __tablename__ = "datasets"

    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    domain: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    storage_uri: Mapped[str] = mapped_column(String(1024), nullable=False)
    format: Mapped[str] = mapped_column(String(50), nullable=False, default="csv")
    dataset_metadata: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSONBType, nullable=True)

    # Resource ownership
    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    owner: Mapped["User | None"] = relationship(
        "User",
        back_populates="datasets",
    )

    # Relationships
    versions: Mapped[list["DatasetVersion"]] = relationship(
        "DatasetVersion",
        back_populates="dataset",
        cascade="all, delete-orphan",
        foreign_keys="[DatasetVersion.dataset_id]",
    )


class DatasetVersion(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Table 2: dataset_versions - Immutable version lineage tracking."""

    __tablename__ = "dataset_versions"
    __table_args__ = (
        UniqueConstraint("dataset_id", "version_number", name="uq_dataset_version_number"),
        CheckConstraint("parent_version_id != id", name="ck_dataset_version_no_self_parent"),
        Index("ix_dataset_versions_dataset_version", "dataset_id", "version_number"),
    )

    dataset_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("datasets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    parent_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("dataset_versions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    storage_uri: Mapped[str] = mapped_column(String(1024), nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    column_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    change_summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relationships
    dataset: Mapped["Dataset"] = relationship(
        "Dataset",
        back_populates="versions",
        foreign_keys=[dataset_id],
    )
    parent_version: Mapped["DatasetVersion | None"] = relationship(
        "DatasetVersion",
        remote_side="[DatasetVersion.id]",
        back_populates="child_versions",
        foreign_keys=[parent_version_id],
    )
    child_versions: Mapped[list["DatasetVersion"]] = relationship(
        "DatasetVersion",
        back_populates="parent_version",
        foreign_keys=[parent_version_id],
    )
    columns: Mapped[list["DatasetColumn"]] = relationship(
        "DatasetColumn",
        back_populates="dataset_version",
        cascade="all, delete-orphan",
    )
    analyses: Mapped[list["QualityAnalysis"]] = relationship(
        "QualityAnalysis",
        back_populates="dataset_version",
        cascade="all, delete-orphan",
    )
    profiles: Mapped[list["QualityProfile"]] = relationship(
        "QualityProfile",
        back_populates="dataset_version",
        cascade="all, delete-orphan",
    )
    originating_repairs: Mapped[list["RepairExecution"]] = relationship(
        "RepairExecution",
        back_populates="target_version",
        foreign_keys="[RepairExecution.target_version_id]",
    )


class DatasetColumn(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Table 3: dataset_columns - Schema definitions and column types."""

    __tablename__ = "dataset_columns"
    __table_args__ = (
        UniqueConstraint("dataset_version_id", "column_name", name="uq_version_column_name"),
    )

    dataset_version_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("dataset_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    column_name: Mapped[str] = mapped_column(String(255), nullable=False)
    ordinal_position: Mapped[int] = mapped_column(Integer, nullable=False)
    data_type: Mapped[str] = mapped_column(String(100), nullable=False)
    semantic_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    is_nullable: Mapped[bool] = mapped_column(nullable=False, default=True)
    profile_summary: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)

    # Relationship
    dataset_version: Mapped["DatasetVersion"] = relationship(
        "DatasetVersion",
        back_populates="columns",
    )
