"""
Admin Manager - Runtime Administrator Management

Manages runtime administrator list stored in JSON file.
This allows adding administrators without modifying .env file.
"""

import json
import logging
from pathlib import Path
from typing import Set

logger = logging.getLogger(__name__)


class AdminManager:
    """
    Manages runtime administrators.

    Runtime admins are stored in data/runtime_admins.json and persist
    across bot restarts. This complements the static ADMIN_USER_IDS
    from .env configuration.
    """

    def __init__(self, data_dir: str = "./data"):
        """
        Initialize AdminManager.

        Args:
            data_dir: Directory for storing runtime admin data
        """
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)

        self.admins_file = self.data_dir / "runtime_admins.json"
        self._runtime_admins: Set[int] = set()

        # Load existing admins from file
        self._load_admins()

    def _load_admins(self) -> None:
        """Load runtime admins from JSON file."""
        if self.admins_file.exists():
            try:
                with open(self.admins_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._runtime_admins = set(data.get("admin_user_ids", []))
                    logger.info(f"Loaded {len(self._runtime_admins)} runtime admins")
            except Exception as e:
                logger.error(f"Failed to load runtime admins: {e}")
                self._runtime_admins = set()
        else:
            logger.info("No runtime admins file found, starting with empty list")
            self._runtime_admins = set()

    def _save_admins(self) -> None:
        """Save runtime admins to JSON file."""
        try:
            data = {
                "admin_user_ids": list(self._runtime_admins),
                "description": "Runtime administrators added via /make_me_admin command"
            }

            with open(self.admins_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)

            logger.info(f"Saved {len(self._runtime_admins)} runtime admins")
        except Exception as e:
            logger.error(f"Failed to save runtime admins: {e}")

    def add_admin(self, user_id: int) -> bool:
        """
        Add user as runtime administrator.

        Args:
            user_id: Telegram user ID

        Returns:
            True if user was added, False if already admin
        """
        if user_id in self._runtime_admins:
            return False

        self._runtime_admins.add(user_id)
        self._save_admins()
        logger.info(f"Added runtime admin: {user_id}")
        return True

    def remove_admin(self, user_id: int) -> bool:
        """
        Remove user from runtime administrators.

        Args:
            user_id: Telegram user ID

        Returns:
            True if user was removed, False if was not admin
        """
        if user_id not in self._runtime_admins:
            return False

        self._runtime_admins.remove(user_id)
        self._save_admins()
        logger.info(f"Removed runtime admin: {user_id}")
        return True

    def is_runtime_admin(self, user_id: int) -> bool:
        """
        Check if user is runtime administrator.

        Args:
            user_id: Telegram user ID

        Returns:
            True if user is runtime admin
        """
        return user_id in self._runtime_admins

    def get_all_runtime_admins(self) -> Set[int]:
        """
        Get all runtime administrator IDs.

        Returns:
            Set of user IDs
        """
        return self._runtime_admins.copy()

    def count(self) -> int:
        """
        Get number of runtime administrators.

        Returns:
            Count of runtime admins
        """
        return len(self._runtime_admins)


# Singleton instance
_admin_manager = None


def get_admin_manager() -> AdminManager:
    """
    Get singleton AdminManager instance.

    Returns:
        AdminManager instance
    """
    global _admin_manager
    if _admin_manager is None:
        _admin_manager = AdminManager()
    return _admin_manager


# Export for convenience
__all__ = ["AdminManager", "get_admin_manager"]
