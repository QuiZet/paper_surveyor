# 📁 Results Location Guide

## Where to Find Your Analysis Results

After the pipeline completes, all results will be saved in organized directories. Here's where to find everything:

### 📂 Main Results Directory
```
results/scalable_multiagent_systems/
```

### 📄 Key Files to Check

#### 1. **Main Analysis Report** (MOST IMPORTANT)
```bash
# Markdown report with all findings
results/scalable_multiagent_systems/report_*.md

# Open with:
cat results/scalable_multiagent_systems/report_*.md
```

#### 2. **Prioritized Reading List**
```bash
# Your personalized reading list
results/scalable_multiagent_systems/reading_list_*.md

# View with:
cat results/scalable_multiagent_systems/reading_list_*.md
```

#### 3. **Detailed JSON Data**
```bash
# Complete analysis data
results/scalable_multiagent_systems/similarity_scores_*.json
results/scalable_multiagent_systems/analyzed_papers_*.json
```

#### 4. **CSV Export** (for spreadsheet analysis)
```bash
# If generated
results/scalable_multiagent_systems/papers_*.csv
```

### 📥 Downloaded Papers
```bash
# High relevance papers
papers/scalable_multiagent_systems/high_relevance/

# Medium relevance papers  
papers/scalable_multiagent_systems/medium_relevance/
```

### 🔍 How to View Results

#### Quick Commands:
```bash
# View latest report
ls -t results/scalable_multiagent_systems/report_*.md | head -1 | xargs cat

# View reading list
ls -t results/scalable_multiagent_systems/reading_list_*.md | head -1 | xargs cat

# Count papers by category
grep -c "high\|medium\|low" results/scalable_multiagent_systems/similarity_scores_*.json

# List downloaded PDFs
ls papers/scalable_multiagent_systems/high_relevance/*.pdf 2>/dev/null | wc -l
```

### 📊 Understanding the Results

#### Report Structure:
1. **Executive Summary** - Overview of findings
2. **Highly Relevant Papers** - Must-read papers with scores > 0.8
3. **Medium Relevance Papers** - Should-read papers with scores 0.6-0.8
4. **Statistics** - Analysis metrics and distribution

#### Score Interpretation:
- **0.8-1.0**: Highly relevant to scalable multi-agent systems
- **0.6-0.8**: Relevant with some aspects matching
- **0.4-0.6**: Marginally relevant
- **< 0.4**: Not relevant

### 🚀 Next Steps After Analysis

1. **Review the markdown report** for detailed findings
2. **Check the reading list** for prioritized papers
3. **Download PDFs** of high-relevance papers if needed
4. **Export to CSV** for further analysis in Excel/Google Sheets

### 💡 Tips

- Files are timestamped (YYYYMMDD_HHMMSS format)
- Most recent files have the latest timestamp
- The markdown report is the most human-readable format
- JSON files contain complete data for programmatic access

### 🔄 Re-running Analysis

To analyze more conferences or update results:
```bash
# For a specific conference
python main.py --profile scalable_multiagent_systems --conference ICML --year 2024

# For all conferences in profile
python main.py --profile scalable_multiagent_systems
```

### 📈 Monitoring Progress

While running, check progress with:
```bash
# Check latest log
tail -f pipeline_output.log

# Count analyzed papers
ls results/scalable_multiagent_systems/*.json | xargs wc -l
```