#!/usr/bin/env python3
"""
Analyzer Agent - Analyzes papers using OpenRouter API
"""
import asyncio
import aiohttp
import os
from typing import Dict, List, Optional, Any
from datetime import datetime
import json
import re
from pathlib import Path
from dotenv import load_dotenv
from agents.base_agent import BaseAgent

# Load environment variables
load_dotenv()

class AnalyzerAgent(BaseAgent):
    """Agent responsible for analyzing papers using AI"""
    
    def __init__(self, name: str = "AnalyzerAgent", config: Dict = None):
        super().__init__(name, config)
        
        # OpenRouter configuration
        self.api_key = os.getenv("OPENROUTER_API_KEY")
        if not self.api_key:
            self.logger.warning("OPENROUTER_API_KEY not found in environment")
            
        self.api_url = "https://openrouter.ai/api/v1/chat/completions"
        self.model = config.get("model", "google/gemini-2.5-flash") if config else "google/gemini-2.5-flash"
        self.max_tokens = config.get("max_tokens", 1000) if config else 1000
        self.temperature = config.get("temperature", 0.3) if config else 0.3
        self.batch_size = config.get("batch_size", 5) if config else 5
        
    async def execute(self, input_data: Dict) -> List[Dict]:
        """
        Execute paper analysis
        
        Args:
            input_data: Dict with keys:
                - papers: List of paper dicts
                - profile: Research profile dict
                - analyze_abstracts_only: Bool (optional)
                
        Returns:
            List of analyzed papers with scores and insights
        """
        papers = input_data["papers"]
        profile = input_data["profile"]
        abstracts_only = input_data.get("analyze_abstracts_only", True)
        
        self.logger.info(f"Starting analysis of {len(papers)} papers")
        
        # Prepare analysis prompts from profile
        analysis_prompts = profile.get("analysis_prompts", {})
        
        # Process papers sequentially with progress tracking
        analyzed_papers = []
        total_papers = len(papers)
        
        for i, paper in enumerate(papers):
            # Progress update every 10 papers
            if i % 10 == 0:
                self.logger.info(f"Processing paper {i+1}/{total_papers} ({i*100//total_papers}%)")
            
            try:
                # Analyze single paper
                result = await self.analyze_paper(paper, profile, analysis_prompts, abstracts_only)
                paper.update(result)
                
                # Add small delay to respect rate limits
                if self.api_key:  # Only delay if using API
                    await asyncio.sleep(0.1)  # 10 papers per second max for Gemini
                    
            except Exception as e:
                self.log_error(f"Failed to analyze {paper.get('title', 'Unknown')}: {e}")
                paper["analysis"] = {"error": str(e)}
                paper["relevance_score"] = 0
            
            analyzed_papers.append(paper)
            
            # No limit - analyze all papers with API (you have $100k+ credits)
            # Removed the 100 paper limit since API credits are not a concern
        
        # Save analysis results
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.save_results(
            analyzed_papers,
            f"analyzed_papers_{timestamp}.json",
            profile["profile_id"]
        )
        
        self.logger.info(f"Completed analysis of {len(analyzed_papers)} papers")
        self.update_state(processed_items=len(analyzed_papers))
        
        return analyzed_papers
    
    async def analyze_paper(self, paper: Dict, profile: Dict, 
                           analysis_prompts: Dict, abstracts_only: bool) -> Dict:
        """
        Analyze a single paper
        
        Args:
            paper: Paper metadata
            profile: Research profile
            analysis_prompts: Custom analysis prompts
            abstracts_only: Whether to analyze only abstract
            
        Returns:
            Paper dict with analysis results
        """
        # Prepare paper content
        content = self.prepare_paper_content(paper, abstracts_only)
        
        # Build analysis prompt
        prompt = self.build_analysis_prompt(paper, profile, analysis_prompts, content)
        
        # Call OpenRouter API
        if self.api_key:
            analysis = await self.call_openrouter(prompt)
        else:
            # Fallback to keyword-based analysis
            analysis = self.keyword_analysis(paper, profile)
        
        # Parse analysis results
        result = self.parse_analysis(analysis, profile)
        
        # Add metadata
        result["analyzed_at"] = datetime.now().isoformat()
        result["analysis_method"] = "openrouter" if self.api_key else "keyword"
        
        return result
    
    def prepare_paper_content(self, paper: Dict, abstracts_only: bool) -> str:
        """
        Prepare paper content for analysis
        
        Args:
            paper: Paper metadata
            abstracts_only: Whether to use only abstract
            
        Returns:
            Paper content string
        """
        content_parts = []
        
        # Title
        if paper.get("title"):
            content_parts.append(f"Title: {paper['title']}")
        
        # Authors
        if paper.get("authors"):
            authors = ", ".join(paper["authors"][:10])  # Limit authors
            content_parts.append(f"Authors: {authors}")
        
        # Abstract
        if paper.get("abstract"):
            content_parts.append(f"Abstract: {paper['abstract'][:2000]}")  # Limit length
        elif not abstracts_only:
            # If no abstract and we're doing full analysis, note it
            content_parts.append("Abstract: Not available")
        
        # If we have a local PDF and not abstracts_only, we could extract text here
        # For now, we'll just use available metadata
        
        return "\n\n".join(content_parts)
    
    def build_analysis_prompt(self, paper: Dict, profile: Dict, 
                             analysis_prompts: Dict, content: str) -> str:
        """
        Build the analysis prompt for OpenRouter
        
        Args:
            paper: Paper metadata
            profile: Research profile
            analysis_prompts: Custom prompts
            content: Paper content
            
        Returns:
            Complete prompt string
        """
        # Get profile keywords
        primary_keywords = ", ".join(profile["keywords"]["primary"])
        secondary_keywords = ", ".join(profile["keywords"]["secondary"])
        
        # Build prompt
        prompt = f"""Analyze the following research paper for relevance to this research profile:

Research Focus: {profile['description']}
Primary Keywords: {primary_keywords}
Secondary Keywords: {secondary_keywords}

Paper Content:
{content}

Please provide:
1. Relevance Score (0-1): How relevant is this paper to the research focus?
2. Key Contributions: What are the main contributions of this paper?
3. Methodology Match: Does the methodology align with the research interests?
4. Scalability Aspects: {analysis_prompts.get('paper_relevance', 'Does this paper address scalable multi-agent systems?')}

Response format:
RELEVANCE_SCORE: [0.0-1.0]
KEY_CONTRIBUTIONS: [brief summary]
METHODOLOGY_MATCH: [yes/no with explanation]
SCALABILITY: [brief assessment]
RECOMMENDATION: [highly relevant/relevant/marginally relevant/not relevant]"""

        return prompt
    
    async def call_openrouter(self, prompt: str, max_retries: int = 3) -> str:
        """
        Call OpenRouter API with retry logic
        
        Args:
            prompt: Analysis prompt
            max_retries: Maximum number of retries
            
        Returns:
            API response text
        """
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/researcher_agent",
            "X-Title": "Research Paper Analyzer"
        }
        
        data = {
            "model": self.model,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "max_tokens": self.max_tokens,
            "temperature": self.temperature
        }
        
        for attempt in range(max_retries):
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.post(self.api_url, headers=headers, json=data, timeout=30) as response:
                        if response.status == 200:
                            result = await response.json()
                            return result["choices"][0]["message"]["content"]
                        elif response.status == 429:  # Rate limit
                            wait_time = (attempt + 1) * 2  # Exponential backoff
                            self.logger.warning(f"Rate limit hit, waiting {wait_time}s before retry...")
                            await asyncio.sleep(wait_time)
                            continue
                        else:
                            error_text = await response.text()
                            self.logger.error(f"OpenRouter API error (attempt {attempt+1}): {response.status} - {error_text}")
                            if attempt < max_retries - 1:
                                await asyncio.sleep(1)
                                continue
                            return ""
            except asyncio.TimeoutError:
                self.logger.warning(f"Request timeout (attempt {attempt+1}/{max_retries})")
                if attempt < max_retries - 1:
                    await asyncio.sleep(2)
                    continue
                return ""
            except Exception as e:
                self.logger.error(f"Failed to call OpenRouter (attempt {attempt+1}): {e}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(1)
                    continue
                return ""
        
        return ""
    
    def keyword_analysis(self, paper: Dict, profile: Dict) -> str:
        """
        Fallback keyword-based analysis when API is not available
        
        Args:
            paper: Paper metadata
            profile: Research profile
            
        Returns:
            Analysis results string
        """
        # Simple keyword matching
        title = paper.get("title", "").lower()
        abstract = paper.get("abstract", "").lower()
        content = f"{title} {abstract}"
        
        # Count keyword matches
        primary_matches = sum(1 for kw in profile["keywords"]["primary"] 
                            if kw.lower() in content)
        secondary_matches = sum(1 for kw in profile["keywords"]["secondary"] 
                              if kw.lower() in content)
        
        # Calculate simple score
        total_keywords = len(profile["keywords"]["primary"]) + len(profile["keywords"]["secondary"])
        if total_keywords > 0:
            score = (primary_matches * 2 + secondary_matches) / (total_keywords * 1.5)
            score = min(1.0, score)  # Cap at 1.0
        else:
            score = 0
        
        # Check exclusions
        for exclude in profile["exclusions"]["keywords"]:
            if exclude.lower() in content:
                score *= 0.5  # Penalty for exclusion keywords
        
        # Generate analysis
        if score > 0.7:
            recommendation = "highly relevant"
        elif score > 0.5:
            recommendation = "relevant"
        elif score > 0.3:
            recommendation = "marginally relevant"
        else:
            recommendation = "not relevant"
        
        analysis = f"""RELEVANCE_SCORE: {score:.2f}
KEY_CONTRIBUTIONS: Based on keyword analysis
METHODOLOGY_MATCH: {primary_matches} primary keywords, {secondary_matches} secondary keywords found
SCALABILITY: Keyword-based assessment only
RECOMMENDATION: {recommendation}"""
        
        return analysis
    
    def parse_analysis(self, analysis: str, profile: Dict) -> Dict:
        """
        Parse analysis results
        
        Args:
            analysis: Analysis text from API or keyword analysis
            profile: Research profile
            
        Returns:
            Parsed analysis dict
        """
        result = {
            "analysis": {},
            "relevance_score": 0,
            "recommendation": "unknown"
        }
        
        if not analysis:
            return result
        
        # Parse relevance score
        score_match = re.search(r'RELEVANCE_SCORE:\s*([\d.]+)', analysis)
        if score_match:
            result["relevance_score"] = float(score_match.group(1))
        
        # Parse key contributions
        contrib_match = re.search(r'KEY_CONTRIBUTIONS:\s*(.+?)(?=\n[A-Z]|\Z)', analysis, re.DOTALL)
        if contrib_match:
            result["analysis"]["key_contributions"] = contrib_match.group(1).strip()
        
        # Parse methodology match
        method_match = re.search(r'METHODOLOGY_MATCH:\s*(.+?)(?=\n[A-Z]|\Z)', analysis, re.DOTALL)
        if method_match:
            result["analysis"]["methodology_match"] = method_match.group(1).strip()
        
        # Parse scalability assessment
        scale_match = re.search(r'SCALABILITY:\s*(.+?)(?=\n[A-Z]|\Z)', analysis, re.DOTALL)
        if scale_match:
            result["analysis"]["scalability"] = scale_match.group(1).strip()
        
        # Parse recommendation
        rec_match = re.search(r'RECOMMENDATION:\s*(.+?)(?=\n|\Z)', analysis)
        if rec_match:
            result["recommendation"] = rec_match.group(1).strip()
        
        # Determine relevance category based on thresholds
        thresholds = profile.get("thresholds", {})
        score = result["relevance_score"]
        
        if score >= thresholds.get("high_relevance", 0.8):
            result["relevance_category"] = "high"
        elif score >= thresholds.get("medium_relevance", 0.6):
            result["relevance_category"] = "medium"
        elif score >= thresholds.get("low_relevance", 0.4):
            result["relevance_category"] = "low"
        else:
            result["relevance_category"] = "excluded"
        
        return result