# Sourcing News Pipeline

**Fast, cheap, and robust daily/weekly news aggregation for Global Sourcing Teams**

Automated intelligence briefing for plastics, containers, trays, and freight markets. Combines local LLMs with minimal API usage to stay cost-effective while delivering polished summaries.

---

## 🎯 What It Does

1. **Ingests** 600+ items from RSS feeds and market APIs
2. **Deduplicates** using hash-based + embedding similarity → ~60 unique clusters
3. **Ranks** by relevance for Plastics/Containers/Trays Sourcing (USA/China focus)
4. **Summarizes** using local models (map) + OpenAI (reduce) for pennies per run
5. **Fetches market data** (crude oil, resin PPI, freight indices) with 7-day deltas
6. **Generates HTML email** ready to paste into Outlook

**Output:** `out/newsletter.html` + `out/newsletter.txt`

---

## 💰 Cost-Optimized Architecture

### Local Models (Free)
- **Embeddings:** bge-small-en-v1.5 (384-dim, fast CPU inference)
- **Summarization:** Llama-3.1-8B via Ollama (map step, 20 articles)
- **Deduplication:** Cosine similarity clustering

### API (Minimal Spend)
- **OpenAI GPT-4o-mini:** Single call to polish ~20 abstracts → Top 10 bullets
- **Cost per run:** < $0.05 (3-6k tokens)

Total pipeline: **~$0.05/run** or **~$1.50/month** for daily briefings.

---

## 📊 Data Sources

### News & Industry Intelligence
- Chemical & Engineering News (C&EN)
- PlasticsToday
- RecyclingToday (plastics focus)
- ManufacturingDive
- PackagingDigest

### Market Indicators
- **EIA:** Brent/WTI crude oil (daily)
- **FRED:** PPI Plastics & Containers (monthly)
- **FBX/WCI:** Ocean freight indices (requires API/scraping)

---

## 🚀 Quick Start

### 1. Install Dependencies

```bash
# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # or `venv\Scripts\activate` on Windows

# Install packages
pip install -r requirements.txt
```

### 2. Set Up API Keys

```bash
# Copy example env file
cp .env.example .env

# Edit .env and add your keys:
# - EIA_API_KEY (https://www.eia.gov/opendata/register.php)
# - FRED_API_KEY (https://fred.stlouisfed.org/docs/api/api_key.html)
# - OPENAI_API_KEY (https://platform.openai.com/api-keys)
```

### 3. Install Ollama (Optional, for Local Summarization)

```bash
# macOS/Linux
curl -fsSL https://ollama.com/install.sh | sh

# Pull model
ollama pull llama3.1:8b

# Verify
ollama list
```

If you skip this step, the pipeline will use fallback summarization (truncated text).

### 4. Run the Pipeline

```bash
# Basic run
python src/main.py

# With options
python src/main.py --config config/feeds.yaml --top-n 20 --debug

# Without local LLM (uses truncation)
python src/main.py --no-local-summary

# Without OpenAI (uses fallback ranking)
python src/main.py --no-openai
```

### 5. View Results

Open `out/newsletter.html` in a browser or paste into Outlook email.

---

## 📁 Project Structure

```
sourcing-news-bot/
├── config/
│   ├── feeds.yaml          # RSS feeds and keyword filters
│   └── series.yaml         # EIA/FRED series configurations
├── src/
│   ├── main.py             # Orchestrator (run this)
│   ├── ingest_feeds.py     # RSS fetching & normalization
│   ├── dedupe.py           # Hybrid deduplication
│   ├── rank.py             # BM25 + embedding ranking
│   ├── summarize.py        # Local LLM + OpenAI reduce
│   ├── markets.py          # Market data fetching
│   ├── email_render.py     # HTML/text rendering
│   ├── models_local.py     # Embedding helpers
│   └── utils.py            # Common utilities
├── templates/
│   └── email.html.j2       # Jinja2 email template
├── out/
│   ├── newsletter.html     # Generated HTML (output)
│   └── newsletter.txt      # Plain text version
├── requirements.txt
├── .env.example
└── README.md
```

---

## 🛠️ Configuration

### `config/feeds.yaml`

```yaml
rss:
  - https://cen.acs.org/rss.html
  - https://www.recyclingtoday.com/rss/
  - https://www.plasticstoday.com/rss.xml

allow_terms:
  - resin
  - polyethylene
  - PP
  - PVC
  - freight
  - China
  - tariff
  # ... add your focus keywords

deny_terms:
  - medical device recall
  - consumer gadget
  # ... add noise terms to exclude

regions:
  - USA
  - China
  - Mexico
  - Vietnam
```

### `config/series.yaml`

Define EIA/FRED series IDs for market indicators. Pre-configured with:
- Brent/WTI crude oil
- Propane
- PPI Plastics & Containers

---

## 📈 Customization

### Add New RSS Feeds

Edit `config/feeds.yaml` and add URLs to the `rss:` list.

### Adjust Relevance Scoring

Modify weights in `src/rank.py`:

```python
score = 0.4 * bm25_score + 0.4 * embedding_score + 0.2 * keyword_boost
```

### Change LLM Models

**Local:**
```bash
# Use different Ollama model
python src/main.py  # Edit src/summarize.py, model="mistral:7b"
```

**OpenAI:**
```python
# In src/summarize.py
openai_reduce(abstracts, api_model="gpt-4")  # More expensive but higher quality
```

### Embedding Model

```python
# In src/models_local.py
get_embedder("sentence-transformers/all-MiniLM-L6-v2")  # Smaller/faster
get_embedder("BAAI/bge-large-en-v1.5")  # Larger/better quality
```

---

## 🔧 Command-Line Options

```bash
python src/main.py --help
```

**Options:**
- `--config PATH`: Config file path (default: `config/feeds.yaml`)
- `--top-n N`: Number of articles to summarize (default: 20)
- `--debug`: Enable verbose logging
- `--no-local-summary`: Skip local LLM, use text truncation
- `--no-openai`: Skip OpenAI API, use fallback reduce

---

## 🚨 Troubleshooting

### "No items fetched from RSS feeds"
- Check internet connection
- Verify RSS URLs in `config/feeds.yaml` are accessible
- Some feeds may have rate limits or require user agents

### "OPENAI_API_KEY not found"
- Ensure `.env` file exists (copy from `.env.example`)
- Check key is valid at https://platform.openai.com/api-keys
- Load environment: `export $(cat .env | xargs)` (Linux/Mac)

### "Ollama not available"
- Install Ollama: https://ollama.com
- Pull model: `ollama pull llama3.1:8b`
- Or run with `--no-local-summary` flag

### "Error downloading model"
- First run downloads ~200MB embedding model
- Check disk space and internet connection
- Model caches in `~/.cache/torch/sentence_transformers/`

---

## 🎨 Email Template Customization

Edit `templates/email.html.j2` to match your brand:

- Change color scheme (CSS in `<style>` section)
- Add company logo
- Modify section order
- Adjust formatting

Template variables:
- `{{ generated_at }}`: Current date
- `{{ bullets }}`: List of news items
- `{{ markets }}`: Market data rows
- `{{ top_n }}`: Number of stories

---

## 📅 Scheduling (Optional)

### Linux/Mac (cron)

```bash
# Run daily at 7 AM
0 7 * * * cd /path/to/sourcing-news-bot && /path/to/venv/bin/python src/main.py
```

### Windows (Task Scheduler)

1. Open Task Scheduler
2. Create Basic Task
3. Trigger: Daily at 7:00 AM
4. Action: Start program
   - Program: `C:\path\to\venv\Scripts\python.exe`
   - Arguments: `src/main.py`
   - Start in: `C:\path\to\sourcing-news-bot`

### Docker (Optional)

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["python", "src/main.py"]
```

---

## 📊 Performance Benchmarks

**Tested on:** MacBook Pro M1, 16GB RAM

| Stage | Time | Notes |
|-------|------|-------|
| RSS Fetch | 5-15s | Depends on feed count & network |
| Deduplication | 2-3s | 600 items → 60 unique |
| Ranking | 1-2s | BM25 + embeddings |
| Local Summarization | 60-120s | 20 articles @ ~3-6s each (Llama 8B) |
| OpenAI Polish | 5-10s | Single API call |
| **Total** | **~2-3 min** | End-to-end |

**Cost:** $0.03-0.05 per run (OpenAI only, local models free)

---

## 🤝 Contributing

This is a production-ready template. Customize for your needs:

1. Add vendor/supplier-specific RSS feeds
2. Integrate internal pricing databases
3. Connect to Freightos/Drewry APIs with credentials
4. Add Slack/Teams notifications
5. Build a web dashboard (Flask/Streamlit)

---

## 📝 License

MIT License - Free to use, modify, and distribute.

---

## 🙏 Acknowledgments

**Data Sources:**
- EIA (U.S. Energy Information Administration)
- FRED (Federal Reserve Economic Data)
- C&EN, PlasticsToday, RecyclingToday, and other industry publishers

**Technologies:**
- Sentence-Transformers (UKPLab)
- Ollama (local LLM runtime)
- OpenAI API
- feedparser, rank-bm25, HDBSCAN

---

## 📧 Support

For questions or issues:
1. Check troubleshooting section above
2. Review logs with `--debug` flag
3. Open an issue in your repo

**Happy sourcing!** 🚢📦
