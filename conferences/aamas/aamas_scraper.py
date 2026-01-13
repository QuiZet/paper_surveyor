#!/usr/bin/env python3
"""
AAMAS Conference Scraper
Handles the specific quirks of AAMAS proceedings website
"""
import re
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


class AAMASScraper(ConferenceBase):
    """AAMAS-specific scraper implementation"""
    
    def __init__(self, year: int):
        super().__init__("AAMAS", year)
        
    def get_base_url(self) -> str:
        """AAMAS uses ifaamas.org"""
        return f"https://www.ifaamas.org/Proceedings/aamas{self.year}/"
    
    def get_papers_list_url(self) -> str:
        """AAMAS main proceedings page"""
        return f"https://www.ifaamas.org/Proceedings/aamas{self.year}/forms/contents.htm"
    
    async def scrape_papers_list(self, session: aiohttp.ClientSession) -> List[Dict]:
        """
        Scrape AAMAS papers listing
        AAMAS format: Simple HTML table with paper titles and PDF links
        """
        papers = []
        url = self.get_papers_list_url()
        
        html = await self.fetch_page(session, url)
        if not html:
            return papers
        
        soup = BeautifulSoup(html, 'html.parser')
        
        # AAMAS uses a simple format: <a href="../pdfs/pXXX.pdf">Title</a>
        # followed by <i>Authors</i>
        for link in soup.find_all('a', href=True):
            href = link['href']
            
            # Filter for paper PDFs (not organization/welcome PDFs)
            if 'pdf' in href and re.search(r'p\d+\.pdf', href):
                title = link.get_text(strip=True)
                
                # Skip administrative content
                skip_keywords = ['welcome', 'chair', 'committee', 'sponsor', 'award', 
                               'reviewer', 'organization', 'copyright']
                if any(skip in title.lower() for skip in skip_keywords):
                    continue
                
                # Skip very short titles (likely not real papers)
                if len(title) < 20:
                    continue
                
                paper = {
                    'title': title,
                    'paper_id': self.generate_paper_id(title),
                    'pdf_url': href,
                    'authors': [],
                    'abstract': None,
                    'detail_url': None,  # AAMAS doesn't have detail pages
                    'conference': self.name,
                    'year': self.year
                }
                
                # Try to extract authors (usually in <i> tag after the link)
                next_sibling = link.find_next_sibling()
                if next_sibling and next_sibling.name == 'i':
                    authors_text = next_sibling.get_text(strip=True)
                    # Split by common delimiters
                    paper['authors'] = [a.strip() for a in re.split(r'[,;]', authors_text) if a.strip()]
                elif link.parent:
                    # Sometimes authors are in italic within the same parent
                    authors_elem = link.parent.find('i')
                    if authors_elem:
                        authors_text = authors_elem.get_text(strip=True)
                        paper['authors'] = [a.strip() for a in re.split(r'[,;]', authors_text) if a.strip()]
                
                papers.append(paper)
        
        return papers
    
    async def scrape_paper_details(self, session: aiohttp.ClientSession, paper: Dict) -> Dict:
        """
        AAMAS doesn't have separate detail pages
        We would need to download and parse PDFs for abstracts
        For now, return paper as-is
        """
        # In a real implementation, you might:
        # 1. Download the PDF
        # 2. Extract first page
        # 3. Parse abstract from PDF
        return paper
    
    def get_pdf_url_patterns(self, paper: Dict) -> List[str]:
        """
        Generate possible PDF URLs for AAMAS papers
        """
        urls = []
        original_url = paper.get('pdf_url', '')
        
        if not original_url:
            return urls
        
        # Extract paper ID from URL
        paper_id_match = re.search(r'p(\d+)\.pdf', original_url)
        if paper_id_match:
            paper_num = paper_id_match.group(1)
            
            # Try various URL patterns
            base_urls = [
                f"https://www.ifaamas.org/Proceedings/aamas{self.year}/",
                f"https://www.ifaamas.org/Proceedings/aamas{self.year % 100}/",  # Try 2-digit year
                "https://dl.acm.org/doi/pdf/10.5555/",  # ACM Digital Library
            ]
            
            for base in base_urls:
                urls.extend([
                    f"{base}pdfs/p{paper_num}.pdf",
                    f"{base}papers/p{paper_num}.pdf",
                    f"{base}p{paper_num}.pdf",
                ])
            
            # Special handling for ACM
            urls.append(f"https://dl.acm.org/doi/pdf/10.5555/3635637.363{5637 + int(paper_num)}")
        
        # Fix relative URLs in original
        if "../" in original_url:
            fixed = original_url.replace("../", "")
            urls.append(f"https://www.ifaamas.org/Proceedings/aamas{self.year}/{fixed}")
            urls.append(f"https://www.ifaamas.org/Proceedings/{fixed}")
        
        # Add original URL as fallback
        if original_url.startswith("http"):
            urls.append(original_url)
        else:
            urls.append(f"https://www.ifaamas.org/Proceedings/aamas{self.year}/{original_url}")
        
        # Remove duplicates while preserving order
        seen = set()
        unique_urls = []
        for url in urls:
            if url not in seen:
                seen.add(url)
                unique_urls.append(url)
        
        return unique_urls


# Test function
async def test_aamas_scraper():
    """Test AAMAS scraper"""
    scraper = AAMASScraper(2025)
    
    print(f"Testing {scraper.name} {scraper.year} scraper...")
    print(f"Base URL: {scraper.get_base_url()}")
    print(f"Papers list URL: {scraper.get_papers_list_url()}")
    
    # Scrape papers
    papers = await scraper.scrape_all()
    
    print(f"\nFound {len(papers)} papers")
    
    # Show first few papers
    for i, paper in enumerate(papers[:5]):
        print(f"\nPaper {i+1}:")
        print(f"  Title: {paper['title']}")
        print(f"  Authors: {', '.join(paper['authors'][:3]) if paper['authors'] else 'N/A'}")
        print(f"  PDF URL: {paper.get('pdf_url', 'N/A')}")
        
        # Show URL patterns
        url_patterns = scraper.get_pdf_url_patterns(paper)
        print(f"  URL patterns to try ({len(url_patterns)}):")
        for url in url_patterns[:3]:
            print(f"    - {url}")
    
    return papers


if __name__ == "__main__":
    # Test the scraper
    papers = asyncio.run(test_aamas_scraper())