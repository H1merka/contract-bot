"""
SQLAlchemy Database Models

Defines the schema for organizations, contracts, and indexing logs.
"""

from datetime import datetime
from typing import List

from sqlalchemy import (
    Column, Integer, String, Float, DateTime, ForeignKey, Boolean, Text, func
)
from sqlalchemy.orm import relationship, DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base class for all database models."""
    pass


class Organization(Base):
    """
    Organization entity representing a contract counterparty.

    Each organization has a canonical name and multiple aliases
    for flexible search (including transliterations, abbreviations, etc.).
    """
    __tablename__ = "organizations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    canonical_name: Mapped[str] = mapped_column(String(500), nullable=False, unique=True, index=True)
    responsible_person: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, onupdate=func.now())

    # Relationships
    aliases: Mapped[List["OrganizationAlias"]] = relationship(
        "OrganizationAlias",
        back_populates="organization",
        cascade="all, delete-orphan"
    )
    contracts: Mapped[List["Contract"]] = relationship(
        "Contract",
        back_populates="organization",
        cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Organization(id={self.id}, name='{self.canonical_name}')>"


class OrganizationAlias(Base):
    """
    Search aliases for organizations.

    Generated automatically from canonical name and includes:
    - Transliterations (Cyrillic ↔ Latin)
    - Variations without legal forms (ООО, АО, etc.)
    - Abbreviations
    - Manual aliases added by users
    """
    __tablename__ = "organization_aliases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    organization_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    alias: Mapped[str] = mapped_column(String(500), nullable=False, index=True)
    alias_normalized: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        index=True,
        comment="Lowercase, no special chars for matching"
    )
    source: Mapped[str] = mapped_column(
        String(50),
        default="auto",
        comment="auto, manual, learned"
    )

    # Relationships
    organization: Mapped["Organization"] = relationship("Organization", back_populates="aliases")

    def __repr__(self) -> str:
        return f"<OrganizationAlias(id={self.id}, alias='{self.alias}', source='{self.source}')>"


class Contract(Base):
    """
    Contract metadata from Google Sheets.

    Stores contract information and links to full text extracted from Google Docs.
    """
    __tablename__ = "contracts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    organization_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    # Contract metadata from Google Sheets
    document_type: Mapped[str | None] = mapped_column(String(100), comment="Договор, Доп.соглашение")
    contract_number: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
        comment="Auto-generated if empty: AUTO_ROW_{spreadsheet_row_id}"
    )
    contract_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    parent_contract_number: Mapped[str | None] = mapped_column(
        String(100),
        comment="For supplements/amendments"
    )
    service_type: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[str | None] = mapped_column(String(100))
    carrier: Mapped[str | None] = mapped_column(String(100), comment="ЭДО, бумага")
    amount: Mapped[float | None] = mapped_column(Float)
    google_doc_url: Mapped[str | None] = mapped_column(String(500))
    validity_period: Mapped[str | None] = mapped_column(String(200))
    prolongation: Mapped[str | None] = mapped_column(String(50))
    folder_source: Mapped[str | None] = mapped_column(String(200))
    scan_url: Mapped[str | None] = mapped_column(String(500))
    signing_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    comments: Mapped[str | None] = mapped_column(Text)
    project: Mapped[str | None] = mapped_column(String(200))
    deadline_extension: Mapped[str | None] = mapped_column(String(200))

    # Additional fields for universal processor (reference tables, etc.)
    email: Mapped[str | None] = mapped_column(String(500), comment="Email from reference tables")
    legal_entity: Mapped[str | None] = mapped_column(String(500), comment="Legal entity name")
    contact: Mapped[str | None] = mapped_column(String(500), comment="Contact person/phone")
    searchable_text: Mapped[str | None] = mapped_column(Text, comment="Full searchable text for RAG")

    # Processing status
    full_text_extracted: Mapped[bool] = mapped_column(Boolean, default=False)
    full_text: Mapped[str | None] = mapped_column(Text, comment="Cached text from Google Doc")
    chunks_indexed: Mapped[bool] = mapped_column(Boolean, default=False)
    last_indexed_at: Mapped[datetime | None] = mapped_column(DateTime)

    # Soft delete flag (does not modify Google Sheets structure)
    is_deleted: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        index=True,
        comment="Soft delete flag - filters out from search results until full reindex"
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
        comment="When contract was marked as deleted"
    )

    # Source tracking
    spreadsheet_row_id: Mapped[int | None] = mapped_column(
        Integer,
        comment="Row number in Google Sheets"
    )

    # Multi-sheet source tracking (NEW)
    source_sheet_name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
        index=True,
        comment="Name of the source sheet in Google Sheets"
    )
    source_sheet_type: Mapped[str | None] = mapped_column(
        String(100),
        comment="Type of source sheet (standard_contract, nda, custom, etc.)"
    )
    schema_version: Mapped[str | None] = mapped_column(
        String(20),
        comment="Schema version used during indexing"
    )
    raw_data_json: Mapped[str | None] = mapped_column(
        Text,
        comment="Raw data as JSON for custom sheets (preserves original structure)"
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, onupdate=func.now())

    # Relationships
    organization: Mapped["Organization"] = relationship("Organization", back_populates="contracts")

    def __repr__(self) -> str:
        return f"<Contract(id={self.id}, number='{self.contract_number}', org_id={self.organization_id})>"


class IndexingLog(Base):
    """
    Indexing operation logs for tracking reindexing jobs.
    """
    __tablename__ = "indexing_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(
        String(50),
        default="running",
        comment="running, completed, failed"
    )
    total_rows: Mapped[int | None] = mapped_column(Integer)
    processed_rows: Mapped[int | None] = mapped_column(Integer)
    errors: Mapped[str | None] = mapped_column(Text, comment="JSON array of errors")
    trigger: Mapped[str | None] = mapped_column(
        String(100),
        comment="manual, webhook, scheduled"
    )

    def __repr__(self) -> str:
        return f"<IndexingLog(id={self.id}, status='{self.status}', started={self.started_at})>"


class ResourceMonitoring(Base):
    """
    Resource monitoring state for polling service.

    Tracks last known modification time of Google Drive resources
    (spreadsheets, documents) to detect changes.
    """
    __tablename__ = "resource_monitoring"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    resource_id: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
        unique=True,
        index=True,
        comment="Google Drive file ID"
    )
    resource_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="spreadsheet, document, etc."
    )
    last_modified_time: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        comment="Last known modifiedTime from Drive API"
    )
    last_checked_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        comment="When we last checked this resource"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    def __repr__(self) -> str:
        return (
            f"<ResourceMonitoring(id={self.id}, resource_id='{self.resource_id}', "
            f"type='{self.resource_type}', last_modified={self.last_modified_time})>"
        )


class SheetMetadata(Base):
    """
    Metadata about Google Sheets sheets.

    Tracks schema, structure, and indexing status for each sheet
    in the workbook. Used for multi-sheet support.
    """
    __tablename__ = "sheet_metadata"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Sheet identification
    sheet_name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
        unique=True,
        index=True,
        comment="Name of the sheet in Google Sheets"
    )
    sheet_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Type of sheet (standard_contract, nda, custom, etc.)"
    )
    schema_version: Mapped[str | None] = mapped_column(
        String(20),
        comment="Schema version"
    )

    # Structure information
    column_count: Mapped[int | None] = mapped_column(
        Integer,
        comment="Number of columns in the sheet"
    )
    detected_headers: Mapped[str | None] = mapped_column(
        Text,
        comment="JSON array of detected column headers"
    )
    field_mapping: Mapped[str | None] = mapped_column(
        Text,
        comment="JSON object mapping column indices to field names"
    )

    # Status
    is_enabled: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        index=True,
        comment="Whether this sheet is enabled for indexing"
    )

    # Indexing statistics
    indexed_count: Mapped[int | None] = mapped_column(
        Integer,
        default=0,
        comment="Number of records indexed from this sheet"
    )
    last_indexed_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        comment="When this sheet was last indexed"
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, onupdate=func.now())

    def __repr__(self) -> str:
        return (
            f"<SheetMetadata(id={self.id}, name='{self.sheet_name}', "
            f"type='{self.sheet_type}', enabled={self.is_enabled})>"
        )
