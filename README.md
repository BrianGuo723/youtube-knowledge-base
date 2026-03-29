# YouTube Knowledge Base

Turn any YouTube channel into a searchable local knowledge base. Ingest transcripts, search with AI-powered hybrid search (BM25 + vector + LLM re-ranking).

Built for builders, researchers, and anyone who learns from YouTube but doesn't have time to rewatch 500 videos.

## How It Works

1. **Ingest** — Point at a YouTube channel, the script fetches all video transcripts and saves them as structured markdown files
2. **Search** — Use [QMD](https://github.com/tobilu/qmd) (Quick Markdown Search) to query across all transcripts with hybrid search

No server, no database, no account needed. Everything runs locally.

## Quick Start

### Prerequisites

- Python 3.10+
- [QMD](https://github.com/tobilu/qmd) — `npm install -g @tobilu/qmd`
- A [YouTube Data API key](#youtube-data-api-key)
- A [transcriptapi.com API key](#transcriptapicom-key)

### Setup

```bash
git clone https://github.com/BrianGuo723/youtube-knowledge-base.git
cd youtube-knowledge-base
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your API keys
```

> **Tip:** If you're using Claude Code, just paste this README into a conversation and ask it to set everything up for you — it'll walk through the API keys, install dependencies, and run your first ingestion.

### Ingest a Channel

```bash
python3 ingest.py "https://www.youtube.com/@StarterStory" --since 2024-01-01
```

This will:
- Resolve the channel handle to a channel ID
- Fetch all videos published after the `--since` date
- Download transcripts via transcriptapi.com
- Save as markdown files with YAML frontmatter to `data/<channel>/transcripts/`
- Create a QMD collection and generate vector embeddings

Re-running is safe — it skips already-downloaded transcripts.

### Search

```bash
# Search across all indexed channels
qmd query "solo SaaS business ideas under $1000 to start"

# Search a specific channel
qmd query -c starterstory "how to start a business with no money"
```

QMD uses hybrid search: BM25 keyword matching + vector similarity + LLM re-ranking. Search by exact terms or by meaning.

## Getting Your API Keys

### YouTube Data API Key

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project (or use an existing one)
3. Enable the **YouTube Data API v3** (APIs & Services > Library > search "YouTube Data API v3")
4. Go to **Credentials** > **Create Credentials** > **API Key**
5. Copy the key into your `.env` file as `YOUTUBE_API_KEY`

### transcriptapi.com Key

1. Go to [transcriptapi.com](https://transcriptapi.com)
2. Sign up and get your API key from the dashboard
3. Copy the key into your `.env` file as `TRANSCRIPT_API_KEY`

## What Gets Created

```
data/
└── starterstory/
    ├── videos.csv              # Video metadata (title, URL, date)
    └── transcripts/
        ├── How_I_Built_a_1M_Business.md
        ├── Side_Hustle_That_Makes_10K_Month.md
        └── ...
```

Each transcript file has YAML frontmatter:

```yaml
---
title: "How I Built a $1M Business"
channel: starter-story
url: https://www.youtube.com/watch?v=abc123
published: 2024-03-15
---

[full transcript text]
```

## Use with Claude Code / Codex

This is where it gets powerful. Once you've ingested a few channels, the transcripts become local context that AI coding agents can reason over.

### Install as a Claude Code Skill

Copy the skill file into your Claude Code skills directory:

```bash
cp youtube-knowledge-base.md ~/.claude/skills/
```

Now Claude Code can ingest channels and search your knowledge base directly in conversation — just ask:

```
> "Ingest the Starter Story YouTube channel from 2024 onwards"
> "Search my knowledge base for solo businesses that make $10K/month"
> "What channels do I have indexed?"
```

### With QMD Skill

Install the [QMD skill](https://github.com/tobilu/qmd) for even richer search capabilities. Claude can then search your knowledge base directly:

```
> "Search my Starter Story knowledge base for businesses that started with under $500"
> "What pricing strategies do Starter Story founders use? Find examples of freemium vs paid-from-day-one."
> "Find all mentions of newsletter businesses across my indexed channels"
```

**With Codex or any agent that reads local files**, the `data/` folder is just markdown — any tool that can read files can use it as context. Point your agent at `data/<channel>/transcripts/` and it has the full knowledge of that channel.

**Why this matters:** Instead of pasting YouTube links or summarising videos manually, you build a persistent, searchable knowledge layer that your AI tools can tap into any time. The more channels you index, the richer the context becomes.

## Example Use Cases

- **Idea mining:** "What business ideas have been mentioned that cost under $500 to start?"
- **Research:** "What does this creator think about AI wrappers?"
- **Learning:** "Summarise all advice about pricing strategy across channels"
- **Competitive analysis:** "Compare bootstrapped vs funded founders across all indexed channels"

## Limitations

- Transcripts depend on YouTube auto-captions or creator-uploaded captions. Some videos (music, highly visual content) won't have transcripts.
- YouTube Data API has a daily quota (~10,000 units). Very large channels may need multiple days to fully ingest.
- transcriptapi.com occasionally times out on very long videos (2h+). The script retries automatically.

## Licence

MIT
