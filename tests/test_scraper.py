#!/usr/bin/env python3
"""
Test script for Scraper Agent
"""
import sys
import asyncio
import json
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from agents.scraper_agent import ScraperAgent

async def test_scraper():
    """Test the scraper agent with AAMAS 2025"""
    
    print("=" * 60)
    print("SCRAPER AGENT TEST")
    print("=" * 60)
    
    # Initialize scraper
    scraper = ScraperAgent(
        name="TestScraper",
        config={
            "rate_limit_delay": 0.5,
            "max_retries": 2,
            "timeout": 60
        }
    )
    
    # Test input
    input_data = {
        "conference": "AAMAS",
        "year": 2025,
        "profile_id": "scalable_mas_2024"
    }
    
    print(f"\nTesting scraper with: {input_data}")
    print("-" * 40)
    
    try:
        # Run scraper
        papers = await scraper.run(input_data)
        
        print(f"\n✓ Successfully scraped {len(papers)} papers")
        
        # Show sample papers
        if papers:
            print("\nSample papers (first 5):")
            print("-" * 40)
            for i, paper in enumerate(papers[:5], 1):
                print(f"\n{i}. {paper.get('title', 'No title')}")
                if paper.get('authors'):
                    print(f"   Authors: {', '.join(paper['authors'][:3])}")
                if paper.get('pdf_url'):
                    print(f"   PDF: {paper['pdf_url'][:50]}...")
                    
        # Check agent state
        print(f"\nAgent State:")
        print(f"  Status: {scraper.state['status']}")
        print(f"  Processed: {scraper.state['processed_items']} papers")
        print(f"  Errors: {len(scraper.state['errors'])}")
        
        if scraper.state['errors']:
            print("\nErrors encountered:")
            for error in scraper.state['errors']:
                print(f"  - {error['error']}")
                
        # Verify saved file
        results_dir = Path("results") / input_data["profile_id"]
        saved_files = list(results_dir.glob(f"{input_data['conference']}_{input_data['year']}_raw_*.json"))
        
        if saved_files:
            print(f"\n✓ Results saved to: {saved_files[0]}")
            
            # Load and verify saved data
            with open(saved_files[0], 'r') as f:
                saved_data = json.load(f)
                print(f"  Verified: {len(saved_data)} papers in saved file")
        
        return papers
        
    except Exception as e:
        print(f"\n✗ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        return []

async def test_conference_config():
    """Test conference configuration loading"""
    print("\n" + "=" * 60)
    print("CONFIGURATION TEST")
    print("=" * 60)
    
    scraper = ScraperAgent()
    
    try:
        # Test AAMAS config
        conf = scraper.get_conference_config("AAMAS")
        print(f"\n✓ AAMAS configuration loaded:")
        print(f"  Full name: {conf.get('full_name')}")
        print(f"  Years available: {[y['year'] for y in conf.get('years', [])]}")
        
        # Test scraping config
        scrape_conf = scraper.get_scraping_config("aamas")
        print(f"\n✓ AAMAS scraping config loaded:")
        for key, value in scrape_conf.items():
            if key != "notes":
                print(f"  {key}: {value}")
                
    except Exception as e:
        print(f"\n✗ Configuration test failed: {e}")

async def main():
    """Run all tests"""
    
    print("\n" + "="*60)
    print("STARTING SCRAPER AGENT TESTS")
    print("="*60)
    
    # Test configuration
    await test_conference_config()
    
    # Test scraper
    papers = await test_scraper()
    
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)
    
    if papers:
        print(f"✓ Scraper test: PASSED ({len(papers)} papers)")
    else:
        print("✗ Scraper test: FAILED")
        
    print("\nNext steps:")
    print("- If test passed: Proceed to implement Downloader Agent")
    print("- If test failed: Check error messages and fix issues")

if __name__ == "__main__":
    asyncio.run(main())