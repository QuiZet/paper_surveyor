#!/usr/bin/env python3
"""
Downloader Agent - Downloads PDFs based on relevance scores
"""
import asyncio
import aiohttp
import aiofiles
from typing import Dict, List, Optional
from pathlib import Path
import hashlib
from datetime import datetime
from agents.base_agent import BaseAgent

class DownloaderAgent(BaseAgent):
    """Agent responsible for downloading paper PDFs"""
    
    def __init__(self, name: str = "DownloaderAgent", config: Dict = None):
        super().__init__(name, config)
        self.max_concurrent = config.get("max_concurrent", 3) if config else 3
        self.timeout = config.get("timeout", 120) if config else 120
        self.chunk_size = config.get("chunk_size", 8192) if config else 8192
        self.max_retries = config.get("max_retries", 3) if config else 3
        
    async def execute(self, input_data: Dict) -> Dict:
        """
        Execute paper downloads based on relevance scores
        
        Args:
            input_data: Dict with keys:
                - papers: List of paper dicts with scores
                - profile: Research profile dict
                - download_threshold: Score threshold for downloading (optional)
                
        Returns:
            Dict with download results
        """
        papers = input_data["papers"]
        profile = input_data["profile"]
        threshold = input_data.get("download_threshold", 
                                  profile.get("thresholds", {}).get("auto_download", 0.7))
        
        self.logger.info(f"Starting downloads with threshold: {threshold}")
        
        # Create profile-specific download directory
        profile_id = profile["profile_id"]
        download_dir = self.papers_dir / profile_id
        download_dir.mkdir(exist_ok=True)
        
        # Organize papers by relevance
        high_relevance_dir = download_dir / "high_relevance"
        medium_relevance_dir = download_dir / "medium_relevance"
        high_relevance_dir.mkdir(exist_ok=True)
        medium_relevance_dir.mkdir(exist_ok=True)
        
        # Filter papers for download
        papers_to_download = []
        for paper in papers:
            score = paper.get("relevance_score", 0)
            if score >= threshold and paper.get("pdf_url"):
                paper["download_dir"] = (high_relevance_dir 
                                        if score >= profile["thresholds"]["high_relevance"]
                                        else medium_relevance_dir)
                papers_to_download.append(paper)
        
        self.logger.info(f"Downloading {len(papers_to_download)} of {len(papers)} papers")
        
        # Download papers concurrently with rate limiting
        semaphore = asyncio.Semaphore(self.max_concurrent)
        download_tasks = [
            self.download_paper(paper, semaphore)
            for paper in papers_to_download
        ]
        
        results = await asyncio.gather(*download_tasks, return_exceptions=True)
        
        # Process results
        downloaded = []
        failed = []
        
        for paper, result in zip(papers_to_download, results):
            if isinstance(result, Exception):
                failed.append({
                    "paper": paper,
                    "error": str(result)
                })
                self.log_error(f"Failed to download {paper['title']}: {result}")
            elif result:
                downloaded.append(result)
        
        # Save download manifest
        manifest = {
            "profile_id": profile_id,
            "download_time": datetime.now().isoformat(),
            "threshold": threshold,
            "total_papers": len(papers),
            "downloaded": len(downloaded),
            "failed": len(failed),
            "papers": downloaded,
            "failures": failed
        }
        
        self.save_results(manifest, f"download_manifest_{datetime.now():%Y%m%d_%H%M%S}.json", profile_id)
        
        self.logger.info(f"Downloaded {len(downloaded)} papers, {len(failed)} failures")
        self.update_state(processed_items=len(downloaded))
        
        return manifest
    
    async def download_paper(self, paper: Dict, semaphore: asyncio.Semaphore) -> Optional[Dict]:
        """
        Download a single paper PDF
        
        Args:
            paper: Paper metadata dict
            semaphore: Semaphore for concurrency control
            
        Returns:
            Paper dict with download info, or None if failed
        """
        async with semaphore:
            pdf_url = paper.get("pdf_url")
            if not pdf_url:
                return None
            
            # Use URL patterns from conference scraper if available
            urls_to_try = paper.get('pdf_url_patterns', [])
            
            # Fallback to original URL patterns if not provided
            if not urls_to_try:
                urls_to_try = []
                
                # Original URL
                urls_to_try.append(pdf_url)
                
                # Fix relative path issues (../pdfs/ -> /pdfs/)
                if "../pdfs/" in pdf_url:
                    fixed_url = pdf_url.replace("../pdfs/", "/pdfs/")
                    # Try with proper base URL
                    if "ifaamas.org" in pdf_url:
                        base = "https://www.ifaamas.org/Proceedings/aamas2025"
                        pdf_name = fixed_url.split("/")[-1]
                        urls_to_try.extend([
                            f"{base}/pdfs/{pdf_name}",
                            f"{base}/{pdf_name}",
                            f"https://www.ifaamas.org/Proceedings/aamas2025/pdfs/{pdf_name}",
                            f"https://dl.acm.org/doi/pdf/10.5555/{pdf_name}",  # Try ACM DL
                        ])
                
                # Extract paper ID for alternative URL patterns
                if "p" in pdf_url:
                    import re
                    paper_id_match = re.search(r'p(\d+)', pdf_url)
                    if paper_id_match:
                        paper_num = paper_id_match.group(1)
                        urls_to_try.extend([
                            f"https://www.ifaamas.org/Proceedings/aamas2025/pdfs/p{paper_num}.pdf",
                            f"https://www.ifaamas.org/Proceedings/aamas2025/papers/p{paper_num}.pdf",
                            f"https://www.ifaamas.org/Proceedings/aamas25/pdfs/p{paper_num}.pdf",
                        ])
                
            # Generate filename from paper title
            safe_title = self.sanitize_filename(paper.get("title", "untitled"))
            paper_id = paper.get("paper_id", hashlib.md5(safe_title.encode()).hexdigest()[:8])
            filename = f"{paper_id}_{safe_title[:50]}.pdf"
            filepath = paper["download_dir"] / filename
            
            # Skip if already downloaded
            if filepath.exists():
                self.logger.debug(f"Skipping {filename} - already exists")
                paper["local_path"] = str(filepath)
                paper["file_size"] = filepath.stat().st_size
                paper["download_status"] = "skipped"
                return paper
            
            # Try each URL pattern
            for url in urls_to_try:
                for attempt in range(2):  # Quick retry for each URL
                    try:
                        async with aiohttp.ClientSession() as session:
                            headers = {
                                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                            }
                            async with session.get(url, timeout=self.timeout, headers=headers) as response:
                                if response.status == 200:
                                    content = await response.read()
                                    
                                    # Verify it's a PDF
                                    if not content.startswith(b'%PDF'):
                                        self.logger.debug(f"Not a PDF: {url}")
                                        continue
                                    
                                    # Save file
                                    async with aiofiles.open(filepath, 'wb') as f:
                                        await f.write(content)
                                    
                                    paper["local_path"] = str(filepath)
                                    paper["file_size"] = len(content)
                                    paper["download_status"] = "success"
                                    paper["downloaded_at"] = datetime.now().isoformat()
                                    paper["successful_url"] = url
                                    
                                    self.logger.info(f"Downloaded: {filename} from {url}")
                                    return paper
                                    
                                elif response.status == 404:
                                    self.logger.debug(f"404 for {url}")
                                    break  # No point retrying 404
                                else:
                                    self.logger.debug(f"HTTP {response.status} for {url}")
                                    
                    except asyncio.TimeoutError:
                        self.logger.debug(f"Timeout for {url}")
                    except Exception as e:
                        self.logger.debug(f"Error with {url}: {e}")
                    
                    # Small delay before retry
                    if attempt == 0:
                        await asyncio.sleep(0.5)
            
            paper["download_status"] = "failed"
            return None
    
    def sanitize_filename(self, filename: str) -> str:
        """
        Sanitize filename for safe filesystem storage
        
        Args:
            filename: Original filename
            
        Returns:
            Sanitized filename
        """
        # Remove or replace invalid characters
        invalid_chars = '<>:"/\\|?*'
        for char in invalid_chars:
            filename = filename.replace(char, '_')
        
        # Remove control characters and normalize whitespace
        filename = ' '.join(filename.split())
        
        # Limit length
        max_length = 100
        if len(filename) > max_length:
            filename = filename[:max_length]
            
        return filename.strip() or "untitled"