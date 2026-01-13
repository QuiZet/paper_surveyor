#!/usr/bin/env python3
"""
ICML Conference Scraper
Handles OpenReview API for ICML papers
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


class ICMLScraper(ConferenceBase):
    """ICML-specific scraper implementation"""
    
    def __init__(self, year: int):
        super().__init__("ICML", year)
        # Use API2 for 2023+ (ICML moved to OpenReview in 2023)
        if year >= 2023:
            self.openreview_api = "https://api2.openreview.net"
        else:
            self.openreview_api = "https://api.openreview.net"
        
    def get_base_url(self) -> str:
        """ICML uses OpenReview for recent years"""
        if self.year >= 2023:
            return f"https://openreview.net/group?id=ICML.cc/{self.year}/Conference"
        else:
            # Legacy ICML proceedings
            return f"https://proceedings.mlr.press/v{self._get_pmlr_volume()}/index.html"
    
    def _get_pmlr_volume(self) -> int:
        """Get PMLR volume number for ICML year"""
        # ICML PMLR volume mapping (approximate, may need updates)
        volume_map = {
            2022: 162,
            2021: 139,
            2020: 119,
            2019: 97,
            2018: 80,
            2017: 70,
            2016: 48,
            2015: 37,
        }
        return volume_map.get(self.year, self.year)
    
    def get_papers_list_url(self) -> str:
        """ICML main proceedings page"""
        # Use correct API endpoint based on year
        if self.year >= 2023:
            # API2 uses different query parameters (for 2023+)
            return f"{self.openreview_api}/notes?content.venueid=ICML.cc/{self.year}/Conference&limit=1000"
        else:
            # Legacy PMLR proceedings
            return f"https://proceedings.mlr.press/v{self._get_pmlr_volume()}/index.html"
    
    async def scrape_papers_list(self, session: aiohttp.ClientSession) -> List[Dict]:
        """
        Scrape ICML papers from OpenReview API or PMLR
        """
        papers = []
        
        if self.year >= 2023:
            papers = await self._scrape_openreview(session)
        else:
            papers = await self._scrape_pmlr(session)
        
        return papers
    
    async def _scrape_openreview(self, session: aiohttp.ClientSession) -> List[Dict]:
        """Scrape from OpenReview using API"""
        papers = []
        
        # Use correct API endpoint based on year (limit max 1000 for API2)
        if self.year >= 2023:
            url = f"{self.openreview_api}/notes?content.venueid=ICML.cc/{self.year}/Conference&limit=1000"
        else:
            url = f"{self.openreview_api}/notes?invitation=ICML.cc/{self.year}/Conference/-/Blind_Submission&details=replyCount&limit=1000"
        
        try:
            async with session.get(url, timeout=60) as response:
                if response.status == 200:
                    data = await response.json()
                    all_notes = data.get('notes', [])
                    self.logger.info(f"Retrieved {len(all_notes)} notes from API")
                    
                    for note in all_notes:
                        content = note.get('content', {})
                        
                        # For API2 (2023+), check venue field in content or note
                        if self.year >= 2023:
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
                            
                            # Only include accepted papers (those with ICML venue)
                            # Skip papers without venue (likely not accepted) or without ICML in venue
                            if not venue_str or 'ICML' not in venue_str:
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
                            # API1 format (2022 and earlier) - though ICML didn't use OpenReview then
                            # For older years, venue filtering is not reliable
                            # Include all papers from blind submission invitation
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
    
    async def _scrape_pmlr(self, session: aiohttp.ClientSession) -> List[Dict]:
        """Scrape from PMLR proceedings for older ICML papers"""
        papers = []
        url = self.get_papers_list_url()
        
        html = await self.fetch_page(session, url)
        if not html:
            return papers
        
        soup = BeautifulSoup(html, 'html.parser')
        
        # PMLR proceedings format
        for article in soup.find_all('div', class_='paper'):
            title_elem = article.find('p', class_='title')
            if not title_elem:
                continue
                
            title = title_elem.get_text(strip=True)
            
            # Extract authors
            authors_elem = article.find('p', class_='details')
            authors = []
            if authors_elem:
                authors_text = authors_elem.get_text(strip=True)
                # Remove the page numbers and year info
                authors_text = re.sub(r'\s+\d+-\d+;\s+Proceedings.*', '', authors_text)
                authors = [a.strip() for a in authors_text.split(',') if a.strip()]
            
            # Extract PDF link
            pdf_link = article.find('a', href=True, text=re.compile(r'PDF|pdf'))
            pdf_url = None
            if pdf_link:
                href = pdf_link['href']
                if href.startswith('http'):
                    pdf_url = href
                else:
                    pdf_url = f"https://proceedings.mlr.press{href}"
            
            # Extract detail page link
            detail_link = article.find('a', href=True, class_='title-link')
            detail_url = None
            if detail_link:
                href = detail_link['href']
                if href.startswith('http'):
                    detail_url = href
                else:
                    detail_url = f"https://proceedings.mlr.press{href}"
            
            paper = {
                'title': title,
                'paper_id': self.generate_paper_id(title),
                'authors': authors,
                'abstract': None,  # Extract from detail page
                'pdf_url': pdf_url,
                'detail_url': detail_url,
                'conference': self.name,
                'year': self.year,
                'keywords': []
            }
            papers.append(paper)
        
        self.logger.info(f"Successfully scraped {len(papers)} papers from PMLR")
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
        
        # For PMLR papers, scrape detail page for abstract
        html = await self.fetch_page(session, paper['detail_url'])
        if not html:
            return paper
        
        soup = BeautifulSoup(html, 'html.parser')
        
        # Extract abstract if not present
        if not paper.get('abstract'):
            abstract_elem = soup.find('div', class_='abstract')
            if abstract_elem:
                # Remove the "Abstract" header
                abstract_text = abstract_elem.get_text(strip=True)
                if abstract_text.startswith('Abstract'):
                    abstract_text = abstract_text[8:].strip()
                paper['abstract'] = abstract_text
        
        return paper
    
    def get_pdf_url_patterns(self, paper: Dict) -> List[str]:
        """
        Generate possible PDF URLs for ICML papers
        """
        urls = []
        
        # OpenReview pattern (primary for 2023+ ICML years)
        if paper.get('paper_id') and self.year >= 2023:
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
        
        # PMLR patterns for pre-2023 papers
        if paper.get('detail_url') and 'proceedings.mlr.press' in paper.get('detail_url', ''):
            # Extract paper identifier from detail URL
            match = re.search(r'/v\d+/([^/]+)\.html', paper['detail_url'])
            if match:
                paper_slug = match.group(1)
                volume = self._get_pmlr_volume()
                urls.append(f"https://proceedings.mlr.press/v{volume}/{paper_slug}.pdf")
                # Alternative format
                urls.append(f"https://proceedings.mlr.press/v{volume}/{paper_slug}/{paper_slug}.pdf")
        
        # Remove duplicates while preserving order
        seen = set()
        unique_urls = []
        for url in urls:
            if url and url not in seen:
                seen.add(url)
                unique_urls.append(url)
        
        return unique_urls


# Test function
async def test_icml_scraper():
    """Test ICML scraper"""
    import logging
    logging.basicConfig(level=logging.INFO, format='%(name)s - %(levelname)s - %(message)s')
    
    # Test with 2024 (uses OpenReview API2)
    scraper = ICMLScraper(2024)
    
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
    papers = asyncio.run(test_icml_scraper())