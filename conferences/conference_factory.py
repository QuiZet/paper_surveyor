#!/usr/bin/env python3
"""
Conference Factory
Dynamically loads and manages conference-specific scrapers
"""
from typing import Optional, Dict, List
import logging
from pathlib import Path

# Import all conference scrapers
from conferences.aamas import AAMASScraper
from conferences.neurips import NeurIPSScraper
from conferences.iclr import ICLRScraper
from conferences.icml import ICMLScraper
from conferences.aaai import AAAIScraper
# from conferences.cvpr import CVPRScraper  # To be implemented


class ConferenceFactory:
    """Factory for creating conference-specific scrapers"""
    
    # Registry of available conferences
    CONFERENCES = {
        'AAMAS': AAMASScraper,
        'NeurIPS': NeurIPSScraper,
        'ICLR': ICLRScraper,
        'ICML': ICMLScraper,
        'AAAI': AAAIScraper,
        # 'CVPR': CVPRScraper,
    }
    
    # Conference aliases
    ALIASES = {
        'neurips': 'NeurIPS',
        'nips': 'NeurIPS',
        'aamas': 'AAMAS',
        'icml': 'ICML',
        'iclr': 'ICLR',
        'aaai': 'AAAI',
        'cvpr': 'CVPR',
    }
    
    @classmethod
    def get_scraper(cls, conference_name: str, year: int):
        """
        Get a conference scraper instance
        
        Args:
            conference_name: Name of conference (case insensitive)
            year: Conference year
            
        Returns:
            Conference scraper instance or None if not found
        """
        # Normalize conference name
        name_lower = conference_name.lower()
        
        # Check aliases
        if name_lower in cls.ALIASES:
            conference_name = cls.ALIASES[name_lower]
        elif conference_name not in cls.CONFERENCES:
            # Try to match case-insensitive
            for conf in cls.CONFERENCES:
                if conf.lower() == name_lower:
                    conference_name = conf
                    break
        
        # Get scraper class
        scraper_class = cls.CONFERENCES.get(conference_name)
        
        if not scraper_class:
            logging.warning(f"No scraper found for conference: {conference_name}")
            return None
        
        # Create instance
        return scraper_class(year)
    
    @classmethod
    def list_conferences(cls) -> List[str]:
        """Get list of supported conferences"""
        return list(cls.CONFERENCES.keys())
    
    @classmethod
    def is_supported(cls, conference_name: str) -> bool:
        """Check if a conference is supported"""
        name_lower = conference_name.lower()
        return (name_lower in cls.ALIASES or 
                conference_name in cls.CONFERENCES or
                any(conf.lower() == name_lower for conf in cls.CONFERENCES))


# Example usage
if __name__ == "__main__":
    import asyncio
    
    async def test_factory():
        # List supported conferences
        print("Supported conferences:", ConferenceFactory.list_conferences())
        
        # Test AAMAS scraper
        print("\n" + "="*50)
        print("Testing AAMAS 2025")
        print("="*50)
        
        aamas = ConferenceFactory.get_scraper("AAMAS", 2025)
        if aamas:
            papers = await aamas.scrape_all()
            print(f"Found {len(papers)} AAMAS papers")
            
            if papers:
                print(f"First paper: {papers[0]['title']}")
                urls = aamas.get_pdf_url_patterns(papers[0])
                print(f"PDF URL patterns: {len(urls)}")
        
        # Test NeurIPS scraper
        print("\n" + "="*50)
        print("Testing NeurIPS 2023")
        print("="*50)
        
        neurips = ConferenceFactory.get_scraper("neurips", 2023)  # Test alias
        if neurips:
            # Just get a few papers for testing
            async with aiohttp.ClientSession() as session:
                papers = await neurips.scrape_papers_list(session)
            print(f"Found {len(papers)} NeurIPS papers")
            
            if papers:
                print(f"First paper: {papers[0]['title'][:60]}...")
    
    import aiohttp
    asyncio.run(test_factory())