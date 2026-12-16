"""Point the page's video player at the channel's newest non-Short upload.

Reads the channel's public RSS feeds, so no API key is needed. Rewrites the
block between the VIDEO-START and VIDEO-END markers in index.html and prints
whether anything changed.
"""
import json
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

CHANNEL_ID = "UC29dT-kdNFuW52uJo65sJSg"
PAGE = Path(__file__).resolve().parent.parent / "index.html"
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept-Language": "en-US,en;q=0.9"}
NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
}


def fetch(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8")


def video_length(video_id):
    try:
        html = fetch(f"https://www.youtube.com/watch?v={video_id}")
    except urllib.error.URLError:
        return ""
    m = re.search(r'"lengthSeconds":"(\d+)"', html)
    if not m:
        return ""
    s = int(m.group(1))
    h, m_, s = s // 3600, s % 3600 // 60, s % 60
    return f"{h}:{m_:02d}:{s:02d}" if h else f"{m_}:{s:02d}"


def newest_video():
    # "UULF" + channel ID without its "UC" is the channel's uploads list minus Shorts.
    # The plain channel feed only holds the 15 newest uploads, which can all be Shorts.
    playlist = "UULF" + CHANNEL_ID[2:]
    feed = ET.fromstring(fetch(f"https://www.youtube.com/feeds/videos.xml?playlist_id={playlist}"))
    entry = feed.find("atom:entry", NS)
    if entry is None:
        return None, None
    return entry.findtext("yt:videoId", namespaces=NS), entry.findtext("atom:title", namespaces=NS) or ""


def main():
    vid, title = newest_video()
    if not vid:
        print("No regular videos found in the feed; leaving the page alone.")
        return 0

    page = PAGE.read_text(encoding="utf-8")
    length = video_length(vid)
    if not length:
        # YouTube sometimes hides the length from servers; keep the old one if the video is the same.
        old = re.search(r'id:\s*"([^"]*)",[^}]*?length:\s*"([^"]*)"', page)
        if old and old.group(1) == vid:
            length = old.group(2)

    block = (
        "// VIDEO-START\n"
        "  const VIDEO = {\n"
        f"    id:     {json.dumps(vid)},\n"
        f"    title:  {json.dumps(title, ensure_ascii=False)},\n"
        f"    length: {json.dumps(length)}\n"
        "  };\n"
        "  // VIDEO-END"
    )
    new_page, n = re.subn(r"// VIDEO-START.*?// VIDEO-END", lambda _: block, page, flags=re.S)
    if n != 1:
        print("Could not find the VIDEO-START / VIDEO-END markers in index.html.", file=sys.stderr)
        return 1
    if new_page == page:
        print(f"Already showing the newest video: {title} ({vid})")
        return 0
    PAGE.write_text(new_page, encoding="utf-8")
    print(f"Updated to: {title} ({vid})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
