#!/usr/bin/env python3
"""
NeurIPS Conference Scraper
Handles OpenReview and NeurIPS proceedings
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


class NeurIPSScraper(ConferenceBase):
    """NeurIPS-specific scraper implementation"""
    
    def __init__(self, year: int):
        super().__init__("NeurIPS", year)
        # Use API2 for 2023+ as per OpenReview documentation
        if year >= 2023:
            self.openreview_api = "https://api2.openreview.net"
        else:
            self.openreview_api = "https://api.openreview.net"
        
    def get_base_url(self) -> str:
        """NeurIPS uses multiple sites"""
        if self.year >= 2022:
            return f"https://openreview.net/group?id=NeurIPS.cc/{self.year}/Conference"
        else:
            return f"https://papers.nips.cc/paper/{self.year}"
    
    def get_papers_list_url(self) -> str:
        """NeurIPS main proceedings page"""
        if self.year >= 2022:
            # Use correct API endpoint based on year
            if self.year >= 2023:
                # API2 uses different query parameters
                return f"{self.openreview_api}/notes?content.venueid=NeurIPS.cc/{self.year}/Conference&limit=1000"
            else:
                # API1 still works for 2022
                return f"{self.openreview_api}/notes?invitation=NeurIPS.cc/{self.year}/Conference/-/Blind_Submission&details=replyCount&limit=1000"
        else:
            return f"https://papers.nips.cc/paper/{self.year}"
    
    async def scrape_papers_list(self, session: aiohttp.ClientSession) -> List[Dict]:
        """
        Scrape NeurIPS papers
        Uses OpenReview API for recent years, HTML scraping for older
        """
        papers = []
        
        if self.year >= 2022:
            papers = await self._scrape_openreview(session)
        else:
            papers = await self._scrape_legacy_neurips(session)
        
        return papers
    
    async def _scrape_openreview(self, session: aiohttp.ClientSession) -> List[Dict]:
        """Scrape from OpenReview using API"""
        papers = []
        
        # Use correct API endpoint based on year (limit max 1000 for API2)
        if self.year >= 2023:
            url = f"{self.openreview_api}/notes?content.venueid=NeurIPS.cc/{self.year}/Conference&limit=1000"
        else:
            url = f"{self.openreview_api}/notes?invitation=NeurIPS.cc/{self.year}/Conference/-/Blind_Submission&details=replyCount&limit=1000"
        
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
                            
                            # Only include accepted papers (those with NeurIPS venue)
                            # Skip papers without venue (likely not accepted) or without NeurIPS in venue
                            if not venue_str or 'NeurIPS' not in venue_str:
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
                            # API1 format (2022 and earlier)
                            if not note.get('venue', '').startswith('NeurIPS'):
                                continue
                                
                            title = content.get('title', '')
                            authors = content.get('authors', [])
                            abstract = content.get('abstract', '')
                            keywords = content.get('keywords', [])
                        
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
    
    async def _scrape_legacy_neurips(self, session: aiohttp.ClientSession) -> List[Dict]:
        """Scrape older NeurIPS from papers.nips.cc"""
        papers = []
        url = self.get_papers_list_url()
        
        html = await self.fetch_page(session, url)
        if not html:
            return papers
        
        soup = BeautifulSoup(html, 'html.parser')
        
        # Legacy NeurIPS format
        for item in soup.find_all('li'):
            link = item.find('a', href=True)
            if link and '/paper/' in link['href']:
                title = link.get_text(strip=True)
                
                paper = {
                    'title': title,
                    'paper_id': self.generate_paper_id(title),
                    'authors': [],  # Extract from detail page
                    'abstract': None,  # Extract from detail page
                    'pdf_url': None,  # Will be constructed from detail URL
                    'detail_url': f"https://papers.nips.cc{link['href']}",
                    'conference': self.name,
                    'year': self.year
                }
                
                # Extract authors if present in list item
                authors_text = item.get_text()
                if '•' in authors_text:
                    authors_part = authors_text.split('•')[0].replace(title, '').strip()
                    paper['authors'] = [a.strip() for a in authors_part.split(',') if a.strip()]
                
                papers.append(paper)
        
        return papers
    
    async def scrape_paper_details(self, session: aiohttp.ClientSession, paper: Dict) -> Dict:
        """
        Get paper details from detail page
        """
        if not paper.get('detail_url'):
            return paper
        
        # For OpenReview papers, we already have all details
        if 'openreview.net' in paper['detail_url']:
            return paper
        
        # For legacy papers, scrape detail page
        html = await self.fetch_page(session, paper['detail_url'])
        if not html:
            return paper
        
        soup = BeautifulSoup(html, 'html.parser')
        
        # Extract abstract
        abstract_elem = soup.find('p', class_='abstract')
        if abstract_elem:
            paper['abstract'] = abstract_elem.get_text(strip=True)
        
        # Extract authors if not already present
        if not paper['authors']:
            authors_elem = soup.find('p', class_='authors')
            if authors_elem:
                authors_text = authors_elem.get_text(strip=True)
                paper['authors'] = [a.strip() for a in re.split(r'[,;]', authors_text)]
        
        # Extract PDF URL
        pdf_link = soup.find('a', href=True, text=re.compile(r'PDF|pdf|Paper'))
        if pdf_link:
            paper['pdf_url'] = f"https://papers.nips.cc{pdf_link['href']}"
        
        return paper
    
    def get_pdf_url_patterns(self, paper: Dict) -> List[str]:
        """
        Generate possible PDF URLs for NeurIPS papers
        """
        urls = []
        
        # OpenReview pattern (primary for 2022+)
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
        
        # Legacy NeurIPS patterns for pre-2022 papers
        if paper.get('detail_url') and 'papers.nips.cc' in paper.get('detail_url', ''):
            detail = paper['detail_url']
            # Replace .html with .pdf, or add .pdf
            pdf_url = detail.replace('.html', '.pdf')
            if not pdf_url.endswith('.pdf'):
                pdf_url = pdf_url + '.pdf'
            urls.append(pdf_url)
            
            # Try /file/ pattern
            paper_num = re.search(r'/paper/(\d+)', detail)
            if paper_num:
                urls.append(f"https://papers.nips.cc/paper_files/paper/{self.year}/file/{paper_num.group(1)}-Paper.pdf")
                urls.append(f"https://papers.nips.cc/paper/{self.year}/file/{paper_num.group(1)}-Paper.pdf")
        
        # Remove duplicates while preserving order
        seen = set()
        unique_urls = []
        for url in urls:
            if url and url not in seen:
                seen.add(url)
                unique_urls.append(url)
        
        return unique_urls


# Test function
async def test_neurips_scraper():
    """Test NeurIPS scraper"""
    import logging
    logging.basicConfig(level=logging.INFO, format='%(name)s - %(levelname)s - %(message)s')
    
    # Test with 2023 (uses OpenReview API2)
    scraper = NeurIPSScraper(2023)
    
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
    papers = asyncio.run(test_neurips_scraper())