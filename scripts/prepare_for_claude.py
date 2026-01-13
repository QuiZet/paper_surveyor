#!/usr/bin/env python3
"""
Prepare papers for analysis with Claude Code (manual processing)
"""
import json
import os
from pathlib import Path
import PyPDF2

def extract_paper_text(pdf_path, max_pages=5):
    """Extract text from first few pages of a PDF"""
    try:
        with open(pdf_path, 'rb') as file:
            reader = PyPDF2.PdfReader(file)
            text = ""
            for i in range(min(max_pages, len(reader.pages))):
                text += reader.pages[i].extract_text()
            return text[:10000]  # Limit to ~10k characters
    except Exception as e:
        return f"Error reading PDF: {e}"

def create_analysis_batch(profile_name, papers_dir, output_file):
    """Create a batch file for Claude Code to analyze"""
    papers_dir = Path(papers_dir)
    batch_data = []
    
    for pdf_file in papers_dir.glob("*.pdf"):
        paper_text = extract_paper_text(pdf_file)
        batch_data.append({
            "filename": pdf_file.name,
            "text_preview": paper_text,
            "prompt": f"""Analyze this paper for the '{profile_name}' research profile:
            
1. Summarize the main contribution
2. Extract key methodologies
3. Rate relevance (1-10) for {profile_name}
4. Identify related keywords
5. Suggest similar papers to look for

Paper text:
{paper_text}
"""
        })
    
    with open(output_file, 'w') as f:
        json.dump(batch_data, f, indent=2)
    
    print(f"Created batch file with {len(batch_data)} papers")
    print(f"You can now process this with Claude Code by reading {output_file}")

if __name__ == "__main__":
    # Example usage
    create_analysis_batch(
        profile_name="machine_learning",
        papers_dir="papers/",
        output_file="data/claude_analysis_batch.json"
    )