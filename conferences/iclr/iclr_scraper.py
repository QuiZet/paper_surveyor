#!/usr/bin/env python3
"""
ICLR Conference Scraper
Handles OpenReview API for ICLR papers
"""
import re
import json
import asyncio
from typing import Dict, List, Optional
from pathlib import Path
import aiohttp
from bs4 import BeautifulSoup
import sys
import os

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from conferences.base.conference_base import ConferenceBase


class ICLRScraper(ConferenceBase):
    """ICLR-specific scraper implementation"""
    
    def __init__(self, year: int):
        super().__init__("ICLR", year)
        # Use API2 for 2024+ (ICLR 2023 still uses the old API)
        if year >= 2024:
            self.openreview_api = "https://api2.openreview.net"
        else:
            self.openreview_api = "https://api.openreview.net"
        
    def get_base_url(self) -> str:
        """ICLR uses OpenReview exclusively"""
        return f"https://openreview.net/group?id=ICLR.cc/{self.year}/Conference"
    
    def get_papers_list_url(self) -> str:
        """ICLR main proceedings page"""
        # Use correct API endpoint based on year
        if self.year >= 2024:
            # API2 uses different query parameters (for 2024+)
            return f"{self.openreview_api}/notes?content.venueid=ICLR.cc/{self.year}/Conference&limit=1000"
        else:
            # API1 works for 2023 and earlier
            return f"{self.openreview_api}/notes?invitation=ICLR.cc/{self.year}/Conference/-/Blind_Submission&details=replyCount&limit=1000"
    
    async def scrape_papers_list(self, session: aiohttp.ClientSession) -> List[Dict]:
        """
        Scrape ICLR papers from OpenReview API
        """
        papers = []
        papers = await self._scrape_openreview(session)
        return papers
    
    async def _scrape_openreview(self, session: aiohttp.ClientSession) -> List[Dict]:
        """Scrape from OpenReview using API"""
        papers = []
        
        # Use correct API endpoint based on year (limit max 1000 for API2)
        if self.year >= 2024:
            url = f"{self.openreview_api}/notes?content.venueid=ICLR.cc/{self.year}/Conference&limit=1000"
        else:
            url = f"{self.openreview_api}/notes?invitation=ICLR.cc/{self.year}/Conference/-/Blind_Submission&details=replyCount&limit=1000"
        
        try:
            async with session.get(url, timeout=60) as response:
                if response.status == 200:
                    data = await response.json()
                    all_notes = data.get('notes', [])
                    self.logger.info(f"Retrieved {len(all_notes)} notes from API")
                    
                    for note in all_notes:
                        content = note.get('content', {})
                        
                        # For API2 (2024+), check venue field in content or note
                        if self.year >= 2024:
                            # Check if paper is accepted (has venue information)
                            venue_info = content.get('venue', {})
                            if isinstance(venue_info, dict):
                                venue_str = venue_info.get('value', '')
                            else:
                                venue_str = str(venue_info) if venue_info else ''
                            
                            # Also check note-level venue if content venue is empty
                            if not venue_str:
                                note_venue = note.get('venue', '')
                                venue_str = str(note_venue) if note_venue else ''
                            
                            # Only include accepted papers (those with ICLR venue)
                            # Skip papers without venue (likely not accepted) or without ICLR in venue
                            if not venue_str or 'ICLR' not in venue_str:
                                continue
                                
                            # Extract title and other fields from API2 format
                            title_info = content.get('title', {})
                            title = title_info.get('value', '') if isinstance(title_info, dict) else str(title_info)
                            
                            authors_info = content.get('authors', {})
                            authors = authors_info.get('value', []) if isinstance(authors_info, dict) else []
                            
                            abstract_info = content.get('abstract', {})
                            abstract = abstract_info.get('value', '') if isinstance(abstract_info, dict) else str(abstract_info)
                            
                            keywords_info = content.get('keywords', {})
                            keywords = keywords_info.get('value', []) if isinstance(keywords_info, dict) else []
                            
                        else:
                            # API1 format (2023 and earlier)
                            # For older years, venue filtering is not reliable
                            # Include all papers from blind submission invitation
                            # Users can filter later based on acceptance status if needed
                            title = content.get('title', '')
                            authors = content.get('authors', [])
                            abstract = content.get('abstract', '')
                            keywords = content.get('keywords', [])
                            
                            # Skip if no title (invalid paper)
                            if not title:
                                continue
                        
                        paper = {
                            'title': title,
                            'paper_id': note.get('id', self.generate_paper_id(title)),
                            'authors': authors,
                            'abstract': abstract,
                            'pdf_url': f"https://openreview.net/pdf?id={note.get('id')}",
                            'detail_url': f"https://openreview.net/forum?id={note.get('id')}",
                            'conference': self.name,
                            'year': self.year,
                            'keywords': keywords
                        }
                        papers.append(paper)
                            
        except Exception as e:
            self.logger.error(f"Error scraping OpenReview: {e}")
        
        self.logger.info(f"Successfully scraped {len(papers)} papers from OpenReview")
        return papers
    
    async def scrape_paper_details(self, session: aiohttp.ClientSession, paper: Dict) -> Dict:
        """
        Get paper details from detail page
        For OpenReview papers, we already have all details from the API
        """
        if not paper.get('detail_url'):
            return paper
        
        # For OpenReview papers, we already have all details
        if 'openreview.net' in paper['detail_url']:
            return paper
        
        # This shouldn't be reached for ICLR since they use OpenReview exclusively
        # But keeping for completeness
        html = await self.fetch_page(session, paper['detail_url'])
        if not html:
            return paper
        
        soup = BeautifulSoup(html, 'html.parser')
        
        # Extract abstract if not present
        if not paper.get('abstract'):
            abstract = self.extract_abstract_from_html(html, soup)
            if abstract:
                paper['abstract'] = abstract
        
        return paper
    
    def get_pdf_url_patterns(self, paper: Dict) -> List[str]:
        """
        Generate possible PDF URLs for ICLR papers
        """
        urls = []
        
        # OpenReview pattern (primary for all ICLR years)
        if paper.get('paper_id'):
            urls.append(f"https://openreview.net/pdf?id={paper['paper_id']}")
        
        # Add original URL if exists (from scraping)
        if paper.get('pdf_url'):
            urls.append(paper['pdf_url'])
            
        # For OpenReview papers, also try direct PDF URL from content
        if paper.get('detail_url') and 'openreview.net' in paper['detail_url']:
            paper_id = paper.get('paper_id', '')
            if paper_id:
                # Try both PDF endpoints
                urls.append(f"https://openreview.net/pdf?id={paper_id}")
                urls.append(f"https://openreview.net/pdf/{paper_id}")
        
        # Remove duplicates while preserving order
        seen = set()
        unique_urls = []
        for url in urls:
            if url and url not in seen:
                seen.add(url)
                unique_urls.append(url)
        
        return unique_urls


# Test function
async def test_iclr_scraper():
    """Test ICLR scraper"""
    import logging
    logging.basicConfig(level=logging.INFO, format='%(name)s - %(levelname)s - %(message)s')
    
    # Test with 2024 (uses OpenReview API2)
    scraper = ICLRScraper(2024)
    
    print(f"Testing {scraper.name} {scraper.year} scraper...")
    print(f"Base URL: {scraper.get_base_url()}")
    print(f"Papers list URL: {scraper.get_papers_list_url()}")
    
    # Scrape first few papers
    async with aiohttp.ClientSession() as session:
        papers = await scraper.scrape_papers_list(session)
    
    print(f"\nFound {len(papers)} papers")
    
    # Show first few papers
    for i, paper in enumerate(papers[:3]):
        print(f"\nPaper {i+1}:")
        print(f"  Title: {paper['title'][:80]}...")
        print(f"  Authors: {', '.join(paper['authors'][:3]) if paper['authors'] else 'N/A'}")
        print(f"  Abstract: {paper['abstract'][:100] if paper['abstract'] else 'N/A'}...")
        print(f"  PDF URL: {paper.get('pdf_url', 'N/A')}")
    
    return papers


if __name__ == "__main__":
    # Test the scraper
    papers = asyncio.run(test_iclr_scraper())