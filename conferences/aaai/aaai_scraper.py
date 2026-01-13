#!/usr/bin/env python3
"""
AAAI Conference Scraper
Now uses fast hybrid approach with lxml and arXiv
"""

# Import the fast hybrid scraper
from conferences.aaai.aaai_scraper_fast import AAAIScraperFast


class AAAIScraper(AAAIScraperFast):
    """
    AAAI-specific scraper implementation
    Now uses fast hybrid approach:
    - lxml for fast DBLP parsing (3 seconds vs 5+ minutes)
    - arXiv for abstracts and PDFs (~50% coverage)
    """
    pass  # Inherit everything from AAAIScraperFast


# For backwards compatibility
__all__ = ['AAAIScraper']