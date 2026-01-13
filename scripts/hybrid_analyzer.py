#!/usr/bin/env python3
"""
Hybrid analysis: Use local models for initial filtering, Claude Code for deep analysis
"""
import json
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np

class HybridAnalyzer:
    def __init__(self):
        # Use local embedding model for initial similarity
        self.model = SentenceTransformer('all-MiniLM-L6-v2')
    
    def compute_initial_relevance(self, paper_text, profile_keywords):
        """Use local model for quick relevance scoring"""
        paper_embedding = self.model.encode([paper_text])
        keyword_embedding = self.model.encode([' '.join(profile_keywords)])
        
        similarity = cosine_similarity(paper_embedding, keyword_embedding)[0][0]
        return similarity
    
    def filter_for_claude_analysis(self, papers, profile, threshold=0.6):
        """Filter papers that need deeper Claude Code analysis"""
        high_relevance_papers = []
        
        for paper in papers:
            relevance = self.compute_initial_relevance(
                paper.get('abstract', ''),
                profile.get('keywords', [])
            )
            
            if relevance > threshold:
                paper['initial_relevance'] = relevance
                high_relevance_papers.append(paper)
        
        return high_relevance_papers
    
    def generate_claude_batch(self, filtered_papers, profile):
        """Generate a focused batch for Claude Code analysis"""
        batch = {
            "profile": profile['name'],
            "papers_for_deep_analysis": []
        }
        
        for paper in filtered_papers:
            batch["papers_for_deep_analysis"].append({
                "id": paper['id'],
                "title": paper['title'],
                "initial_score": paper['initial_relevance'],
                "instruction": f"""
                This paper has high initial relevance ({paper['initial_relevance']:.2f}).
                Please do a deep analysis:
                1. Read the full methodology
                2. Compare with state-of-the-art in {profile['name']}
                3. Identify novel contributions
                4. Find related work in the same conference
                5. Provide implementation feasibility assessment
                """
            })
        
        return batch

# Example usage
if __name__ == "__main__":
    analyzer = HybridAnalyzer()
    
    # This would be your actual papers and profile
    papers = [{"id": "1", "abstract": "Deep reinforcement learning..."}]
    profile = {"name": "RL", "keywords": ["reinforcement", "learning", "Q-learning"]}
    
    # Filter papers locally first
    filtered = analyzer.filter_for_claude_analysis(papers, profile)
    
    # Generate batch for Claude Code
    claude_batch = analyzer.generate_claude_batch(filtered, profile)
    
    with open("data/claude_priority_batch.json", "w") as f:
        json.dump(claude_batch, f, indent=2)
    
    print(f"Filtered {len(filtered)} papers for Claude Code analysis")