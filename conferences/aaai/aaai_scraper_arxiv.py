#!/usr/bin/env python3
"""
AAAI Conference Scraper with arXiv integration
Uses DBLP for paper list, arXiv for content
"""
import re
import asyncio
from typing import Dict, List, Optional
import aiohttp
import sys
import os
import json
import logging
from bs4 import BeautifulSoup
import urllib.parse

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from conferences.base.conference_base import ConferenceBase


class AAAIScraperArxiv(ConferenceBase):
    """AAAI scraper using DBLP + arXiv hybrid approach"""
    
    def __init__(self, year: int):
        super().__init__("AAAI", year)
        self.arxiv_base = "http://export.arxiv.org/api/query"
        
    def get_base_url(self) -> str:
        """DBLP base URL for AAAI"""
        return f"https://dblp.org/db/conf/aaai/aaai{self.year}.html"
    
    def get_papers_list_url(self) -> str:
        """DBLP URL for the conference year"""
        return self.get_base_url()
    
    async def search_arxiv(self, session: aiohttp.ClientSession, title: str, first_author: str) -> Optional[Dict]:
        """
        Search arXiv for a paper by title and first author
        Returns paper metadata including abstract and PDF URL
        """
        # Clean title for search
        clean_title = re.sub(r'[^\w\s]', ' ', title).strip()
        clean_title = re.sub(r'\s+', ' ', clean_title)
        
        # Build search query
        # Try exact title match first
        query = f'ti:"{clean_title}"'
        
        # Add author if available
        if first_author:
            # Extract last name from author
            author_parts = first_author.strip().split()
            if author_parts:
                last_name = author_parts[-1]
                query += f' AND au:{last_name}'
        
        params = {
            'search_query': query,
            'max_results': 1,
            'sortBy': 'relevance'
        }
        
        try:
            url = f"{self.arxiv_base}?{urllib.parse.urlencode(params)}"
            async with session.get(url, timeout=10) as response:
                if response.status == 200:
                    content = await response.text()
                    
                    # Parse arXiv XML response
                    soup = BeautifulSoup(content, 'xml')
                    entry = soup.find('entry')
                    
                    if entry:
                        # Extract metadata
                        arxiv_id = entry.find('id').text.split('/')[-1] if entry.find('id') else None
                        abstract = entry.find('summary').text.strip() if entry.find('summary') else None
                        
                        # Get PDF URL
                        pdf_link = None
                        for link in entry.find_all('link'):
                            if link.get('title') == 'pdf':
                                pdf_link = link.get('href')
                                # Ensure it's a PDF link
                                if pdf_link and not pdf_link.endswith('.pdf'):
                                    pdf_link = pdf_link.replace('/abs/', '/pdf/') + '.pdf'
                                break
                        
                        # Get all authors
                        authors = []
                        for author in entry.find_all('author'):
                            name = author.find('name')
                            if name:
                                authors.append(name.text.strip())
                        
                        return {
                            'arxiv_id': arxiv_id,
                            'abstract': abstract,
                            'pdf_url': pdf_link,
                            'arxiv_authors': authors
                        }
        except Exception as e:
            self.logger.debug(f"Error searching arXiv for '{title[:50]}...': {e}")
        
        return None
    
    async def fetch_page_with_timeout(self, session: aiohttp.ClientSession, url: str, timeout: int = 300) -> Optional[str]:
        """Fetch a page with custom timeout for slow sites like DBLP"""
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        }
        
        try:
            async with session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=timeout)) as response:
                if response.status == 200:
                    content = await response.text()
                    self.logger.info(f"Successfully fetched {len(content)} bytes from {url}")
                    return content
        except Exception as e:
            self.logger.error(f"Error fetching {url}: {e}")
        
        return None
    
    async def scrape_papers_list_fast(self, session: aiohttp.ClientSession) -> List[Dict]:
        """
        Quickly parse DBLP for basic paper info (title + first author only)
        Uses string parsing instead of BeautifulSoup for speed
        """
        papers = []
        
        url = self.get_papers_list_url()
        self.logger.info(f"Fetching DBLP page: {url}")
        
        html_content = await self.fetch_page_with_timeout(session, url, timeout=60)
        if not html_content:
            return papers
        
        self.logger.info(f"Parsing paper entries (fast mode)...")
        
        # Parse with BeautifulSoup for reliability (faster with lxml parser)
        self.logger.info("Parsing HTML with BeautifulSoup...")
        soup = BeautifulSoup(html_content, 'lxml')
        
        # Find all paper entries
        entries = soup.find_all('li', class_='entry inproceedings')
        self.logger.info(f"Found {len(entries)} paper entries")
        
        for entry in entries:
            try:
                # Extract title
                title_elem = entry.find('span', class_='title', itemprop='name')
                if not title_elem:
                    continue
                
                title = title_elem.get_text(strip=True)
                
                # Extract first author
                first_author = ""
                author_elem = entry.find('span', itemprop='author')
                if author_elem:
                    name_elem = author_elem.find('span', itemprop='name')
                    if name_elem:
                        first_author = name_elem.get('title', '').strip()
                
                # Generate paper ID
                paper_id = self.generate_paper_id(title)
                
                paper = {
                    'title': title,
                    'paper_id': paper_id,
                    'first_author': first_author,
                    'authors': [first_author] if first_author else [],
                    'abstract': None,
                    'pdf_url': None,
                    'conference': self.name,
                    'year': self.year,
                    'source': 'dblp'
                }
                
                papers.append(paper)
                
            except Exception as e:
                self.logger.debug(f"Error parsing entry: {e}")
                continue
        
        self.logger.info(f"Extracted {len(papers)} papers from DBLP")
        return papers
    
    async def enrich_with_arxiv(self, session: aiohttp.ClientSession, papers: List[Dict], limit: Optional[int] = None) -> List[Dict]:
        """
        Enrich papers with arXiv data (abstract, PDF URL)
        """
        self.logger.info(f"Enriching papers with arXiv data...")
        
        papers_to_process = papers[:limit] if limit else papers
        enriched_count = 0
        
        for i, paper in enumerate(papers_to_process):
            if i % 10 == 0:
                self.logger.info(f"Processing paper {i}/{len(papers_to_process)} (enriched: {enriched_count})")
            
            # Search arXiv for this paper
            arxiv_data = await self.search_arxiv(session, paper['title'], paper.get('first_author', ''))
            
            if arxiv_data:
                # Update paper with arXiv data
                paper['abstract'] = arxiv_data['abstract']
                paper['pdf_url'] = arxiv_data['pdf_url']
                paper['arxiv_id'] = arxiv_data['arxiv_id']
                if arxiv_data['arxiv_authors']:
                    paper['authors'] = arxiv_data['arxiv_authors']
                paper['source'] = 'dblp+arxiv'
                enriched_count += 1
                self.logger.debug(f"✓ Found on arXiv: {paper['title'][:50]}...")
            else:
                self.logger.debug(f"✗ Not on arXiv: {paper['title'][:50]}...")
            
            # Rate limiting
            await asyncio.sleep(0.5)  # Be nice to arXiv API
        
        self.logger.info(f"Enriched {enriched_count}/{len(papers_to_process)} papers with arXiv data")
        return papers_to_process
    
    async def scrape_papers_list(self, session: aiohttp.ClientSession) -> List[Dict]:
        """Implementation of abstract method - delegates to fast parser"""
        return await self.scrape_papers_list_fast(session)
    
    async def scrape_paper_details(self, session: aiohttp.ClientSession, paper: Dict) -> Dict:
        """Implementation of abstract method - gets details from arXiv"""
        if not paper.get('abstract'):
            arxiv_data = await self.search_arxiv(session, paper['title'], paper.get('first_author', ''))
            if arxiv_data:
                paper.update(arxiv_data)
        return paper
    
    def get_pdf_url_patterns(self, paper: Dict) -> List[str]:
        """Implementation of abstract method - returns PDF URLs"""
        urls = []
        if paper.get('pdf_url'):
            urls.append(paper['pdf_url'])
        return urls
    
    async def scrape_all(self) -> List[Dict]:
        """
        Main entry point - scrape DBLP then enrich with arXiv
        """
        papers = []
        
        async with aiohttp.ClientSession() as session:
            # Step 1: Quick scrape from DBLP
            self.logger.info(f"Step 1: Getting paper list from DBLP...")
            papers = await self.scrape_papers_list_fast(session)
            self.logger.info(f"Found {len(papers)} papers from DBLP")
            
            if not papers:
                self.logger.warning("No papers found from DBLP")
                return papers
            
            # Step 2: Enrich with arXiv data
            self.logger.info(f"Step 2: Enriching with arXiv data...")
            papers = await self.enrich_with_arxiv(session, papers)
            
            # Log statistics
            arxiv_papers = [p for p in papers if p.get('pdf_url')]
            self.logger.info(f"Final statistics:")
            self.logger.info(f"  Total papers: {len(papers)}")
            self.logger.info(f"  Papers with arXiv data: {len(arxiv_papers)}")
            self.logger.info(f"  Coverage: {len(arxiv_papers)/len(papers)*100:.1f}%")
            
            return papers


# Test function
async def test_arxiv_scraper():
    """Test the DBLP + arXiv hybrid scraper"""
    import logging
    import time
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    
    scraper = AAAIScraperArxiv(2024)
    
    print(f"\nTesting {scraper.name} {scraper.year} with arXiv integration...")
    print(f"DBLP URL: {scraper.get_papers_list_url()}")
    
    start = time.time()
    
    # Test with limit
    async with aiohttp.ClientSession() as session:
        # First test just DBLP parsing
        print("\n1. Testing DBLP parsing speed...")
        dblp_start = time.time()
        papers = await scraper.scrape_papers_list_fast(session)
        dblp_time = time.time() - dblp_start
        print(f"   ✅ Parsed {len(papers)} papers in {dblp_time:.2f}s")
        
        # Then test arXiv enrichment with a small sample
        print("\n2. Testing arXiv enrichment (10 papers)...")
        arxiv_start = time.time()
        enriched = await scraper.enrich_with_arxiv(session, papers[:10])
        arxiv_time = time.time() - arxiv_start
        print(f"   ✅ Enriched in {arxiv_time:.2f}s")
    
    elapsed = time.time() - start
    
    print(f"\n✅ Total time: {elapsed:.2f} seconds")
    
    # Show results
    arxiv_papers = [p for p in enriched if p.get('pdf_url')]
    print(f"\nResults for 10 papers:")
    print(f"  Found on arXiv: {len(arxiv_papers)}/{len(enriched)}")
    
    # Show first paper with arXiv data
    for paper in enriched:
        if paper.get('pdf_url'):
            print(f"\nExample paper with arXiv data:")
            print(f"  Title: {paper['title'][:80]}...")
            print(f"  Authors: {', '.join(paper['authors'][:3]) if paper['authors'] else 'N/A'}")
            print(f"  Abstract: {paper['abstract'][:150]}..." if paper.get('abstract') else "N/A")
            print(f"  PDF: {paper['pdf_url']}")
            break
    
    return enriched


if __name__ == "__main__":
    papers = asyncio.run(test_arxiv_scraper())