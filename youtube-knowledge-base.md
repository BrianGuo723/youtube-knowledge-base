---
name: youtube-knowledge-base
description: Ingest YouTube channels into searchable local knowledge bases and query them. Use when users want to index a YouTube channel, search video transcripts, find insights across channels, or mine ideas from YouTube content.
allowed-tools: Bash(python3:*), Bash(qmd:*)
---

# YouTube Knowledge Base

Ingest YouTube channels into local markdown transcripts and search them with QMD hybrid search.

## Prerequisites

Check that everything is installed:

!`python3 -c "import requests, dotenv; print('Python deps: OK')" 2>/dev/null || echo "Run: pip install -r requirements.txt"`
!`qmd status 2>/dev/null | head -3 || echo "QMD not installed. Run: npm install -g @tobilu/qmd"`

## Ingest a Channel

```bash
python3 ingest.py "https://www.youtube.com/@ChannelName" --since YYYY-MM-DD
```

- `--since` controls how far back to fetch (required)
- Re-running is safe — skips already-downloaded transcripts
- Creates `data/<channel>/transcripts/*.md` with YAML frontmatter
- Auto-creates a QMD collection and generates vector embeddings

## Search

```bash
# Search all indexed channels
qmd query "your question here"

# Search a specific channel
qmd query -c <collection-name> "your question here"

# List available collections
qmd collection list
```

QMD uses hybrid search: BM25 keywords + vector similarity + LLM re-ranking.

### Query Tips

- **Keyword search:** Use exact terms, names, numbers — `"$500 startup cost"`
- **Semantic search:** Ask natural questions — `"how to validate a business idea without spending money"`
- **Cross-channel:** Omit `-c` flag to search across all indexed channels at once

## Environment

API keys must be set in `.env` at the project root:

```
YOUTUBE_API_KEY=...
TRANSCRIPT_API_KEY=...
```

## Common Tasks

| User says | What to do |
|-----------|------------|
| "Index/ingest [channel]" | Run `python3 ingest.py "https://www.youtube.com/@handle" --since 2024-01-01` |
| "Search for [topic]" | Run `qmd query "topic"` |
| "Search [channel] for [topic]" | Run `qmd query -c channel "topic"` |
| "What channels are indexed?" | Run `qmd collection list` |
| "Update [channel]" | Re-run ingest.py — it picks up new videos automatically |
