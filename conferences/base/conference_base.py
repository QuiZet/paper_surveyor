#!/usr/bin/env python3
"""
Base Conference Class
Defines the interface and common functionality for all conference scrapers
"""
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Tuple
from pathlib import Path
import asyncio
import aiohttp
from bs4 import BeautifulSoup
import hashlib
import logging
from datetime import datetime


class ConferenceBase(ABC):
    """Base class for conference-specific implementations"""
    
    def __init__(self, name: str, year: int):
        """
        Initialize conference
        
        Args:
            name: Conference name (e.g., 'AAMAS', 'NeurIPS')
            year: Conference year
        """
        self.name = name
        self.year = year
        self.logger = logging.getLogger(f"Conference.{name}{year}")
        
    @abstractmethod
    def get_base_url(self) -> str:
        """Get the base URL for this conference/year"""
        pass
    
    @abstractmethod
    def get_papers_list_url(self) -> str:
        """Get URL for the main papers listing"""
        pass
    
    @abstractmethod
    async def scrape_papers_list(self, session: aiohttp.ClientSession) -> List[Dict]:
        """
        Scrape the main papers listing
        
        Returns:
            List of paper metadata dicts with at minimum:
            - title: str
            - paper_id: str
            - authors: List[str] (can be empty)
            - pdf_url: str (can be None)
            - abstract: str (can be None)
            - detail_url: str (URL to paper detail page if exists)
        """
        pass
    
    @abstractmethod
    async def scrape_paper_details(self, session: aiohttp.ClientSession, paper: Dict) -> Dict:
        """
        Scrape detailed information for a single paper
        
        Args:
            session: aiohttp session
            paper: Basic paper metadata
            
        Returns:
            Updated paper dict with additional details (abstract, etc.)
        """
        pass
    
    @abstractmethod
    def get_pdf_url_patterns(self, paper: Dict) -> List[str]:
        """
        Generate possible PDF URL patterns for a paper
        
        Args:
            paper: Paper metadata
            
        Returns:
            List of URLs to try for downloading the PDF
        """
        pass
    
    async def scrape_all(self) -> List[Dict]:
        """
        Main entry point - scrape all papers with details
        
        Returns:
            Complete list of paper metadata
        """
        papers = []
        
        async with aiohttp.ClientSession() as session:
            # Get basic paper list
            self.logger.info(f"Scraping {self.name} {self.year} papers list...")
            papers = await self.scrape_papers_list(session)
            self.logger.info(f"Found {len(papers)} papers")
            
            # Get details for each paper if detail URLs exist
            papers_with_details = []
            for i, paper in enumerate(papers):
                if i % 10 == 0:
                    self.logger.info(f"Fetching details: {i}/{len(papers)}")
                
                if paper.get('detail_url'):
                    try:
                        updated_paper = await self.scrape_paper_details(session, paper)
                        papers_with_details.append(updated_paper)
                    except Exception as e:
                        self.logger.warning(f"Failed to get details for {paper.get('title', 'Unknown')}: {e}")
                        papers_with_details.append(paper)
                else:
                    papers_with_details.append(paper)
                
                # Rate limiting
                await asyncio.sleep(0.1)
            
            return papers_with_details
    
    def generate_paper_id(self, title: str) -> str:
        """Generate unique ID for paper"""
        return hashlib.md5(title.encode()).hexdigest()[:8]
    
    async def fetch_page(self, session: aiohttp.ClientSession, url: str) -> Optional[str]:
        """
        Fetch a page with proper error handling
        
        Args:
            session: aiohttp session
            url: URL to fetch
            
        Returns:
            HTML content or None
        """
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            async with session.get(url, headers=headers, timeout=30) as response:
                if response.status == 200:
                    return await response.text()
                else:
                    self.logger.warning(f"HTTP {response.status} for {url}")
                    return None
        except Exception as e:
            self.logger.error(f"Error fetching {url}: {e}")
            return None
    
    def extract_abstract_from_html(self, html: str, soup: BeautifulSoup) -> Optional[str]:
        """
        Try common patterns to extract abstract from HTML
        
        Args:
            html: Raw HTML
            soup: BeautifulSoup parsed HTML
            
        Returns:
            Abstract text or None
        """
        # Try common abstract patterns
        abstract_patterns = [
            {'name': 'div', 'class': 'abstract'},
            {'name': 'div', 'id': 'abstract'},
            {'name': 'section', 'class': 'abstract'},
            {'name': 'p', 'class': 'abstract'},
            {'name': 'blockquote'},  # Sometimes abstracts are in blockquotes
        ]
        
        for pattern in abstract_patterns:
            element = soup.find(**pattern)
            if element:
                return element.get_text(strip=True)
        
        # Try looking for "Abstract" heading
        for heading in soup.find_all(['h2', 'h3', 'h4']):
            if 'abstract' in heading.get_text().lower():
                # Get next sibling which might be the abstract
                next_elem = heading.find_next_sibling()
                if next_elem:
                    return next_elem.get_text(strip=True)
        
        return None