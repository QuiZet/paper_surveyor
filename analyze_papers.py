#!/usr/bin/env python3
"""
Research Paper Analysis Tool
Main entry point for analyzing conference papers
"""
import argparse
import asyncio
import sys
from pathlib import Path

# Import the modular pipeline
from run_modular_pipeline import run_modular_pipeline
from conferences.conference_factory import ConferenceFactory


def main():
    parser = argparse.ArgumentParser(
        description="Analyze academic conference papers for relevance to your research",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Analyze AAMAS 2025 papers with default profile
  %(prog)s AAMAS 2025
  
  # Analyze NeurIPS 2023 with custom profile
  %(prog)s NeurIPS 2023 --profile my_research_profile
  
  # List available conferences
  %(prog)s --list-conferences
  
  # Show available profiles
  %(prog)s --list-profiles
        """
    )
    
    # Positional arguments
    parser.add_argument(
        "conference",
        nargs="?",
        help="Conference name (e.g., AAMAS, NeurIPS, ICML)"
    )
    parser.add_argument(
        "year",
        nargs="?",
        type=int,
        help="Conference year (e.g., 2025, 2024)"
    )
    
    # Optional arguments
    parser.add_argument(
        "--profile",
        default="scalable_multiagent_systems",
        help="Research profile to use (default: scalable_multiagent_systems)"
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Limit number of papers to analyze (for testing)"
    )
    parser.add_argument(
        "--list-conferences",
        action="store_true",
        help="List supported conferences"
    )
    parser.add_argument(
        "--list-profiles",
        action="store_true",
        help="List available research profiles"
    )
    
    args = parser.parse_args()
    
    # Handle list commands
    if args.list_conferences:
        print("Supported Conferences:")
        for conf in ConferenceFactory.list_conferences():
            print(f"  - {conf}")
        sys.exit(0)
    
    if args.list_profiles:
        print("Available Research Profiles:")
        profiles_dir = Path("profiles")
        for profile_file in profiles_dir.glob("*.json"):
            print(f"  - {profile_file.stem}")
        sys.exit(0)
    
    # Check required arguments
    if not args.conference or not args.year:
        parser.error("Conference and year are required unless using --list options")
    
    # Validate conference
    if not ConferenceFactory.is_supported(args.conference):
        print(f"Error: Conference '{args.conference}' is not supported")
        print(f"Supported conferences: {', '.join(ConferenceFactory.list_conferences())}")
        sys.exit(1)
    
    # Check profile exists
    profile_path = Path(f"profiles/{args.profile}.json")
    if not profile_path.exists():
        print(f"Error: Profile '{args.profile}' not found")
        print(f"Available profiles in profiles/:")
        for p in Path("profiles").glob("*.json"):
            print(f"  - {p.stem}")
        sys.exit(1)
    
    # Run the analysis
    print(f"Starting analysis of {args.conference} {args.year} papers")
    print(f"Using profile: {args.profile}")
    if args.limit:
        print(f"Limiting to {args.limit} papers")
    print("-" * 60)
    
    try:
        success = asyncio.run(run_modular_pipeline(
            args.conference,
            args.year,
            args.profile,
            args.limit
        ))
        
        if success:
            print("\n✅ Analysis completed successfully!")
            print(f"Check results in: results/{args.profile}/")
        else:
            print("\n❌ Analysis failed. Check logs for details.")
            sys.exit(1)
            
    except KeyboardInterrupt:
        print("\n\nAnalysis interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()