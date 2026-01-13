#!/usr/bin/env python3
"""
Deep Analyzer Agent - Two-pass analysis with full PDF reading
"""
import asyncio
import os
from typing import Dict, List, Optional
from pathlib import Path
from datetime import datetime
import PyPDF2
import pdfplumber
from agents.base_agent import BaseAgent
from agents.analyzer_agent import AnalyzerAgent
from agents.downloader_agent import DownloaderAgent

class DeepAnalyzerAgent(BaseAgent):
    """Agent that performs two-pass analysis: quick screening then deep PDF analysis"""
    
    def __init__(self, name: str = "DeepAnalyzer", config: Dict = None):
        super().__init__(name, config)
        
        # Initialize sub-agents
        self.analyzer = AnalyzerAgent(f"{name}_Analyzer", config)
        self.downloader = DownloaderAgent(f"{name}_Downloader", config)
        
        # Thresholds
        self.screening_threshold = config.get("screening_threshold", 0.5) if config else 0.5
        self.max_pdf_pages = config.get("max_pdf_pages", 30) if config else 30
        self.max_tokens_per_paper = config.get("max_tokens", 4000) if config else 4000
        
    async def execute(self, input_data: Dict) -> List[Dict]:
        """
        Execute two-pass analysis
        
        Args:
            input_data: Dict with keys:
                - papers: List of paper dicts
                - profile: Research profile dict
                
        Returns:
            List of analyzed papers with deep scores
        """
        papers = input_data["papers"]
        profile = input_data["profile"]
        
        self.logger.info(f"Starting two-pass analysis of {len(papers)} papers")
        
        # ======================
        # PASS 1: Quick Screening
        # ======================
        self.logger.info("\n" + "="*60)
        self.logger.info("PASS 1: TITLE/ABSTRACT SCREENING")
        self.logger.info("="*60)
        
        # Quick analysis of all papers
        screened_papers = await self.analyzer.run({
            "papers": papers,
            "profile": profile,
            "analyze_abstracts_only": True
        })
        
        # Filter papers that pass screening threshold
        papers_for_deep_analysis = [
            p for p in screened_papers 
            if p.get("relevance_score", 0) >= self.screening_threshold
        ]
        
        self.logger.info(f"✓ Screened {len(papers)} papers")
        self.logger.info(f"✓ {len(papers_for_deep_analysis)} papers passed threshold ({self.screening_threshold})")
        
        if not papers_for_deep_analysis:
            self.logger.info("No papers passed screening threshold")
            return screened_papers
        
        # ======================
        # DOWNLOAD PDFs
        # ======================
        self.logger.info("\n" + "="*60)
        self.logger.info("DOWNLOADING PDFs FOR DEEP ANALYSIS")
        self.logger.info("="*60)
        
        # Download papers that passed screening
        download_result = await self.downloader.run({
            "papers": papers_for_deep_analysis,
            "profile": profile,
            "download_threshold": 0  # Download all that passed screening
        })
        
        self.logger.info(f"✓ Downloaded {download_result['downloaded']} PDFs")
        
        # ======================
        # PASS 2: Deep PDF Analysis
        # ======================
        self.logger.info("\n" + "="*60)
        self.logger.info("PASS 2: DEEP PDF ANALYSIS")
        self.logger.info("="*60)
        
        papers_with_deep_analysis = []
        
        for i, paper in enumerate(papers_for_deep_analysis):
            if i % 5 == 0:
                self.logger.info(f"Deep analysis: {i}/{len(papers_for_deep_analysis)} papers")
            
            # Check if PDF was downloaded
            if not paper.get("local_path"):
                self.logger.debug(f"No PDF for: {paper.get('title', 'Unknown')}")
                papers_with_deep_analysis.append(paper)
                continue
            
            try:
                # Extract text from PDF
                pdf_text = self.extract_pdf_text(paper["local_path"])
                
                if pdf_text:
                    # Perform deep analysis with full paper text
                    deep_score = await self.deep_analyze_paper(paper, pdf_text, profile)
                    
                    # Update paper with deep analysis
                    paper["deep_analysis"] = deep_score["analysis"]
                    paper["initial_score"] = paper.get("relevance_score", 0)
                    paper["deep_score"] = deep_score["relevance_score"]
                    
                    # Use weighted combination of scores
                    paper["final_score"] = (
                        0.3 * paper["initial_score"] + 
                        0.7 * paper["deep_score"]
                    )
                    
                    # Update recommendation based on deep analysis
                    if paper["final_score"] >= 0.8:
                        paper["final_recommendation"] = "highly_relevant"
                    elif paper["final_score"] >= 0.6:
                        paper["final_recommendation"] = "relevant"
                    elif paper["final_score"] >= 0.4:
                        paper["final_recommendation"] = "marginally_relevant"
                    else:
                        paper["final_recommendation"] = "not_relevant"
                    
                    self.logger.debug(f"Deep analysis complete: {paper['title'][:50]}")
                    self.logger.debug(f"  Initial: {paper['initial_score']:.2f}, Deep: {paper['deep_score']:.2f}, Final: {paper['final_score']:.2f}")
                
            except Exception as e:
                self.logger.error(f"Failed deep analysis for {paper.get('title', 'Unknown')}: {e}")
                paper["deep_analysis_error"] = str(e)
            
            papers_with_deep_analysis.append(paper)
            
            # Rate limiting for API calls
            await asyncio.sleep(0.2)
        
        # Merge results: papers with deep analysis + papers that didn't pass screening
        final_papers = papers_with_deep_analysis.copy()
        
        # Add back papers that didn't pass screening (with original scores)
        for paper in screened_papers:
            if paper.get("relevance_score", 0) < self.screening_threshold:
                paper["final_score"] = paper.get("relevance_score", 0)
                paper["final_recommendation"] = "excluded_in_screening"
                final_papers.append(paper)
        
        # Save results
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.save_results(
            final_papers,
            f"deep_analysis_{timestamp}.json",
            profile["profile_id"]
        )
        
        # Summary statistics
        deep_analyzed = sum(1 for p in final_papers if "deep_score" in p)
        highly_relevant = sum(1 for p in final_papers if p.get("final_recommendation") == "highly_relevant")
        
        self.logger.info("\n" + "="*60)
        self.logger.info("TWO-PASS ANALYSIS COMPLETE")
        self.logger.info("="*60)
        self.logger.info(f"✓ Total papers: {len(final_papers)}")
        self.logger.info(f"✓ Deep analyzed: {deep_analyzed}")
        self.logger.info(f"✓ Highly relevant: {highly_relevant}")
        
        self.update_state(processed_items=len(final_papers))
        
        return final_papers
    
    def extract_pdf_text(self, pdf_path: str, max_pages: Optional[int] = None) -> str:
        """
        Extract text from PDF file
        
        Args:
            pdf_path: Path to PDF file
            max_pages: Maximum pages to extract (None for all)
            
        Returns:
            Extracted text
        """
        max_pages = max_pages or self.max_pdf_pages
        text_parts = []
        
        try:
            # Try pdfplumber first (better for complex layouts)
            with pdfplumber.open(pdf_path) as pdf:
                for i, page in enumerate(pdf.pages[:max_pages]):
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(f"--- Page {i+1} ---\n{page_text}")
                        
                        # Stop if we have enough text
                        if len("\n".join(text_parts)) > self.max_tokens_per_paper * 3:
                            break
                            
        except Exception as e:
            self.logger.debug(f"pdfplumber failed, trying PyPDF2: {e}")
            
            # Fallback to PyPDF2
            try:
                with open(pdf_path, 'rb') as file:
                    reader = PyPDF2.PdfReader(file)
                    for i in range(min(len(reader.pages), max_pages)):
                        page_text = reader.pages[i].extract_text()
                        if page_text:
                            text_parts.append(f"--- Page {i+1} ---\n{page_text}")
                            
                            # Stop if we have enough text
                            if len("\n".join(text_parts)) > self.max_tokens_per_paper * 3:
                                break
                                
            except Exception as e2:
                self.logger.error(f"Both PDF extractors failed: {e2}")
                return ""
        
        full_text = "\n\n".join(text_parts)
        
        # Truncate if too long
        if len(full_text) > self.max_tokens_per_paper * 4:  # Rough char to token ratio
            full_text = full_text[:self.max_tokens_per_paper * 4] + "\n\n[TRUNCATED]"
        
        return full_text
    
    def extract_references(self, pdf_text: str) -> List[Dict]:
        """
        Extract references from PDF text
        
        Args:
            pdf_text: Full PDF text
            
        Returns:
            List of reference dictionaries
        """
        references = []
        
        # Find references section
        ref_section_markers = ["References", "REFERENCES", "Bibliography", "BIBLIOGRAPHY"]
        ref_start = -1
        
        for marker in ref_section_markers:
            idx = pdf_text.rfind(marker)  # Look from end (references usually at end)
            if idx != -1 and idx > len(pdf_text) * 0.6:  # Must be in last 40% of paper
                ref_start = idx
                break
        
        if ref_start == -1:
            return references
        
        # Extract references section
        ref_text = pdf_text[ref_start:]
        
        # Split into individual references (common patterns)
        import re
        
        # Pattern 1: [1] Author, Title, Conference, Year
        # Pattern 2: Author (Year). Title. Conference.
        ref_lines = ref_text.split('\n')
        
        current_ref = []
        for line in ref_lines:
            # Check if line starts a new reference
            if re.match(r'^\[\d+\]|^\d+\.|^[A-Z][a-z]+,? [A-Z]\.', line.strip()):
                if current_ref:
                    ref_text = ' '.join(current_ref)
                    # Extract title (usually in quotes or before conference/year)
                    title_match = re.search(r'"([^"]+)"|"([^"]+)"|\'([^\']+)\'', ref_text)
                    if title_match:
                        title = title_match.group(1) or title_match.group(2) or title_match.group(3)
                        references.append({
                            "title": title,
                            "full_text": ref_text[:500]  # Keep full reference text
                        })
                current_ref = [line.strip()]
            elif current_ref:
                current_ref.append(line.strip())
        
        # Add last reference
        if current_ref:
            ref_text = ' '.join(current_ref)
            title_match = re.search(r'"([^"]+)"|"([^"]+)"|\'([^\']+)\'', ref_text)
            if title_match:
                title = title_match.group(1) or title_match.group(2) or title_match.group(3)
                references.append({
                    "title": title,
                    "full_text": ref_text[:500]
                })
        
        return references[:30]  # Limit to 30 references
    
    async def analyze_references(self, references: List[Dict], profile: Dict) -> List[Dict]:
        """
        Analyze references for relevance to research profile
        
        Args:
            references: List of reference dicts
            profile: Research profile
            
        Returns:
            List of relevant references with scores
        """
        if not references:
            return []
        
        # Build prompt for reference analysis
        ref_titles = [ref["title"] for ref in references[:20]]  # Analyze top 20
        
        prompt = f"""Analyze these paper references for relevance to scalable multi-agent systems research.

RESEARCH FOCUS: {profile['description']}
KEYWORDS: {', '.join(profile['keywords']['primary'])}

REFERENCES TO ANALYZE:
{chr(10).join([f'{i+1}. {title}' for i, title in enumerate(ref_titles)])}

For each reference, determine if it's highly relevant to:
- Scalable multi-agent reinforcement learning
- Dynamic team sizes / population-invariant policies
- Zero-shot coordination
- Variable agent populations

Response format (for each relevant paper):
RELEVANT_REFS:
[number]: [relevance score 0-1] - [brief reason why relevant]

Only include references scoring > 0.7"""

        try:
            response = await self.analyzer.call_openrouter(prompt)
            
            # Parse response
            relevant_refs = []
            if "RELEVANT_REFS:" in response:
                lines = response.split('\n')
                for line in lines:
                    # Parse format: [1]: 0.85 - Reason
                    import re
                    match = re.match(r'\[?(\d+)\]?:\s*([\d.]+)\s*-\s*(.+)', line.strip())
                    if match:
                        idx = int(match.group(1)) - 1
                        score = float(match.group(2))
                        reason = match.group(3)
                        
                        if 0 <= idx < len(references) and score > 0.7:
                            ref = references[idx].copy()
                            ref["relevance_score"] = score
                            ref["relevance_reason"] = reason
                            relevant_refs.append(ref)
            
            return relevant_refs
            
        except Exception as e:
            self.logger.error(f"Failed to analyze references: {e}")
            return []
    
    async def deep_analyze_paper(self, paper: Dict, pdf_text: str, profile: Dict) -> Dict:
        """
        Perform deep analysis on full paper text
        
        Args:
            paper: Paper metadata
            pdf_text: Extracted PDF text
            profile: Research profile
            
        Returns:
            Deep analysis results
        """
        # Build comprehensive prompt for deep analysis
        prompt = f"""You are analyzing a research paper for relevance to a specific research profile.

RESEARCH PROFILE:
- Focus: {profile['description']}
- Primary Keywords: {', '.join(profile['keywords']['primary'])}
- Looking for: Papers about scalable multi-agent systems, dynamic team sizes, population-invariant policies

PAPER METADATA:
Title: {paper.get('title', 'Unknown')}
Authors: {', '.join(paper.get('authors', [])[:10])}

PAPER CONTENT (First {self.max_pdf_pages} pages):
{pdf_text[:self.max_tokens_per_paper * 3]}

DETAILED ANALYSIS REQUIRED:
1. Does this paper specifically address scalable multi-agent systems where the number of agents can change dynamically?
2. Are there population-invariant policies or methods that work with varying team sizes?
3. Does it enable deployment without retraining when agent count changes?
4. Is there zero-shot generalization to different team configurations?
5. Are there applications to scenarios like wildfire suppression where agents adapt in real-time?

Please provide:
RELEVANCE_SCORE: [0.0-1.0] (0.8+ for papers directly addressing scalable multi-agent systems)
KEY_CONTRIBUTIONS: [What specific contributions relate to scalable multi-agent systems?]
SCALABILITY_MECHANISM: [How does the paper handle varying agent numbers?]
LIMITATIONS: [What limitations exist for real-world deployment?]
RECOMMENDATION: [highly_relevant/relevant/marginally_relevant/not_relevant]

Be strict - only give high scores to papers that truly address dynamic agent populations and scalability."""

        # Call the analyzer's API method
        response = await self.analyzer.call_openrouter(prompt)
        
        # Parse the response
        result = self.analyzer.parse_analysis(response, profile)
        
        # Extract and analyze references
        self.logger.debug("Extracting references from PDF...")
        references = self.extract_references(pdf_text)
        
        if references:
            self.logger.debug(f"Found {len(references)} references, analyzing for relevance...")
            relevant_refs = await self.analyze_references(references, profile)
            
            if relevant_refs:
                result["relevant_references"] = relevant_refs
                result["relevant_ref_count"] = len(relevant_refs)
                
                # Boost score if paper cites relevant work
                if len(relevant_refs) >= 3:
                    result["relevance_score"] = min(1.0, result.get("relevance_score", 0) * 1.1)
                    result["reference_boost"] = True
                    
                self.logger.info(f"Found {len(relevant_refs)} highly relevant references in paper")
        
        # Add deep analysis flag
        result["analysis_type"] = "deep_pdf_analysis"
        result["pdf_pages_analyzed"] = min(self.max_pdf_pages, len(pdf_text) // 3000)  # Rough estimate
        result["total_references"] = len(references)
        
        return result