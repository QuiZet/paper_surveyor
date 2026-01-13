#!/usr/bin/env python3
"""
Generate Claude Code commands for paper analysis
"""
import json
import os
from pathlib import Path

def generate_claude_commands(papers_metadata, profile):
    """Generate claude code commands for analyzing papers"""
    
    commands = []
    
    # Create a prompt template
    prompt_template = """
    Analyze this research paper for relevance to {profile_name}:
    Title: {title}
    Authors: {authors}
    URL: {url}
    
    Please:
    1. Visit the URL and read the paper abstract/introduction
    2. Score relevance (1-10) for {profile_keywords}
    3. Extract key methodologies
    4. Identify similar papers in the conference
    5. Save analysis to results/{profile_name}/{paper_id}.json
    """
    
    for paper in papers_metadata:
        prompt = prompt_template.format(
            profile_name=profile['name'],
            title=paper.get('title', 'Unknown'),
            authors=', '.join(paper.get('authors', [])),
            url=paper.get('url', ''),
            profile_keywords=', '.join(profile.get('keywords', [])),
            paper_id=paper.get('id', 'unknown')
        )
        
        # Create a command that can be copied to Claude Code
        commands.append({
            "paper_id": paper.get('id'),
            "prompt": prompt
        })
    
    return commands

def save_commands_for_claude(commands, output_file):
    """Save commands in a format easy to use with Claude Code"""
    
    with open(output_file, 'w') as f:
        f.write("# Claude Code Analysis Commands\n\n")
        f.write("Copy and paste these prompts into Claude Code:\n\n")
        
        for i, cmd in enumerate(commands, 1):
            f.write(f"## Paper {i}: {cmd['paper_id']}\n")
            f.write("```\n")
            f.write(cmd['prompt'])
            f.write("\n```\n\n")
            f.write("---\n\n")
    
    print(f"Commands saved to {output_file}")
    print("You can now open this file and process each prompt with Claude Code")

if __name__ == "__main__":
    # Example usage
    sample_profile = {
        "name": "reinforcement_learning",
        "keywords": ["RL", "Q-learning", "policy gradient", "actor-critic"]
    }
    
    sample_papers = [
        {
            "id": "paper_001",
            "title": "Sample Paper Title",
            "authors": ["Author 1", "Author 2"],
            "url": "https://example.com/paper.pdf"
        }
    ]
    
    commands = generate_claude_commands(sample_papers, sample_profile)
    save_commands_for_claude(commands, "data/claude_code_prompts.md")