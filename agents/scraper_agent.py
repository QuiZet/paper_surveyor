#!/usr/bin/env python3
"""
Scraper Agent - Fetches paper metadata from conference websites
"""
import asyncio
import aiohttp
from bs4 import BeautifulSoup
import json
import re
from typing import Dict, List, Optional
from pathlib import Path
from datetime import datetime
import time
from agents.base_agent import BaseAgent

class ScraperAgent(BaseAgent):
    """Agent responsible for scraping paper metadata from conference websites"""
    
    def __init__(self, name: str = "ScraperAgent", config: Dict = None):
        super().__init__(name, config)
        self.rate_limit_delay = config.get("rate_limit_delay", 1.0) if config else 1.0
        self.max_retries = config.get("max_retries", 3) if config else 3
        self.timeout = config.get("timeout", 30) if config else 30
        
    async def execute(self, input_data: Dict) -> List[Dict]:
        """
        Execute scraping for a conference
        
        Args:
            input_data: Dict with keys:
                - conference: Conference name
                - year: Conference year
                - profile_id: Research profile ID (optional)
                
        Returns:
            List of paper metadata dictionaries
        """
        conference = input_data["conference"]
        year = input_data["year"]
        profile_id = input_data.get("profile_id")
        
        self.logger.info(f"Starting scrape for {conference} {year}")
        
        # Get conference configuration
        conf_config = self.get_conference_config(conference)
        year_config = None
        for y in conf_config.get("years", []):
            if y["year"] == year:
                year_config = y
                break
                
        if not year_config:
            raise ValueError(f"No configuration for {conference} {year}")
            
        # Get scraping configuration
        format_type = year_config["format"]
        scrape_config = self.get_scraping_config(format_type)
        
        # Scrape the conference
        papers = await self.scrape_conference(
            url=year_config["paper_list_url"],
            base_url=year_config["base_url"],
            scrape_config=scrape_config,
            conference=conference,
            year=year
        )
        
        self.logger.info(f"Scraped {len(papers)} papers from {conference} {year}")
        
        # Save raw scraped data
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{conference}_{year}_raw_{timestamp}.json"
        
        if profile_id:
            self.save_results(papers, filename, profile_id)
        else:
            self.save_results(papers, filename)
            
        self.update_state(processed_items=len(papers))
        
        return papers
    
    async def scrape_conference(self, url: str, base_url: str, 
                               scrape_config: Dict, conference: str, 
                               year: int) -> List[Dict]:
        """
        Scrape papers from a conference URL
        
        Args:
            url: URL to scrape
            base_url: Base URL for constructing absolute URLs
            scrape_config: Scraping configuration
            conference: Conference name
            year: Conference year
            
        Returns:
            List of paper metadata
        """
        papers = []
        
        # Special handling for AAMAS
        if scrape_config.get("format") == "aamas" or conference == "AAMAS":
            papers = await self.scrape_aamas(url, base_url, year)
        else:
            # Generic scraping based on config
            papers = await self.scrape_generic(url, base_url, scrape_config)
            
        # Add conference metadata to each paper
        for paper in papers:
            paper["conference"] = conference
            paper["year"] = year
            paper["scraped_at"] = datetime.now().isoformat()
            
        return papers
    
    async def scrape_aamas(self, url: str, base_url: str, year: int) -> List[Dict]:
        """
        Special scraper for AAMAS format
        
        Args:
            url: AAMAS proceedings URL
            base_url: Base URL
            year: Conference year
            
        Returns:
            List of paper metadata
        """
        papers = []
        
        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(url, timeout=self.timeout) as response:
                    if response.status != 200:
                        self.log_error(f"Failed to fetch {url}: Status {response.status}")
                        return papers
                        
                    html = await response.text()
                    soup = BeautifulSoup(html, 'html.parser')
                    
                    # AAMAS specific parsing
                    # Look for paper entries - typically in <p> or <div> tags with links
                    paper_entries = soup.find_all(['p', 'div'])
                    
                    for entry in paper_entries:
                        # Find paper link
                        link = entry.find('a', href=True)
                        if not link or not link.get('href', '').endswith('.pdf'):
                            continue
                            
                        # Extract paper info
                        paper = {
                            "title": link.get_text(strip=True),
                            "pdf_url": self.make_absolute_url(link['href'], base_url),
                            "authors": [],  # Will be extracted from text
                            "abstract": None,  # Not available in listing
                            "paper_id": self.generate_paper_id(link.get_text(strip=True))
                        }
                        
                        # Try to extract authors (usually in italics after title)
                        authors_elem = entry.find('i')
                        if authors_elem:
                            authors_text = authors_elem.get_text(strip=True)
                            # Split by common delimiters
                            paper["authors"] = [a.strip() for a in re.split(r'[,;]', authors_text)]
                        
                        if paper["title"]:  # Only add if we have a title
                            papers.append(paper)
                            
                        # Rate limiting
                        await asyncio.sleep(0.1)
                        
            except Exception as e:
                self.log_error(f"Error scraping AAMAS: {str(e)}")
                
        return papers
    
    async def scrape_generic(self, url: str, base_url: str, 
                            scrape_config: Dict) -> List[Dict]:
        """
        Generic scraper based on configuration
        
        Args:
            url: URL to scrape
            base_url: Base URL
            scrape_config: Scraping configuration
            
        Returns:
            List of paper metadata
        """
        papers = []
        
        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(url, timeout=self.timeout) as response:
                    if response.status != 200:
                        self.log_error(f"Failed to fetch {url}: Status {response.status}")
                        return papers
                        
                    html = await response.text()
                    soup = BeautifulSoup(html, 'html.parser')
                    
                    # Find paper links using configured selector
                    paper_selector = scrape_config.get("paper_link_selector", "a")
                    paper_links = soup.select(paper_selector)
                    
                    for link in paper_links:
                        paper = {
                            "title": link.get_text(strip=True),
                            "url": self.make_absolute_url(link.get('href', ''), base_url),
                            "authors": [],
                            "abstract": None,
                            "paper_id": self.generate_paper_id(link.get_text(strip=True))
                        }
                        
                        # Try to find PDF link
                        pdf_pattern = scrape_config.get("pdf_link_pattern", ".pdf")
                        if pdf_pattern in paper["url"]:
                            paper["pdf_url"] = paper["url"]
                            
                        papers.append(paper)
                        
                        # Rate limiting
                        await asyncio.sleep(0.1)
                        
            except Exception as e:
                self.log_error(f"Error in generic scraping: {str(e)}")
                
        return papers
    
    def make_absolute_url(self, url: str, base_url: str) -> str:
        """Convert relative URL to absolute"""
        if url.startswith('http'):
            return url
        elif url.startswith('/'):
            # Extract domain from base_url
            from urllib.parse import urlparse
            parsed = urlparse(base_url)
            return f"{parsed.scheme}://{parsed.netloc}{url}"
        else:
            # Relative to base_url
            if base_url.endswith('/'):
                return base_url + url
            else:
                return base_url + '/' + url
    
    def generate_paper_id(self, title: str) -> str:
        """Generate a unique paper ID from title"""
        # Remove special characters and spaces
        clean_title = re.sub(r'[^a-zA-Z0-9\s]', '', title)
        # Take first few words
        words = clean_title.lower().split()[:5]
        return '_'.join(words)
    
    async def fetch_paper_details(self, paper_url: str) -> Dict:
        """
        Fetch additional paper details (abstract, full author list)
        
        Args:
            paper_url: URL of the paper page
            
        Returns:
            Paper details dictionary
        """
        details = {"abstract": None, "authors": []}
        
        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(paper_url, timeout=self.timeout) as response:
                    if response.status == 200:
                        html = await response.text()
                        soup = BeautifulSoup(html, 'html.parser')
                        
                        # Try common abstract selectors
                        abstract_selectors = [
                            'div.abstract', 
                            'p.abstract',
                            'section.abstract',
                            'div[id*="abstract"]'
                        ]
                        
                        for selector in abstract_selectors:
                            abstract = soup.select_one(selector)
                            if abstract:
                                details["abstract"] = abstract.get_text(strip=True)
                                break
                                
            except Exception as e:
                self.logger.debug(f"Could not fetch details from {paper_url}: {e}")
                
        return details