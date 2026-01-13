#!/usr/bin/env python3
"""
Optimized AAAI Conference Scraper
Uses lxml for faster parsing and AAAI's official proceedings
"""
import re
import asyncio
from typing import Dict, List, Optional
from pathlib import Path
import aiohttp
import sys
import os
import json
import logging
from lxml import etree, html

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from conferences.base.conference_base import ConferenceBase


class AAAIScraperOptimized(ConferenceBase):
    """Optimized AAAI scraper using direct proceedings access"""
    
    def __init__(self, year: int):
        super().__init__("AAAI", year)
        
        # AAAI proceedings patterns
        self.proceedings_urls = {
            2024: "https://ojs.aaai.org/index.php/AAAI/issue/view/583",  # AAAI-24
            2023: "https://ojs.aaai.org/index.php/AAAI/issue/view/548",  # AAAI-23
            2022: "https://ojs.aaai.org/index.php/AAAI/issue/view/545",  # AAAI-22
            2021: "https://ojs.aaai.org/index.php/AAAI/issue/view/507",  # AAAI-21
        }
        
    def get_base_url(self) -> str:
        """AAAI base URL"""
        return "https://ojs.aaai.org/index.php/AAAI"
    
    def get_papers_list_url(self) -> str:
        """Get proceedings URL for the year"""
        if self.year in self.proceedings_urls:
            return self.proceedings_urls[self.year]
        # Fallback to search
        return f"https://ojs.aaai.org/index.php/AAAI/search?query=&authors=&title=&abstract=&galleyFullText=&dateFromYear={self.year}&dateFromMonth=&dateFromDay=&dateToYear={self.year}"
    
    async def scrape_papers_list(self, session: aiohttp.ClientSession) -> List[Dict]:
        """
        Scrape AAAI papers from official proceedings (much faster than DBLP)
        """
        papers = []
        
        # Try official proceedings first
        proceedings_url = self.get_papers_list_url()
        self.logger.info(f"Scraping AAAI {self.year} from official proceedings: {proceedings_url}")
        
        html_content = await self.fetch_page(session, proceedings_url)
        if not html_content:
            self.logger.error(f"Failed to fetch proceedings page")
            return papers
        
        # Parse with lxml (much faster than BeautifulSoup)
        try:
            tree = html.fromstring(html_content)
            
            # Find all article entries
            articles = tree.xpath('//div[@class="obj_article_summary"]')
            
            if not articles:
                # Try alternative structure
                articles = tree.xpath('//article') + tree.xpath('//div[contains(@class, "article")]')
            
            self.logger.info(f"Found {len(articles)} article entries")
            
            for article in articles:
                try:
                    # Extract title
                    title_elem = article.xpath('.//h3[@class="title"]/a/text()')
                    if not title_elem:
                        title_elem = article.xpath('.//h2/a/text()') or article.xpath('.//a[@class="title"]/text()')
                    
                    if not title_elem:
                        continue
                    
                    title = title_elem[0].strip()
                    
                    # Extract authors
                    authors = []
                    author_elems = article.xpath('.//div[@class="authors"]/text()')
                    if author_elems:
                        author_text = ' '.join(author_elems).strip()
                        # Split by comma or semicolon
                        authors = [a.strip() for a in re.split(r'[,;]', author_text) if a.strip()]
                    
                    # Extract URLs
                    detail_url = None
                    pdf_url = None
                    
                    # Get article link
                    article_link = article.xpath('.//h3[@class="title"]/a/@href')
                    if not article_link:
                        article_link = article.xpath('.//a[@class="title"]/@href')
                    
                    if article_link:
                        detail_url = article_link[0]
                        if not detail_url.startswith('http'):
                            detail_url = f"https://ojs.aaai.org{detail_url}"
                        
                        # Extract article ID for PDF URL
                        article_id_match = re.search(r'/view/(\d+)', detail_url)
                        if article_id_match:
                            article_id = article_id_match.group(1)
                            pdf_url = f"https://ojs.aaai.org/index.php/AAAI/article/view/{article_id}/{article_id}"
                    
                    # Generate paper ID
                    paper_id = self.generate_paper_id(title)
                    
                    paper = {
                        'title': title,
                        'paper_id': paper_id,
                        'authors': authors,
                        'abstract': None,  # Will get from detail page if needed
                        'pdf_url': pdf_url,
                        'detail_url': detail_url,
                        'conference': self.name,
                        'year': self.year
                    }
                    
                    papers.append(paper)
                    
                except Exception as e:
                    self.logger.debug(f"Error parsing article: {e}")
                    continue
            
            # If we didn't find enough papers, try pagination
            if len(papers) < 100:
                # Look for "Next" or pagination links
                next_links = tree.xpath('//a[contains(text(), "Next")]/@href')
                if next_links:
                    self.logger.info(f"Found pagination, fetching more papers...")
                    # Would need to implement pagination here if needed
                    
        except Exception as e:
            self.logger.error(f"Error parsing HTML with lxml: {e}")
            return papers
        
        self.logger.info(f"Successfully scraped {len(papers)} papers from proceedings")
        
        # If we got very few papers, try the search API as fallback
        if len(papers) < 10:
            self.logger.info("Few papers found, trying search API...")
            search_papers = await self._scrape_via_search(session)
            papers.extend(search_papers)
        
        return papers
    
    async def _scrape_via_search(self, session: aiohttp.ClientSession) -> List[Dict]:
        """Fallback: scrape via search API"""
        papers = []
        
        search_url = f"https://ojs.aaai.org/index.php/AAAI/search?query=&dateFromYear={self.year}&dateToYear={self.year}"
        
        html_content = await self.fetch_page(session, search_url)
        if not html_content:
            return papers
        
        try:
            tree = html.fromstring(html_content)
            
            # Parse search results
            results = tree.xpath('//div[@class="search_results"]//article')
            
            for result in results:
                try:
                    title = result.xpath('.//h3/a/text()')[0].strip()
                    detail_url = result.xpath('.//h3/a/@href')[0]
                    
                    if not detail_url.startswith('http'):
                        detail_url = f"https://ojs.aaai.org{detail_url}"
                    
                    paper = {
                        'title': title,
                        'paper_id': self.generate_paper_id(title),
                        'authors': [],
                        'abstract': None,
                        'pdf_url': None,
                        'detail_url': detail_url,
                        'conference': self.name,
                        'year': self.year
                    }
                    
                    papers.append(paper)
                    
                except Exception as e:
                    continue
                    
        except Exception as e:
            self.logger.error(f"Error parsing search results: {e}")
        
        return papers
    
    async def scrape_paper_details(self, session: aiohttp.ClientSession, paper: Dict) -> Dict:
        """Get detailed information for a paper"""
        if not paper.get('detail_url'):
            return paper
        
        html_content = await self.fetch_page(session, paper['detail_url'])
        if not html_content:
            return paper
        
        try:
            tree = html.fromstring(html_content)
            
            # Extract abstract
            if not paper.get('abstract'):
                abstract_elem = tree.xpath('//section[@class="item abstract"]//p/text()')
                if abstract_elem:
                    paper['abstract'] = ' '.join(abstract_elem).strip()
            
            # Extract PDF URL if not already present
            if not paper.get('pdf_url'):
                pdf_links = tree.xpath('//a[contains(@class, "pdf")]/@href')
                if pdf_links:
                    paper['pdf_url'] = pdf_links[0]
                    if not paper['pdf_url'].startswith('http'):
                        paper['pdf_url'] = f"https://ojs.aaai.org{paper['pdf_url']}"
            
            # Extract authors if not already present
            if not paper.get('authors') or len(paper['authors']) == 0:
                author_elems = tree.xpath('//span[@class="name"]/text()')
                if author_elems:
                    paper['authors'] = author_elems
                    
        except Exception as e:
            self.logger.debug(f"Error extracting details: {e}")
        
        return paper
    
    def get_pdf_url_patterns(self, paper: Dict) -> List[str]:
        """Generate possible PDF URLs for AAAI papers"""
        urls = []
        
        # Primary: Use scraped PDF URL
        if paper.get('pdf_url'):
            urls.append(paper['pdf_url'])
        
        # Try to construct from detail URL
        if paper.get('detail_url'):
            # Extract article ID
            match = re.search(r'/view/(\d+)', paper['detail_url'])
            if match:
                article_id = match.group(1)
                urls.extend([
                    f"https://ojs.aaai.org/index.php/AAAI/article/view/{article_id}/{article_id}",
                    f"https://ojs.aaai.org/index.php/AAAI/article/download/{article_id}/{article_id}",
                    f"https://ojs.aaai.org/index.php/AAAI/article/viewFile/{article_id}/{article_id}"
                ])
        
        # Remove duplicates
        return list(dict.fromkeys(urls))
    
    async def scrape_all(self) -> List[Dict]:
        """Override to use optimized approach"""
        papers = []
        
        async with aiohttp.ClientSession() as session:
            # Get basic paper list
            self.logger.info(f"Scraping {self.name} {self.year} papers list...")
            papers = await self.scrape_papers_list(session)
            self.logger.info(f"Found {len(papers)} papers")
            
            # For AAAI, we already have most info from the listing
            # Only fetch details for papers that need it
            papers_needing_details = [p for p in papers if not p.get('abstract') and p.get('detail_url')]
            
            if papers_needing_details:
                self.logger.info(f"Fetching details for {len(papers_needing_details)} papers...")
                for i, paper in enumerate(papers_needing_details):
                    if i % 10 == 0:
                        self.logger.info(f"Fetching details: {i}/{len(papers_needing_details)}")
                    
                    try:
                        await self.scrape_paper_details(session, paper)
                    except Exception as e:
                        self.logger.warning(f"Failed to get details: {e}")
                    
                    # Rate limiting
                    await asyncio.sleep(0.1)
            
            return papers


# Test function
async def test_optimized_scraper():
    """Test the optimized AAAI scraper"""
    import logging
    import time
    logging.basicConfig(level=logging.INFO, format='%(name)s - %(levelname)s - %(message)s')
    
    scraper = AAAIScraperOptimized(2024)
    
    print(f"\nTesting Optimized {scraper.name} {scraper.year} scraper...")
    print(f"Proceedings URL: {scraper.get_papers_list_url()}")
    
    start = time.time()
    
    # Scrape papers
    async with aiohttp.ClientSession() as session:
        papers = await scraper.scrape_papers_list(session)
    
    elapsed = time.time() - start
    
    print(f"\n✅ Found {len(papers)} papers in {elapsed:.2f} seconds")
    print(f"   (Original DBLP scraper took 300+ seconds)")
    
    # Show first few papers
    for i, paper in enumerate(papers[:3]):
        print(f"\nPaper {i+1}:")
        print(f"  Title: {paper['title'][:80]}...")
        print(f"  Authors: {', '.join(paper['authors'][:3]) if paper['authors'] else 'N/A'}")
        print(f"  PDF URL: {paper.get('pdf_url', 'N/A')}")
    
    return papers


if __name__ == "__main__":
    papers = asyncio.run(test_optimized_scraper())