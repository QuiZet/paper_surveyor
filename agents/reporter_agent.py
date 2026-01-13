#!/usr/bin/env python3
"""
Reporter Agent - Generates reports and visualizations
"""
import json
from typing import Dict, List, Optional
from datetime import datetime
from pathlib import Path
from agents.base_agent import BaseAgent

class ReporterAgent(BaseAgent):
    """Agent responsible for generating reports and summaries"""
    
    def __init__(self, name: str = "ReporterAgent", config: Dict = None):
        super().__init__(name, config)
        self.formats = config.get("formats", ["markdown", "json"]) if config else ["markdown", "json"]
        
    async def execute(self, input_data: Dict) -> Dict:
        """
        Generate reports from analysis results
        
        Args:
            input_data: Dict with keys:
                - papers: List of scored and ranked papers
                - profile: Research profile dict
                - download_manifest: Download results (optional)
                
        Returns:
            Dict with report paths and statistics
        """
        papers = input_data["papers"]
        profile = input_data["profile"]
        download_manifest = input_data.get("download_manifest")
        
        self.logger.info(f"Generating reports for {len(papers)} papers")
        
        # Generate statistics
        stats = self.generate_statistics(papers, profile, download_manifest)
        
        # Generate reports in requested formats
        reports = {}
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        if "markdown" in self.formats:
            md_path = self.generate_markdown_report(papers, profile, stats, timestamp)
            reports["markdown"] = str(md_path)
            
        if "json" in self.formats:
            json_path = self.generate_json_report(papers, profile, stats, timestamp)
            reports["json"] = str(json_path)
            
        if "csv" in self.formats:
            csv_path = self.generate_csv_report(papers, profile, timestamp)
            reports["csv"] = str(csv_path)
        
        # Generate reading list
        reading_list_path = self.generate_reading_list(papers, profile, timestamp)
        reports["reading_list"] = str(reading_list_path)
        
        # Save summary
        summary = {
            "profile_id": profile["profile_id"],
            "conference": papers[0].get("conference") if papers else "Unknown",
            "year": papers[0].get("year") if papers else "Unknown",
            "timestamp": timestamp,
            "statistics": stats,
            "reports": reports
        }
        
        self.save_results(summary, f"report_summary_{timestamp}.json", profile["profile_id"])
        
        self.logger.info(f"Reports generated: {', '.join(reports.keys())}")
        self.update_state(processed_items=len(reports))
        
        return summary
    
    def generate_statistics(self, papers: List[Dict], profile: Dict, 
                           download_manifest: Optional[Dict]) -> Dict:
        """
        Generate statistics from paper analysis
        
        Args:
            papers: List of analyzed papers
            profile: Research profile
            download_manifest: Download results
            
        Returns:
            Statistics dictionary
        """
        stats = {
            "total_papers": len(papers),
            "categories": {},
            "score_distribution": {},
            "recommendations": {},
            "downloads": {}
        }
        
        # Category counts
        for paper in papers:
            category = paper.get("category", "unknown")
            stats["categories"][category] = stats["categories"].get(category, 0) + 1
            
            recommendation = paper.get("recommendation", "unknown")
            stats["recommendations"][recommendation] = stats["recommendations"].get(recommendation, 0) + 1
        
        # Score distribution
        score_ranges = [(0, 0.4, "low"), (0.4, 0.6, "medium"), 
                       (0.6, 0.8, "high"), (0.8, 1.01, "very_high")]
        
        for min_score, max_score, label in score_ranges:
            count = sum(1 for p in papers 
                       if min_score <= p.get("final_score", 0) < max_score)
            stats["score_distribution"][label] = count
        
        # Download statistics
        if download_manifest:
            stats["downloads"]["total_downloaded"] = download_manifest.get("downloaded", 0)
            stats["downloads"]["failed"] = download_manifest.get("failed", 0)
            stats["downloads"]["threshold_used"] = download_manifest.get("threshold", 0)
        
        # Top keywords found
        keywords_found = {}
        for paper in papers[:50]:  # Check top 50 papers
            for kw in profile["keywords"]["primary"]:
                if kw.lower() in f"{paper.get('title', '')} {paper.get('abstract', '')}".lower():
                    keywords_found[kw] = keywords_found.get(kw, 0) + 1
        
        stats["top_keywords_found"] = dict(sorted(keywords_found.items(), 
                                                 key=lambda x: x[1], 
                                                 reverse=True)[:10])
        
        return stats
    
    def generate_markdown_report(self, papers: List[Dict], profile: Dict, 
                                stats: Dict, timestamp: str) -> Path:
        """
        Generate markdown report
        
        Args:
            papers: List of papers
            profile: Research profile
            stats: Statistics
            timestamp: Timestamp string
            
        Returns:
            Path to markdown file
        """
        report = []
        
        # Header
        report.append(f"# Research Paper Analysis Report")
        report.append(f"**Profile:** {profile['name']}")
        report.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report.append(f"**Conference:** {papers[0].get('conference', 'N/A')} {papers[0].get('year', '')}")
        report.append("")
        
        # Executive Summary
        report.append("## Executive Summary")
        report.append(f"- **Total Papers Analyzed:** {stats['total_papers']}")
        report.append(f"- **Highly Relevant:** {stats['categories'].get('high', 0)}")
        report.append(f"- **Medium Relevance:** {stats['categories'].get('medium', 0)}")
        report.append(f"- **Low Relevance:** {stats['categories'].get('low', 0)}")
        report.append(f"- **Excluded:** {stats['categories'].get('excluded', 0)}")
        
        if stats.get('downloads'):
            report.append(f"- **Papers Downloaded:** {stats['downloads']['total_downloaded']}")
        report.append("")
        
        # Research Focus
        report.append("## Research Focus")
        report.append(f"{profile['description']}")
        report.append("")
        report.append("### Primary Keywords")
        report.append(", ".join(profile['keywords']['primary']))
        report.append("")
        
        # Top Keywords Found
        if stats.get('top_keywords_found'):
            report.append("## Top Keywords Found")
            for kw, count in stats['top_keywords_found'].items():
                report.append(f"- **{kw}:** {count} papers")
            report.append("")
        
        # Highly Relevant Papers
        high_papers = [p for p in papers if p.get('category') == 'high']
        if high_papers:
            report.append("## Highly Relevant Papers (Must Read)")
            report.append("")
            
            for i, paper in enumerate(high_papers[:20], 1):  # Top 20
                report.append(f"### {i}. {paper.get('title', 'Untitled')}")
                
                if paper.get('authors'):
                    authors = ", ".join(paper['authors'][:5])
                    if len(paper['authors']) > 5:
                        authors += ", et al."
                    report.append(f"**Authors:** {authors}")
                
                report.append(f"**Score:** {paper.get('final_score', 0):.3f}")
                
                if paper.get('analysis', {}).get('key_contributions'):
                    report.append(f"**Key Contributions:** {paper['analysis']['key_contributions']}")
                
                if paper.get('analysis', {}).get('scalability'):
                    report.append(f"**Scalability Assessment:** {paper['analysis']['scalability']}")
                
                if paper.get('pdf_url'):
                    report.append(f"**PDF:** [{paper['pdf_url']}]({paper['pdf_url']})")
                
                if paper.get('local_path'):
                    report.append(f"**Local File:** {paper['local_path']}")
                
                report.append("")
        
        # Medium Relevance Papers
        medium_papers = [p for p in papers if p.get('category') == 'medium']
        if medium_papers:
            report.append("## Medium Relevance Papers (Should Read)")
            report.append("")
            
            for i, paper in enumerate(medium_papers[:15], 1):  # Top 15
                report.append(f"- **{paper.get('title', 'Untitled')}**")
                report.append(f"  - Score: {paper.get('final_score', 0):.3f}")
                
                if paper.get('recommendation'):
                    report.append(f"  - Recommendation: {paper['recommendation']}")
            report.append("")
        
        # Statistics Section
        report.append("## Detailed Statistics")
        report.append("")
        report.append("### Score Distribution")
        for range_label, count in stats['score_distribution'].items():
            report.append(f"- {range_label}: {count} papers")
        report.append("")
        
        # Footer
        report.append("---")
        report.append(f"*Generated by Research Paper Discovery & Analysis System*")
        
        # Save report
        output_path = self.results_dir / profile['profile_id'] / f"report_{timestamp}.md"
        output_path.parent.mkdir(exist_ok=True, parents=True)
        
        with open(output_path, 'w') as f:
            f.write("\n".join(report))
        
        self.logger.info(f"Markdown report saved to {output_path}")
        return output_path
    
    def generate_json_report(self, papers: List[Dict], profile: Dict, 
                           stats: Dict, timestamp: str) -> Path:
        """
        Generate JSON report
        
        Args:
            papers: List of papers
            profile: Research profile
            stats: Statistics
            timestamp: Timestamp string
            
        Returns:
            Path to JSON file
        """
        report = {
            "metadata": {
                "profile_id": profile["profile_id"],
                "profile_name": profile["name"],
                "generated_at": datetime.now().isoformat(),
                "conference": papers[0].get("conference") if papers else None,
                "year": papers[0].get("year") if papers else None
            },
            "statistics": stats,
            "high_relevance_papers": [
                {
                    "title": p.get("title"),
                    "authors": p.get("authors", []),
                    "score": p.get("final_score"),
                    "analysis": p.get("analysis", {}),
                    "pdf_url": p.get("pdf_url"),
                    "local_path": p.get("local_path")
                }
                for p in papers if p.get("category") == "high"
            ][:20],
            "medium_relevance_papers": [
                {
                    "title": p.get("title"),
                    "score": p.get("final_score"),
                    "recommendation": p.get("recommendation")
                }
                for p in papers if p.get("category") == "medium"
            ][:30]
        }
        
        output_path = self.results_dir / profile["profile_id"] / f"report_{timestamp}.json"
        output_path.parent.mkdir(exist_ok=True, parents=True)
        
        with open(output_path, 'w') as f:
            json.dump(report, f, indent=2, default=str)
        
        self.logger.info(f"JSON report saved to {output_path}")
        return output_path
    
    def generate_csv_report(self, papers: List[Dict], profile: Dict, timestamp: str) -> Path:
        """
        Generate CSV report
        
        Args:
            papers: List of papers
            profile: Research profile
            timestamp: Timestamp string
            
        Returns:
            Path to CSV file
        """
        import csv
        
        output_path = self.results_dir / profile["profile_id"] / f"papers_{timestamp}.csv"
        output_path.parent.mkdir(exist_ok=True, parents=True)
        
        with open(output_path, 'w', newline='') as f:
            writer = csv.writer(f)
            
            # Header
            writer.writerow([
                "Rank", "Title", "Authors", "Score", "Category", 
                "Recommendation", "PDF URL", "Local Path"
            ])
            
            # Data
            for paper in papers:
                writer.writerow([
                    paper.get("rank", ""),
                    paper.get("title", ""),
                    "; ".join(paper.get("authors", [])),
                    f"{paper.get('final_score', 0):.3f}",
                    paper.get("category", ""),
                    paper.get("recommendation", ""),
                    paper.get("pdf_url", ""),
                    paper.get("local_path", "")
                ])
        
        self.logger.info(f"CSV report saved to {output_path}")
        return output_path
    
    def generate_reading_list(self, papers: List[Dict], profile: Dict, timestamp: str) -> Path:
        """
        Generate prioritized reading list
        
        Args:
            papers: List of papers
            profile: Research profile
            timestamp: Timestamp string
            
        Returns:
            Path to reading list file
        """
        reading_list = []
        
        reading_list.append(f"# Prioritized Reading List")
        reading_list.append(f"Profile: {profile['name']}")
        reading_list.append(f"Generated: {datetime.now().strftime('%Y-%m-%d')}")
        reading_list.append("")
        
        # Must read papers
        must_read = [p for p in papers if p.get("action") == "must_read"][:10]
        if must_read:
            reading_list.append("## MUST READ (Top Priority)")
            for i, paper in enumerate(must_read, 1):
                reading_list.append(f"{i}. {paper.get('title', 'Untitled')} (Score: {paper.get('final_score', 0):.2f})")
            reading_list.append("")
        
        # Should read papers
        should_read = [p for p in papers if p.get("action") == "should_read"][:15]
        if should_read:
            reading_list.append("## SHOULD READ (Medium Priority)")
            for i, paper in enumerate(should_read, 1):
                reading_list.append(f"{i}. {paper.get('title', 'Untitled')} (Score: {paper.get('final_score', 0):.2f})")
            reading_list.append("")
        
        # Optional papers
        optional = [p for p in papers if p.get("action") == "optional_read"][:10]
        if optional:
            reading_list.append("## OPTIONAL READ (Low Priority)")
            for i, paper in enumerate(optional, 1):
                reading_list.append(f"{i}. {paper.get('title', 'Untitled')} (Score: {paper.get('final_score', 0):.2f})")
        
        output_path = self.results_dir / profile["profile_id"] / f"reading_list_{timestamp}.md"
        output_path.parent.mkdir(exist_ok=True, parents=True)
        
        with open(output_path, 'w') as f:
            f.write("\n".join(reading_list))
        
        self.logger.info(f"Reading list saved to {output_path}")
        return output_path