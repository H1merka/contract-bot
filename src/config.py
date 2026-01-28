"""
Application Configuration Module

Manages all configuration settings using pydantic-settings.
Environment variables are loaded from .env file.
"""

import os
from pathlib import Path
from typing import List, Dict, Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# CRITICAL FIX FOR SYSTEMD: Calculate absolute path to .env file
# This ensures .env is found regardless of working directory
_PROJECT_ROOT = Path(__file__).parent.parent
_ENV_FILE = _PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.

    All sensitive data (API keys, tokens) should be provided via .env file.
    See .env.example for reference.
    """

    # =========================================================================
    # Telegram Bot Configuration
    # =========================================================================
    TELEGRAM_BOT_TOKEN: str = Field(
        ...,
        description="Telegram Bot API token from @BotFather"
    )

    ADMIN_USER_IDS: List[int] = Field(
        default_factory=list,
        description="List of Telegram user IDs with admin privileges"
    )

    # =========================================================================
    # Google APIs Configuration
    # =========================================================================
    GOOGLE_SERVICE_ACCOUNT_FILE: str = Field(
        default="service_account.json",
        description="Path to Google Service Account JSON file"
    )

    GOOGLE_API_KEY: str = Field(
        ...,
        description="Google Gemini API key"
    )

    GOOGLE_SPREADSHEET_ID: str = Field(
        ...,
        description="Google Spreadsheet ID containing contract registry"
    )

    GOOGLE_SHEET_NAME: str = Field(
        default="Contract Registry 2025",
        description="Sheet name within the spreadsheet (deprecated - use GOOGLE_SHEETS_CONFIG). NOTE: This has a typo in Google Sheets."
    )

    # =========================================================================
    # Multi-Sheet Configuration
    # =========================================================================
    GOOGLE_SHEETS_CONFIG: Dict[str, Dict] = Field(
        default={
            # Main contract registries (ДП - Договоры подряда)
            # NOTE: "Contract Registry 2025" has typo in Google Sheets (one 'с' instead of two)
            "Contract Registry 2025": {
                "sheet_type": "standard_contract",
                "enabled": True,
                "priority": 1,
                "incremental_indexing": True
            },
            "Contract Registry 2024": {
                "sheet_type": "standard_contract",
                "enabled": True,
                "priority": 1,
                "incremental_indexing": True
            },
            "Contract Registry 2023": {
                "sheet_type": "standard_contract",
                "enabled": True,
                "priority": 1,
                "incremental_indexing": True
            },
            "Contract Registry 2022": {
                "sheet_type": "standard_contract",
                "enabled": True,
                "priority": 1,
                "incremental_indexing": True
            },

            # Internal contracts (ИР - Исполнительские работы)
            "Internal Registry 2025": {
                "sheet_type": "standard_contract",
                "enabled": True,
                "priority": 1,
                "incremental_indexing": True
            },
            "Internal Registry 2024": {
                "sheet_type": "standard_contract",
                "enabled": True,
                "priority": 1,
                "incremental_indexing": True
            },
            "Internal Registry 2023": {
                "sheet_type": "standard_contract",
                "enabled": True,
                "priority": 1,
                "incremental_indexing": True
            },
            "Internal Registry 2022": {
                "sheet_type": "standard_contract",
                "enabled": True,
                "priority": 1,
                "incremental_indexing": True
            },

            # Special contract types (initially disabled)
            "NDA": {
                "sheet_type": "nda",
                "enabled": False,
                "priority": 2,
                "incremental_indexing": False
            },
            "Service Memos": {
                "sheet_type": "service_notes",
                "enabled": False,
                "priority": 2,
                "incremental_indexing": False
            },
            "Internal Contracts": {
                "sheet_type": "internal_contract",
                "enabled": False,
                "priority": 2,
                "incremental_indexing": False
            },
            "Agency Contracts": {
                "sheet_type": "standard_contract",
                "enabled": False,
                "priority": 2,
                "incremental_indexing": False
            },
            "Supplier Contracts": {
                "sheet_type": "supplier_contract",
                "enabled": False,
                "priority": 3,
                "incremental_indexing": False
            },

            # Client-specific sheets (initially disabled)
            "Client A 2023": {
                "sheet_type": "client_specific",
                "enabled": False,
                "priority": 2,
                "incremental_indexing": False
            },
            "Client A 2024": {
                "sheet_type": "client_specific",
                "enabled": False,
                "priority": 2,
                "incremental_indexing": False
            },
            "Client A 2022": {
                "sheet_type": "client_specific",
                "enabled": False,
                "priority": 3,
                "incremental_indexing": False
            },
            "Client B": {
                "sheet_type": "client_specific",
                "enabled": False,
                "priority": 3,
                "incremental_indexing": False
            },
            "Client C": {
                "sheet_type": "custom",
                "enabled": False,
                "priority": 3,
                "incremental_indexing": False
            },
            "Client D": {
                "sheet_type": "custom",
                "enabled": False,
                "priority": 3,
                "incremental_indexing": False
            },

            # Archive
            "Archive 2019-2021": {
                "sheet_type": "standard_contract",
                "enabled": False,
                "priority": 4,
                "incremental_indexing": False
            },

            # Reference sheets (not for indexing)
            "Projects & Legal Entities": {
                "sheet_type": "reference",
                "enabled": False,
                "priority": 4,
                "incremental_indexing": False
            },
            "Email Contacts": {
                "sheet_type": "reference",
                "enabled": False,
                "priority": 4,
                "incremental_indexing": False
            },
        },
        description="Configuration for all Google Sheets in the workbook"
    )

    AUTO_DISCOVER_SHEETS: bool = Field(
        default=True,
        description="Automatically detect new sheets in spreadsheet"
    )

    AUTO_INDEX_NEW_SHEETS: bool = Field(
        default=False,
        description="Automatically index newly discovered sheets (requires manual confirmation if False)"
    )

    SHEET_TYPES_TO_INDEX: List[str] = Field(
        default=["standard_contract", "nda", "client_specific"],
        description="Which sheet types should be indexed (used for filtering)"
    )

    # =========================================================================
    # Qdrant Vector Database - EMBEDDED MODE
    # =========================================================================
    QDRANT_STORAGE_PATH: str = Field(
        default="./data/qdrant_storage",
        description="Local storage path for Qdrant embedded database"
    )

    # =========================================================================
    # SQLite Database
    # =========================================================================
    DATABASE_PATH: str = Field(
        default="./data/contracts.db",
        description="Path to SQLite database file"
    )

    # =========================================================================
    # Gemini AI Models
    # =========================================================================
    GEMINI_LLM_MODEL: str = Field(
        default="gemini-2.5-flash-lite",
        description="Gemini model for answer generation"
    )

    GEMINI_EMBEDDING_MODEL: str = Field(
        default="gemini-embedding-001",
        description="Gemini model for embeddings (3072 dimensions)"
    )

    GEMINI_TEMPERATURE: float = Field(
        default=0.3,
        ge=0.0,
        le=2.0,
        description="Temperature for LLM responses (0.0-2.0)"
    )

    GEMINI_PROXY_URL: str = Field(
        default="",
        description="Proxy URL for Gemini API to bypass regional restrictions (optional)"
    )

    # =========================================================================
    # Google API Timeouts
    # =========================================================================
    GOOGLE_API_TIMEOUT_SECONDS: int = Field(
        default=300,
        ge=30,
        le=600,
        description="Timeout for Google Sheets/Docs API requests (seconds)"
    )

    # =========================================================================
    # Indexing Configuration
    # =========================================================================
    CHUNK_SIZE: int = Field(
        default=800,
        ge=100,
        le=2000,
        description="Text chunk size for document splitting (characters)"
    )

    CHUNK_OVERLAP: int = Field(
        default=150,
        ge=0,
        le=500,
        description="Overlap between consecutive chunks (characters)"
    )

    # =========================================================================
    # Webhooks Configuration
    # =========================================================================
    ENABLE_WEBHOOKS: bool = Field(
        default=False,
        description="Enable automatic reindexing via webhooks"
    )

    WEBHOOK_PORT: int = Field(
        default=8080,
        ge=1024,
        le=65535,
        description="Port for webhook HTTP server"
    )

    WEBHOOK_DEBOUNCE_SECONDS: int = Field(
        default=60,
        ge=10,
        le=600,
        description="Debounce period for document edits (seconds)"
    )

    WEBHOOK_SECRET_TOKEN: str = Field(
        default="",
        description="Secret token for webhook authentication (Bearer token). Leave empty to disable auth."
    )

    # =========================================================================
    # Incremental Indexing Configuration
    # =========================================================================
    ENABLE_INCREMENTAL_INDEXING: bool = Field(
        default=True,
        description="Enable incremental indexing (reindex only changed rows)"
    )

    INCREMENTAL_MAX_ROWS: int = Field(
        default=100,
        ge=1,
        le=500,
        description="Maximum rows for incremental indexing (fallback to full if exceeded)"
    )

    # =========================================================================
    # RAG Optimization Configuration (Matryoshka Technique)
    # =========================================================================
    ENABLE_INTENT_CLASSIFICATION: bool = Field(
        default=True,
        description="Enable intent-based prompt optimization (reduces token usage by 50-65%)"
    )

    # =========================================================================
    # Pydantic Configuration
    # =========================================================================
    model_config = SettingsConfigDict(
        # CRITICAL FIX FOR SYSTEMD: Use absolute path to .env
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )

    # =========================================================================
    # Validators
    # =========================================================================
    @field_validator("CHUNK_OVERLAP")
    @classmethod
    def validate_chunk_overlap(cls, v: int, info) -> int:
        """Ensure chunk overlap is less than chunk size."""
        chunk_size = info.data.get("CHUNK_SIZE", 800)
        if v >= chunk_size:
            raise ValueError(
                f"CHUNK_OVERLAP ({v}) must be less than CHUNK_SIZE ({chunk_size})"
            )
        return v

    @field_validator("GOOGLE_SERVICE_ACCOUNT_FILE")
    @classmethod
    def validate_service_account_path(cls, v: str) -> str:
        """Validate that service account file path is provided."""
        if not v or v.strip() == "":
            raise ValueError("GOOGLE_SERVICE_ACCOUNT_FILE must be provided")
        return v

    # =========================================================================
    # Helper Methods
    # =========================================================================
    def get_database_url(self) -> str:
        """Get SQLAlchemy database URL for async SQLite."""
        path = Path(self.DATABASE_PATH).resolve()
        return f"sqlite+aiosqlite:///{path}"

    def get_qdrant_storage_path(self) -> Path:
        """Get resolved Qdrant storage path."""
        return Path(self.QDRANT_STORAGE_PATH).resolve()

    def is_admin(self, user_id: int) -> bool:
        """
        Check if user ID has admin privileges.

        Checks both static admins (from .env ADMIN_USER_IDS)
        and runtime admins (from data/runtime_admins.json).

        Args:
            user_id: Telegram user ID

        Returns:
            True if user is an administrator
        """
        # Check static admins from .env
        if user_id in self.ADMIN_USER_IDS:
            return True

        # Check runtime admins from AdminManager
        from src.database.admin_manager import get_admin_manager
        admin_manager = get_admin_manager()
        return admin_manager.is_runtime_admin(user_id)

    # =========================================================================
    # Multi-Sheet Helper Methods
    # =========================================================================
    def get_enabled_sheets(self) -> List[str]:
        """
        Get list of all enabled sheet names.

        Returns:
            List of sheet names with enabled=True
        """
        return [
            name for name, config in self.GOOGLE_SHEETS_CONFIG.items()
            if config.get("enabled", False)
        ]

    def get_sheet_config(self, sheet_name: str) -> Optional[Dict]:
        """
        Get configuration for a specific sheet.

        Args:
            sheet_name: Name of the sheet

        Returns:
            Configuration dictionary or None if not found
        """
        return self.GOOGLE_SHEETS_CONFIG.get(sheet_name)

    def is_sheet_enabled(self, sheet_name: str) -> bool:
        """
        Check if a sheet is enabled for indexing.

        Args:
            sheet_name: Name of the sheet

        Returns:
            True if sheet is enabled
        """
        config = self.get_sheet_config(sheet_name)
        return config.get("enabled", False) if config else False

    def enable_sheet(self, sheet_name: str):
        """
        Enable a sheet for indexing.

        Args:
            sheet_name: Name of the sheet to enable
        """
        if sheet_name in self.GOOGLE_SHEETS_CONFIG:
            self.GOOGLE_SHEETS_CONFIG[sheet_name]["enabled"] = True

    def disable_sheet(self, sheet_name: str):
        """
        Disable a sheet from indexing.

        Args:
            sheet_name: Name of the sheet to disable
        """
        if sheet_name in self.GOOGLE_SHEETS_CONFIG:
            self.GOOGLE_SHEETS_CONFIG[sheet_name]["enabled"] = False

    def get_sheets_by_priority(self, priority: int) -> List[str]:
        """
        Get all sheets with a specific priority level.

        Args:
            priority: Priority level (1=highest)

        Returns:
            List of sheet names
        """
        return [
            name for name, config in self.GOOGLE_SHEETS_CONFIG.items()
            if config.get("priority") == priority
        ]


# Singleton instance
settings = Settings()


# Export for convenience
__all__ = ["settings", "Settings"]
