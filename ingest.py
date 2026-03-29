#!/usr/bin/env python3
"""
Ingest a YouTube channel: fetch video list, download transcripts, index in QMD.

Usage:
    python3 ingest.py "https://www.youtube.com/@ChannelName" --since YYYY-MM-DD
"""

import argparse
import csv
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY")
TRANSCRIPT_API_KEY = os.getenv("TRANSCRIPT_API_KEY")
TRANSCRIPT_BASE = "https://transcriptapi.com/api/v2"

PROJECT_ROOT = Path(__file__).parent


def slugify(text: str) -> str:
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"\s+", "_", text.strip())
    return text[:80]


def extract_handle(url: str) -> str:
    m = re.search(r"@([\w.-]+)", url)
    if not m:
        raise ValueError(f"Could not extract @handle from URL: {url}")
    return m.group(1)


def resolve_channel(handle: str) -> tuple[str, str]:
    """Return (channel_id, display_name) via YouTube Data API."""
    resp = requests.get(
        "https://www.googleapis.com/youtube/v3/channels",
        params={"part": "id,snippet", "forHandle": handle, "key": YOUTUBE_API_KEY},
        timeout=15,
    )
    resp.raise_for_status()
    items = resp.json().get("items", [])
    if not items:
        raise ValueError(f"No channel found for @{handle}")
    ch = items[0]
    return ch["id"], ch["snippet"]["title"]


def fetch_videos(channel_id: str, channel_name: str, since: datetime) -> list[dict]:
    """Return all videos published after `since` via YouTube Data API search."""
    videos = []
    page_token = None
    published_after = since.strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"  Fetching video list since {since.date()}...")

    while True:
        params = {
            "part": "id,snippet",
            "channelId": channel_id,
            "type": "video",
            "order": "date",
            "maxResults": 50,
            "publishedAfter": published_after,
            "key": YOUTUBE_API_KEY,
        }
        if page_token:
            params["pageToken"] = page_token

        resp = requests.get(
            "https://www.googleapis.com/youtube/v3/search", params=params, timeout=15
        )
        resp.raise_for_status()
        data = resp.json()

        for item in data.get("items", []):
            vid_id = item["id"].get("videoId")
            if not vid_id:
                continue
            sn = item["snippet"]
            videos.append(
                {
                    "video_id": vid_id,
                    "title": sn["title"],
                    "url": f"https://www.youtube.com/watch?v={vid_id}",
                    "published_at": sn["publishedAt"],
                    "channel": channel_name,
                }
            )

        page_token = data.get("nextPageToken")
        if not page_token:
            break
        time.sleep(0.3)

    print(f"  Found {len(videos)} videos.")
    return videos


def save_videos_csv(videos: list[dict], path: Path) -> None:
    existing: dict[str, dict] = {}
    if path.exists():
        with open(path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                existing[row["video_id"]] = row
    for v in videos:
        existing[v["video_id"]] = v
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f, fieldnames=["video_id", "title", "url", "published_at", "channel"]
        )
        w.writeheader()
        w.writerows(existing.values())
    print(f"  Saved {len(existing)} total videos to {path.name}")


def fetch_transcript(video_id: str, retries: int = 2) -> str | None:
    """Fetch transcript text via transcriptapi.com v2. Retries on 408 timeout."""
    for attempt in range(1, retries + 2):
        try:
            resp = requests.get(
                f"{TRANSCRIPT_BASE}/youtube/transcript",
                params={"video_url": video_id, "format": "json", "include_timestamp": "false"},
                headers={"Authorization": f"Bearer {TRANSCRIPT_API_KEY}"},
                timeout=45,
            )
            if resp.status_code in (404, 422):
                return None
            if resp.status_code == 408:
                if attempt <= retries:
                    print(f"    Timeout, retrying ({attempt}/{retries})...")
                    time.sleep(3)
                    continue
                return None
            resp.raise_for_status()
            data = resp.json()
            segments = data.get("transcript", [])
            if isinstance(segments, list):
                return " ".join(seg.get("text", "") for seg in segments).strip()
            elif isinstance(segments, str):
                return segments.strip()
            return None
        except requests.HTTPError as e:
            print(f"    HTTP error: {e}")
            return None
        except Exception as e:
            print(f"    Error: {e}")
            return None
    return None


def save_transcript_md(video: dict, transcript: str, transcripts_dir: Path) -> Path:
    filename = slugify(video["title"]) + ".md"
    path = transcripts_dir / filename
    published = video["published_at"][:10]
    channel_slug = re.sub(r"\s+", "-", video["channel"].lower())
    title_escaped = video["title"].replace('"', "'")
    content = f'---\ntitle: "{title_escaped}"\nchannel: {channel_slug}\nurl: {video["url"]}\npublished: {published}\n---\n\n{transcript}\n'
    path.write_text(content, encoding="utf-8")
    return path


def ensure_qmd_collection(collection_name: str, transcripts_dir: Path) -> None:
    """Create QMD collection if it doesn't exist, then re-index and embed."""
    print(f"\n  Updating QMD collection '{collection_name}'...")

    result = subprocess.run(["qmd", "collection", "list"], capture_output=True, text=True)
    if collection_name not in result.stdout:
        print(f"  Creating collection '{collection_name}'...")
        r = subprocess.run(
            ["qmd", "collection", "add", str(transcripts_dir.resolve()), "--name", collection_name],
            capture_output=True,
            text=True,
        )
        if r.returncode != 0:
            print(f"  Warning: could not create collection:\n{r.stderr}")
            return
        print(r.stdout.strip())
    else:
        print(f"  Collection '{collection_name}' exists, running update...")
        r = subprocess.run(["qmd", "update"], capture_output=True, text=True)
        if r.returncode == 0:
            print(r.stdout.strip())
        else:
            print(f"  Warning: qmd update issue:\n{r.stderr}")

    print("  Generating vector embeddings (this may take a while)...")
    r = subprocess.run(["qmd", "embed"], capture_output=True, text=True)
    if r.returncode == 0:
        print(r.stdout.strip() or "  Embeddings done.")
    else:
        print(f"  Warning: qmd embed issue:\n{r.stderr}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest a YouTube channel into QMD")
    parser.add_argument("url", help="YouTube channel URL (@handle format)")
    parser.add_argument(
        "--since", required=True, help="Only fetch videos after this date (YYYY-MM-DD)"
    )
    args = parser.parse_args()

    since = datetime.strptime(args.since, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    handle = extract_handle(args.url).lower()

    print(f"\n{'='*60}")
    print(f"Ingesting @{handle} (videos since {since.date()})")
    print(f"{'='*60}\n")

    # Resolve channel
    channel_id, channel_name = resolve_channel(handle)
    print(f"  Channel: {channel_name} (ID: {channel_id})")

    # Directories
    data_dir = PROJECT_ROOT / "data" / handle
    transcripts_dir = data_dir / "transcripts"
    transcripts_dir.mkdir(parents=True, exist_ok=True)
    videos_csv = data_dir / "videos.csv"

    # Fetch and save video list
    videos = fetch_videos(channel_id, channel_name, since)
    if not videos:
        print("  No videos found in the given date range. Exiting.")
        sys.exit(0)
    save_videos_csv(videos, videos_csv)

    # Download transcripts
    print(f"\n  Downloading transcripts ({len(videos)} videos)...")
    downloaded = skipped = failed = 0

    for i, video in enumerate(videos, 1):
        dest = transcripts_dir / (slugify(video["title"]) + ".md")
        label = video["title"][:55]

        if dest.exists():
            print(f"  [{i:3d}/{len(videos)}] skip  {label}")
            skipped += 1
            continue

        print(f"  [{i:3d}/{len(videos)}] fetch {label}")
        transcript = fetch_transcript(video["video_id"])

        if transcript:
            save_transcript_md(video, transcript, transcripts_dir)
            downloaded += 1
        else:
            print(f"           -> no transcript available")
            failed += 1

        time.sleep(0.3)

    print(f"\n  Results: {downloaded} downloaded, {skipped} skipped, {failed} unavailable")

    # Index in QMD
    ensure_qmd_collection(handle, transcripts_dir)

    print(f"\n{'='*60}")
    print(f"Done! @{handle} indexed as QMD collection '{handle}'")
    print(f"Test: qmd query -c {handle} \"business model\"")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
