# Research Paper Discovery & Analysis System

An intelligent multi-agent system for automatically discovering, analyzing, and filtering academic papers from conferences based on customizable research profiles.

## Features

- **Multi-Conference Support**: Modular architecture with conference-specific scrapers (AAMAS, NeurIPS, etc.)
- **Two-Pass Analysis**: Efficient screening followed by deep PDF analysis
- **AI-Powered Relevance Scoring**: Uses Google Gemini 2.5 Flash for paper analysis
- **Automatic PDF Download**: Smart URL pattern matching with fallback strategies
- **Reference Extraction**: Discovers relevant papers from bibliographies
- **Comprehensive Reports**: Markdown, JSON, and reading list outputs

## Quick Start

### 1. Setup Environment

```bash
conda create -n research_agent python=3.10
conda activate research_agent
pip install -r requirements.txt
```

### 2. Configure API Key

Create a `.env` file with your OpenRouter API key:
```
OPENROUTER_API_KEY=your_key_here
```

### 3. Run Analysis

```bash
# Analyze AAMAS 2025 papers
python run_modular_pipeline.py AAMAS 2025

# Analyze NeurIPS 2023 papers
python run_modular_pipeline.py NeurIPS 2023 --profile your_profile
```

## Project Structure

```
researcher_agent/
├── agents/                      # Core agent modules
│   ├── analyzer_agent.py        # AI-powered paper analysis
│   ├── deep_analyzer_agent.py   # Two-pass analysis with PDF reading
│   ├── downloader_agent.py      # PDF download with retry logic
│   ├── similarity_agent.py      # Similarity scoring
│   └── reporter_agent.py        # Report generation
│
├── conferences/                  # Conference-specific scrapers
│   ├── base/                    # Base conference class
│   ├── aamas/                   # AAMAS scraper
│   ├── neurips/                 # NeurIPS scraper  
│   └── conference_factory.py    # Conference manager
│
├── profiles/                     # Research profiles
│   └── scalable_multiagent_systems.json
│
├── results/                      # Analysis outputs
├── papers/                       # Downloaded PDFs
└── run_modular_pipeline.py      # Main entry point
```

## Research Profiles

Profiles define your research interests and are stored in `profiles/`. Example:

```json
{
  "profile_id": "scalable_multiagent_systems",
  "name": "Scalable Multi-Agent Systems",
  "description": "Research on dynamic agent populations...",
  "keywords": {
    "primary": ["scalable multi-agent", "MARL", "zero-shot coordination"],
    "secondary": ["decentralized execution", "mean field games"]
  },
  "thresholds": {
    "high_relevance": 0.85,
    "medium_relevance": 0.65,
    "auto_download": 0.70
  }
}
```

## Adding New Conferences

1. Create a new directory in `conferences/`
2. Implement a scraper inheriting from `ConferenceBase`
3. Register in `conference_factory.py`

Example:
```python
class YourConferenceScraper(ConferenceBase):
    def get_base_url(self) -> str:
        return "https://conference-site.org/"
    
    def get_pdf_url_patterns(self, paper: Dict) -> List[str]:
        # Return list of possible PDF URLs
        pass
```

## API Usage

The system uses Google Gemini 2.5 Flash through OpenRouter:
- **Model**: `google/gemini-2.5-flash`
- **Cost**: ~$0.01 per 100 papers
- **Rate Limit**: 10 papers/second

## Results

After analysis, find your results in:
- `results/{profile_name}/report_*.md` - Human-readable report
- `results/{profile_name}/reading_list_*.md` - Prioritized papers
- `papers/{profile_name}/` - Downloaded PDFs organized by relevance

## Performance

Test with 100 AAMAS 2025 papers:
- **Time**: ~8 minutes
- **API Calls**: 100
- **Success Rate**: 100%
- **PDFs Downloaded**: 3/3 successful

## License

MIT License - See LICENSE file for details

## Contributing

Pull requests welcome! Please see CONTRIBUTING.md for guidelines.

## Support

For issues or questions, please open a GitHub issue.