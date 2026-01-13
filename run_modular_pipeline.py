#!/usr/bin/env python3
"""
Modular Research Pipeline
Uses conference-specific scrapers with improved PDF downloading and analysis
"""
import asyncio
import json
import sys
import argparse
from pathlib import Path
from datetime import datetime
from typing import List, Dict
import logging

# Create logs directory
log_dir = Path("logs/pipeline")
log_dir.mkdir(parents=True, exist_ok=True)

# Setup logging with file output
log_filename = log_dir / f"pipeline_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_filename),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Add current directory to path
sys.path.insert(0, str(Path(__file__).parent))

# Import conference factory
from conferences.conference_factory import ConferenceFactory

# Import agents
from agents.deep_analyzer_agent import DeepAnalyzerAgent
from agents.similarity_agent import SimilarityAgent
from agents.reporter_agent import ReporterAgent
from agents.downloader_agent import DownloaderAgent


async def run_modular_pipeline(conference: str, year: int, profile_name: str = "scalable_multiagent_systems", limit: int = None):
    """
    Run the modular analysis pipeline
    
    Args:
        conference: Conference name (e.g., 'AAMAS', 'NeurIPS')
        year: Conference year
        profile_name: Research profile to use
        limit: Maximum number of papers to process (None for all)
    """
    print("="*70)
    print(f"MODULAR RESEARCH PIPELINE")
    print(f"Conference: {conference} {year}")
    print(f"Profile: {profile_name}")
    if limit:
        print(f"Limit: {limit} papers")
    print(f"Log file: {log_filename}")
    print("="*70)
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Load profile
    profile_path = Path(f"profiles/{profile_name}.json")
    if not profile_path.exists():
        print(f"❌ Profile not found: {profile_path}")
        return False
    
    with open(profile_path, 'r') as f:
        profile = json.load(f)
    
    # Get conference-specific scraper
    scraper = ConferenceFactory.get_scraper(conference, year)
    if not scraper:
        print(f"❌ No scraper available for {conference}")
        print(f"Available conferences: {ConferenceFactory.list_conferences()}")
        return False
    
    try:
        # =============================
        # STEP 1: Scrape Papers
        # =============================
        print("\n" + "="*70)
        print("[1/5] SCRAPING PAPERS")
        print("="*70)
        
        papers = await scraper.scrape_all()
        print(f"✅ Scraped {len(papers)} papers from {conference} {year}")
        
        # Apply limit if specified
        if limit and len(papers) > limit:
            papers = papers[:limit]
            print(f"📊 Limited to {limit} papers for testing")
        
        if not papers:
            print("❌ No papers found!")
            return False
        
        # Save raw scraped data
        results_dir = Path(f"results/{profile_name}")
        results_dir.mkdir(parents=True, exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        scraped_file = results_dir / f"{conference}_{year}_scraped_{timestamp}.json"
        with open(scraped_file, 'w') as f:
            json.dump(papers, f, indent=2)
        print(f"📁 Saved scraped data to: {scraped_file}")
        
        # =============================
        # STEP 2: Two-Pass Analysis
        # =============================
        print("\n" + "="*70)
        print("[2/5] TWO-PASS ANALYSIS")
        print("="*70)
        
        # Initialize deep analyzer with improved settings
        deep_analyzer = DeepAnalyzerAgent(
            "ModularAnalyzer",
            config={
                "screening_threshold": 0.3,  # Lower threshold for better coverage
                "max_pdf_pages": 20,
                "max_tokens": 3000,
                "model": "google/gemini-2.5-flash"
            }
        )
        
        analyzed_papers = await deep_analyzer.run({
            "papers": papers,
            "profile": profile
        })
        
        print(f"✅ Analyzed {len(analyzed_papers)} papers")
        
        # =============================
        # STEP 3: Download PDFs
        # =============================
        print("\n" + "="*70)
        print("[3/5] DOWNLOADING PDFs")
        print("="*70)
        
        # Get papers that passed screening
        papers_to_download = [p for p in analyzed_papers 
                             if p.get('final_score', 0) >= 0.4]
        
        if papers_to_download:
            # Update papers with URL patterns from conference scraper
            for paper in papers_to_download:
                paper['pdf_url_patterns'] = scraper.get_pdf_url_patterns(paper)
            
            downloader = DownloaderAgent("ModularDownloader")
            download_result = await downloader.run({
                "papers": papers_to_download,
                "profile": profile,
                "download_threshold": 0.4
            })
            
            print(f"✅ Downloaded {download_result['downloaded']} PDFs")
            if download_result['failed'] > 0:
                print(f"⚠️  Failed: {download_result['failed']} downloads")
        else:
            print("ℹ️  No papers met download threshold")
        
        # =============================
        # STEP 4: Similarity Scoring
        # =============================
        print("\n" + "="*70)
        print("[4/5] COMPUTING FINAL SCORES")
        print("="*70)
        
        similarity = SimilarityAgent("ModularSimilarity")
        scored_papers = await similarity.run({
            "papers": analyzed_papers,
            "profile": profile
        })
        
        # Count categories
        categories = {
            "highly_relevant": [],
            "relevant": [],
            "marginally_relevant": [],
            "not_relevant": []
        }
        
        for paper in scored_papers:
            rec = paper.get('final_recommendation', 'not_relevant')
            if rec in categories:
                categories[rec].append(paper)
        
        print(f"✅ Scoring complete:")
        print(f"   Highly relevant: {len(categories['highly_relevant'])}")
        print(f"   Relevant: {len(categories['relevant'])}")
        print(f"   Marginally relevant: {len(categories['marginally_relevant'])}")
        
        # =============================
        # STEP 5: Generate Reports
        # =============================
        print("\n" + "="*70)
        print("[5/5] GENERATING REPORTS")
        print("="*70)
        
        reporter = ReporterAgent("ModularReporter")
        report_summary = await reporter.run({
            "papers": scored_papers,
            "profile": profile,
            "conference": f"{conference} {year}"
        })
        
        print(f"✅ Reports generated:")
        for format_type, path in report_summary["reports"].items():
            print(f"   - {format_type}: {path}")
        
        # =============================
        # Show Results Summary
        # =============================
        print("\n" + "="*70)
        print("TOP PAPERS")
        print("="*70)
        
        if categories['highly_relevant']:
            print("\n🔥 HIGHLY RELEVANT (Must Read):")
            for i, paper in enumerate(categories['highly_relevant'][:5], 1):
                print(f"\n{i}. {paper['title']}")
                print(f"   Score: {paper.get('final_score', 0):.3f}")
                if paper.get('abstract'):
                    print(f"   Abstract: {paper['abstract'][:150]}...")
        
        if categories['relevant']:
            print("\n📖 RELEVANT (Should Read):")
            for i, paper in enumerate(categories['relevant'][:5], 1):
                print(f"{i}. {paper['title']}")
                print(f"   Score: {paper.get('final_score', 0):.3f}")
        
        # Final summary
        print("\n" + "="*70)
        print("ANALYSIS COMPLETE!")
        print("="*70)
        print(f"Completed at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"\n📊 Summary:")
        print(f"   Total papers analyzed: {len(scored_papers)}")
        print(f"   Relevant papers found: {len(categories['highly_relevant']) + len(categories['relevant'])}")
        print(f"\n📁 Check results in: {results_dir}/")
        
        return True
        
    except Exception as e:
        print(f"\n❌ Pipeline failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Main entry point with CLI arguments"""
    parser = argparse.ArgumentParser(description="Run modular research pipeline")
    parser.add_argument("conference", help="Conference name (e.g., AAMAS, NeurIPS)")
    parser.add_argument("year", type=int, help="Conference year")
    parser.add_argument("--profile", default="scalable_multiagent_systems",
                       help="Research profile to use (default: scalable_multiagent_systems)")
    parser.add_argument("--limit", type=int, default=None,
                       help="Limit number of papers to process (for testing)")
    
    args = parser.parse_args()
    
    # Check if conference is supported
    if not ConferenceFactory.is_supported(args.conference):
        print(f"❌ Conference '{args.conference}' is not supported")
        print(f"Supported conferences: {ConferenceFactory.list_conferences()}")
        sys.exit(1)
    
    # Run pipeline
    success = asyncio.run(run_modular_pipeline(
        args.conference,
        args.year,
        args.profile,
        args.limit
    ))
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    # If run without arguments, default to AAMAS 2025
    if len(sys.argv) == 1:
        print("Running with default: AAMAS 2025")
        asyncio.run(run_modular_pipeline("AAMAS", 2025))
    else:
        main()