#!/usr/bin/env python3
"""
Fast AAAI Conference Scraper with arXiv integration
Uses lxml for fast parsing and arXiv for content
"""
import re
import asyncio
from typing import Dict, List, Optional
import aiohttp
import sys
import os
import logging
from lxml import etree
import urllib.parse
from bs4 import BeautifulSoup

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from conferences.base.conference_base import ConferenceBase


class AAAIScraperFast(ConferenceBase):
    """Fast AAAI scraper using lxml + arXiv"""
    
    def __init__(self, year: int):
        super().__init__("AAAI", year)
        self.arxiv_base = "http://export.arxiv.org/api/query"
        
    def get_base_url(self) -> str:
        """DBLP base URL for AAAI"""
        return f"https://dblp.org/db/conf/aaai/aaai{self.year}.html"
    
    def get_papers_list_url(self) -> str:
        """DBLP URL for the conference year"""
        return self.get_base_url()
    
    async def search_arxiv(self, session: aiohttp.ClientSession, title: str, first_author: str = "") -> Optional[Dict]:
        """Search arXiv for a paper by title match"""
        # Clean title - remove special characters but keep the essence
        clean_title = re.sub(r'[^\w\s\-:]', ' ', title).strip()
        clean_title = re.sub(r'\s+', ' ', clean_title)
        
        # Try exact match first
        query = f'ti:"{clean_title}"'
        
        params = {
            'search_query': query,
            'max_results': 1,  # Just get the top match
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
                    
                    # If we got any result, check if it's a reasonable match
                    if entry:
                        entry_title_elem = entry.find('title')
                        if entry_title_elem:
                            entry_title = entry_title_elem.text.strip()
                            
                            # Simple check - if more than 50% of words match, accept it
                            orig_words = set(re.sub(r'[^\w\s]', '', title.lower()).split())
                            entry_words = set(re.sub(r'[^\w\s]', '', entry_title.lower()).split())
                            
                            if orig_words and len(orig_words & entry_words) >= len(orig_words) * 0.5:
                                # Extract metadata
                                arxiv_id = entry.find('id').text.split('/')[-1] if entry.find('id') else None
                                abstract = entry.find('summary').text.strip() if entry.find('summary') else None
                                
                                # Get PDF URL
                                pdf_link = None
                                for link in entry.find_all('link'):
                                    if link.get('title') == 'pdf':
                                        pdf_link = link.get('href')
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
            self.logger.debug(f"Error searching arXiv: {e}")
        
        return None
    
    async def fetch_page_with_timeout(self, session: aiohttp.ClientSession, url: str, timeout: int = 60) -> Optional[str]:
        """Fetch a page with custom timeout"""
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        }
        
        try:
            async with session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=timeout)) as response:
                if response.status == 200:
                    content = await response.text()
                    self.logger.info(f"Successfully fetched {len(content)} bytes")
                    return content
        except Exception as e:
            self.logger.error(f"Error fetching {url}: {e}")
        
        return None
    
    async def scrape_papers_list_lxml(self, session: aiohttp.ClientSession) -> List[Dict]:
        """
        Fast parsing using lxml directly
        """
        papers = []
        
        url = self.get_papers_list_url()
        self.logger.info(f"Fetching DBLP page: {url}")
        
        html_content = await self.fetch_page_with_timeout(session, url)
        if not html_content:
            return papers
        
        self.logger.info("Parsing with lxml (fast mode)...")
        
        try:
            # Parse HTML with lxml
            parser = etree.HTMLParser()
            tree = etree.fromstring(html_content.encode('utf-8'), parser)
            
            # Use XPath to find paper entries efficiently
            entries = tree.xpath('//li[@class="entry inproceedings"]')
            self.logger.info(f"Found {len(entries)} paper entries")
            
            for entry in entries:
                try:
                    # Extract title using XPath
                    title_elems = entry.xpath('.//span[@class="title"][@itemprop="name"]/text()')
                    if not title_elems:
                        continue
                    title = title_elems[0].strip()
                    
                    # Extract first author
                    first_author = ""
                    author_elems = entry.xpath('.//span[@itemprop="author"]//span[@itemprop="name"]/@title')
                    if author_elems:
                        first_author = author_elems[0].strip()
                    
                    # Extract all authors if available
                    authors = []
                    if author_elems:
                        authors = [a.strip() for a in author_elems]
                    
                    # Generate paper ID
                    paper_id = self.generate_paper_id(title)
                    
                    paper = {
                        'title': title,
                        'paper_id': paper_id,
                        'first_author': first_author,
                        'authors': authors,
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
                    
        except Exception as e:
            self.logger.error(f"Error parsing HTML with lxml: {e}")
            return papers
        
        self.logger.info(f"Extracted {len(papers)} papers from DBLP")
        return papers
    
    async def enrich_with_arxiv(self, session: aiohttp.ClientSession, papers: List[Dict], limit: Optional[int] = None) -> List[Dict]:
        """
        Enrich papers with arXiv data
        """
        self.logger.info(f"Enriching papers with arXiv data...")
        
        papers_to_process = papers[:limit] if limit else papers
        enriched_count = 0
        
        for i, paper in enumerate(papers_to_process):
            if i % 10 == 0:
                self.logger.info(f"Processing {i}/{len(papers_to_process)} (found {enriched_count} on arXiv)")
            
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
            
            # Rate limiting for arXiv API (3 requests per second is safe)
            await asyncio.sleep(0.2)
        
        self.logger.info(f"Enriched {enriched_count}/{len(papers_to_process)} papers with arXiv data")
        return papers_to_process
    
    # Implement required abstract methods
    async def scrape_papers_list(self, session: aiohttp.ClientSession) -> List[Dict]:
        """Implementation of abstract method"""
        return await self.scrape_papers_list_lxml(session)
    
    async def scrape_paper_details(self, session: aiohttp.ClientSession, paper: Dict) -> Dict:
        """Implementation of abstract method"""
        if not paper.get('abstract'):
            arxiv_data = await self.search_arxiv(session, paper['title'])
            if arxiv_data:
                paper.update(arxiv_data)
        return paper
    
    def get_pdf_url_patterns(self, paper: Dict) -> List[str]:
        """Implementation of abstract method"""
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
            # Step 1: Fast scrape from DBLP using lxml
            self.logger.info("Step 1: Getting paper list from DBLP...")
            papers = await self.scrape_papers_list_lxml(session)
            self.logger.info(f"Found {len(papers)} papers from DBLP")
            
            if not papers:
                self.logger.warning("No papers found from DBLP")
                return papers
            
            # Step 2: Enrich with arXiv data (limit for testing)
            self.logger.info("Step 2: Enriching with arXiv data...")
            papers = await self.enrich_with_arxiv(session, papers, limit=100)  # Process first 100 for testing
            
            # Log statistics
            arxiv_papers = [p for p in papers if p.get('pdf_url')]
            self.logger.info(f"Final statistics:")
            self.logger.info(f"  Total papers: {len(papers)}")
            self.logger.info(f"  Papers with arXiv data: {len(arxiv_papers)}")
            if len(papers) > 0:
                self.logger.info(f"  Coverage: {len(arxiv_papers)/len(papers)*100:.1f}%")
            
            return papers


# Test function
async def test_fast_scraper():
    """Test the fast AAAI scraper"""
    import logging
    import time
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    
    scraper = AAAIScraperFast(2024)
    
    print(f"\nTesting Fast AAAI {scraper.year} scraper...")
    print(f"DBLP URL: {scraper.get_papers_list_url()}")
    
    start = time.time()
    
    async with aiohttp.ClientSession() as session:
        # Test DBLP parsing speed
        print("\n1. Testing lxml parsing speed...")
        dblp_start = time.time()
        papers = await scraper.scrape_papers_list_lxml(session)
        dblp_time = time.time() - dblp_start
        print(f"   ✅ Parsed {len(papers)} papers in {dblp_time:.2f}s")
        
        if papers:
            # Test arXiv enrichment with a small sample
            print("\n2. Testing arXiv enrichment (first 10 papers)...")
            arxiv_start = time.time()
            enriched = await scraper.enrich_with_arxiv(session, papers[:10])
            arxiv_time = time.time() - arxiv_start
            print(f"   ✅ Enriched in {arxiv_time:.2f}s")
            
            # Show results
            arxiv_papers = [p for p in enriched if p.get('pdf_url')]
            print(f"\nResults:")
            print(f"  Papers on arXiv: {len(arxiv_papers)}/{len(enriched)}")
            
            # Show example
            if arxiv_papers:
                p = arxiv_papers[0]
                print(f"\nExample paper with arXiv data:")
                print(f"  Title: {p['title'][:80]}...")
                print(f"  Authors: {', '.join(p['authors'][:2]) if p.get('authors') else 'N/A'}")
                print(f"  Abstract: {p['abstract'][:150]}..." if p.get('abstract') else "N/A")
                print(f"  PDF: {p['pdf_url']}")
    
    elapsed = time.time() - start
    print(f"\n✅ Total time: {elapsed:.2f} seconds")
    
    return papers


if __name__ == "__main__":
    papers = asyncio.run(test_fast_scraper())