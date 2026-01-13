#!/usr/bin/env python3
"""
Similarity Agent - Computes similarity scores and ranks papers
"""
import re
from typing import Dict, List, Tuple, Optional
from datetime import datetime
import numpy as np
from collections import Counter
from agents.base_agent import BaseAgent

class SimilarityAgent(BaseAgent):
    """Agent responsible for computing similarity scores and ranking papers"""
    
    def __init__(self, name: str = "SimilarityAgent", config: Dict = None):
        super().__init__(name, config)
        self.use_embeddings = config.get("use_embeddings", False) if config else False
        
    async def execute(self, input_data: Dict) -> List[Dict]:
        """
        Execute similarity scoring and ranking
        
        Args:
            input_data: Dict with keys:
                - papers: List of analyzed paper dicts
                - profile: Research profile dict
                
        Returns:
            List of papers with final scores and rankings
        """
        papers = input_data["papers"]
        profile = input_data["profile"]
        
        self.logger.info(f"Computing similarity scores for {len(papers)} papers")
        
        # Get scoring weights from profile
        weights = profile.get("scoring_weights", {
            "title_match": 0.25,
            "abstract_match": 0.40,
            "methodology_match": 0.25,
            "author_relevance": 0.05,
            "citation_relevance": 0.05
        })
        
        # Score each paper
        for paper in papers:
            scores = self.compute_paper_scores(paper, profile)
            
            # Weighted combination
            final_score = 0
            for component, weight in weights.items():
                final_score += scores.get(component, 0) * weight
            
            # Combine with AI analysis score if available
            if "relevance_score" in paper and paper["relevance_score"] > 0:
                # Blend AI score with computed score
                final_score = 0.7 * paper["relevance_score"] + 0.3 * final_score
            
            paper["final_score"] = min(1.0, final_score)  # Cap at 1.0
            paper["component_scores"] = scores
            
            # Determine final category
            self.categorize_paper(paper, profile)
        
        # Rank papers by score
        papers.sort(key=lambda p: p.get("final_score", 0), reverse=True)
        
        # Add rankings
        for i, paper in enumerate(papers, 1):
            paper["rank"] = i
        
        # Group papers by category
        categorized = self.group_by_category(papers)
        
        # Save results
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        results = {
            "profile_id": profile["profile_id"],
            "timestamp": timestamp,
            "total_papers": len(papers),
            "categories": {
                cat: len(papers_list) for cat, papers_list in categorized.items()
            },
            "papers": papers,
            "categorized": categorized
        }
        
        self.save_results(results, f"similarity_scores_{timestamp}.json", profile["profile_id"])
        
        self.logger.info(f"Scoring complete. High: {len(categorized.get('high', []))}, "
                        f"Medium: {len(categorized.get('medium', []))}, "
                        f"Low: {len(categorized.get('low', []))}")
        
        self.update_state(processed_items=len(papers))
        
        return papers
    
    def compute_paper_scores(self, paper: Dict, profile: Dict) -> Dict[str, float]:
        """
        Compute component scores for a paper
        
        Args:
            paper: Paper metadata
            profile: Research profile
            
        Returns:
            Dict of component scores
        """
        scores = {}
        
        # Title matching score
        scores["title_match"] = self.compute_text_similarity(
            paper.get("title", ""),
            profile["keywords"]["primary"] + profile["keywords"]["secondary"],
            profile.get("keywords", {}).get("synonyms", {})
        )
        
        # Abstract matching score
        scores["abstract_match"] = self.compute_text_similarity(
            paper.get("abstract", ""),
            profile["keywords"]["primary"] + profile["keywords"]["secondary"],
            profile.get("keywords", {}).get("synonyms", {})
        )
        
        # Methodology match (from analysis)
        if paper.get("analysis", {}).get("methodology_match"):
            method_text = paper["analysis"]["methodology_match"]
            if "yes" in method_text.lower():
                scores["methodology_match"] = 0.9
            elif "partial" in method_text.lower():
                scores["methodology_match"] = 0.6
            else:
                scores["methodology_match"] = 0.3
        else:
            scores["methodology_match"] = 0.5  # Neutral if unknown
        
        # Author relevance (placeholder - could check against known authors)
        scores["author_relevance"] = 0.5
        
        # Citation relevance (placeholder - would need citation data)
        scores["citation_relevance"] = 0.5
        
        # Apply exclusion penalties
        exclusion_penalty = self.check_exclusions(paper, profile)
        if exclusion_penalty > 0:
            for key in scores:
                scores[key] *= (1 - exclusion_penalty)
        
        return scores
    
    def compute_text_similarity(self, text: str, keywords: List[str], 
                               synonyms: Dict[str, List[str]]) -> float:
        """
        Compute similarity between text and keywords
        
        Args:
            text: Text to analyze
            keywords: List of keywords
            synonyms: Dict mapping keywords to synonyms
            
        Returns:
            Similarity score (0-1)
        """
        if not text or not keywords:
            return 0
        
        text_lower = text.lower()
        
        # Expand keywords with synonyms
        expanded_keywords = set()
        for kw in keywords:
            kw_lower = kw.lower()
            expanded_keywords.add(kw_lower)
            for syn in synonyms.get(kw, []):
                expanded_keywords.add(syn.lower())
        
        # Count matches
        matches = 0
        total_weight = 0
        
        for keyword in expanded_keywords:
            # Check for exact match
            if keyword in text_lower:
                # Weight by keyword length (longer = more specific)
                weight = len(keyword.split())
                matches += weight
                
                # Count occurrences
                count = text_lower.count(keyword)
                matches += min(count - 1, 3) * 0.1  # Bonus for multiple mentions
            
            total_weight += 1
        
        if total_weight == 0:
            return 0
        
        # Normalize score
        score = min(1.0, matches / (total_weight * 0.5))
        
        # Boost for multiple keyword matches
        unique_matches = sum(1 for kw in expanded_keywords if kw in text_lower)
        if unique_matches >= 3:
            score = min(1.0, score * 1.2)
        
        return score
    
    def check_exclusions(self, paper: Dict, profile: Dict) -> float:
        """
        Check for exclusion keywords
        
        Args:
            paper: Paper metadata
            profile: Research profile
            
        Returns:
            Penalty factor (0-1)
        """
        exclusions = profile.get("exclusions", {}).get("keywords", [])
        if not exclusions:
            return 0
        
        content = f"{paper.get('title', '')} {paper.get('abstract', '')}".lower()
        
        penalty = 0
        for exclude in exclusions:
            if exclude.lower() in content:
                penalty += 0.3  # Each exclusion adds penalty
        
        return min(1.0, penalty)  # Cap at 1.0
    
    def categorize_paper(self, paper: Dict, profile: Dict):
        """
        Categorize paper based on final score
        
        Args:
            paper: Paper with scores
            profile: Research profile
        """
        thresholds = profile.get("thresholds", {
            "high_relevance": 0.8,
            "medium_relevance": 0.6,
            "low_relevance": 0.4
        })
        
        score = paper.get("final_score", 0)
        
        if score >= thresholds["high_relevance"]:
            paper["category"] = "high"
            paper["action"] = "must_read"
        elif score >= thresholds["medium_relevance"]:
            paper["category"] = "medium"
            paper["action"] = "should_read"
        elif score >= thresholds["low_relevance"]:
            paper["category"] = "low"
            paper["action"] = "optional_read"
        else:
            paper["category"] = "excluded"
            paper["action"] = "skip"
    
    def group_by_category(self, papers: List[Dict]) -> Dict[str, List[Dict]]:
        """
        Group papers by category
        
        Args:
            papers: List of categorized papers
            
        Returns:
            Dict mapping category to paper list
        """
        categorized = {
            "high": [],
            "medium": [],
            "low": [],
            "excluded": []
        }
        
        for paper in papers:
            category = paper.get("category", "excluded")
            categorized[category].append(paper)
        
        return categorized