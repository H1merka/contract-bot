"""
Organization Alias Generator

Generates search aliases for organization names including:
- Variants without legal forms (ООО, АО, etc.)
- Transliterations
- Abbreviations
- Clean versions
"""

import re
import logging
from typing import List

from src.utils.transliteration import transliterate
from src.utils.text_processing import normalize_text

logger = logging.getLogger(__name__)


class AliasGenerator:
    """Generate search aliases for organization names."""

    # Legal forms to remove
    LEGAL_FORMS = [
        r'\bООО\b', r'\bОАО\b', r'\bЗАО\b', r'\bПАО\b', r'\bАО\b',
        r'\bИП\b', r'\bНКО\b', r'\bАНО\b', r'\bФГУП\b', r'\bМУП\b',
        r'\bЧГООХК\b', r'\bАКБ\b', r'\bГК\b', r'\bТОО\b',
        r'[\"\'«»]'  # Remove quotes
    ]

    def generate_aliases(self, canonical_name: str) -> List[tuple[str, str]]:
        """
        Generate aliases for organization name.

        Args:
            canonical_name: Canonical organization name

        Returns:
            List of (alias, normalized_alias) tuples
        """
        aliases = set()

        # 1. Original name
        aliases.add(canonical_name.strip())

        # 2. Name without legal form
        name_without_form = self._strip_legal_form(canonical_name)
        aliases.add(name_without_form.strip())

        # 3. Clean version (no special chars)
        clean_name = re.sub(r'[^\w\s-]', '', name_without_form)
        clean_name = re.sub(r'\s+', ' ', clean_name).strip()
        aliases.add(clean_name)

        # 4. Version without spaces
        aliases.add(clean_name.replace(' ', ''))

        # 5. Version without hyphens
        aliases.add(clean_name.replace('-', ''))

        # 6. Individual significant words (length > 3)
        words = clean_name.split()
        for word in words:
            word_clean = word.strip('-').strip()
            if len(word_clean) > 3:
                aliases.add(word_clean)

        # 7. Transliteration
        translit_name = transliterate(clean_name)
        aliases.add(translit_name)
        aliases.add(translit_name.replace(' ', ''))

        # 8. Abbreviation (first letters of words)
        if len(words) > 1:
            abbrev = ''.join(w[0] for w in words if w)
            if len(abbrev) > 1:
                aliases.add(abbrev)

        # Filter out empty/short aliases
        aliases = {a for a in aliases if a and len(a) > 1}

        # Create tuples with normalized versions
        alias_tuples = [
            (alias, normalize_text(alias))
            for alias in aliases
        ]

        logger.debug(
            f"Generated {len(alias_tuples)} aliases for '{canonical_name}'"
        )

        return alias_tuples

    def _strip_legal_form(self, name: str) -> str:
        """
        Remove legal form from organization name.

        Args:
            name: Organization name

        Returns:
            Name without legal form
        """
        result = name
        for pattern in self.LEGAL_FORMS:
            result = re.sub(pattern, '', result, flags=re.IGNORECASE)

        # Clean up extra spaces
        result = re.sub(r'\s+', ' ', result).strip()

        return result
