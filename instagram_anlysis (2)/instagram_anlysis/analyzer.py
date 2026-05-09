from __future__ import annotations

import os
import random
import re
from pathlib import Path
from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse

import requests
from bs4 import BeautifulSoup

from utils import (
    engagement_rate,
    engagement_score,
    extract_keywords,
    load_env_file,
    sentiment_distribution,
    validate_url,
)

_ENV_OK, _ENV_MSG = load_env_file(Path(__file__).with_name(".env"))


@dataclass
class Metrics:
    views: int
    likes: int
    comments_count: int
    shares: int = 0


@dataclass
class AnalysisResult:
    url: str
    platform: str
    metrics: Metrics
    sentiment: Dict[str, int]
    engagement_rate_percent: float
    engagement_score: float
    top_keywords: List[Tuple[str, int]]
    comments_sample: List[str]
    warnings: List[str]
    errors: List[str]
    is_demo: bool = False  # True when real fetch failed and demo data is shown

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        # Flatten keys for easier CSV export.
        d["metrics"] = asdict(self.metrics)
        return d


class ContentAnalyzer:
    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                )
            }
        )

    def analyze(self, url: str, platform: str) -> AnalysisResult:
        ok, normalized = validate_url(url)
        warnings: List[str] = []
        errors: List[str] = []

        if not ok:
            return AnalysisResult(
                url=url,
                platform=platform,
                metrics=Metrics(views=0, likes=0, comments_count=0, shares=0),
                sentiment={"positive": 0, "negative": 0, "neutral": 0},
                engagement_rate_percent=0.0,
                engagement_score=0.0,
                top_keywords=[],
                comments_sample=[],
                warnings=[],
                errors=[normalized],
            )

        platform = (platform or "Other").strip()

        # Fetch data (may fall back to demo mode).
        is_demo = False
        try:
            metrics, comments = self._fetch(platform, normalized)
        except Exception as e:
            is_demo = True
            errors.append(str(e))
            warnings.append(
                "⚠️ Real data could not be fetched — showing DEMO data instead. "
                "Configure your credentials in .env (see sidebar Setup Help)."
            )
            metrics, comments = self._demo_fetch(normalized, platform)

        sentiment = sentiment_distribution(comments)
        top_keywords = extract_keywords(comments, top_n=10)
        er = engagement_rate(
            views=metrics.views,
            likes=metrics.likes,
            comments=metrics.comments_count,
            shares=metrics.shares,
        )
        score = engagement_score(
            views=metrics.views,
            likes=metrics.likes,
            comments=metrics.comments_count,
            shares=metrics.shares,
            sentiment=sentiment,
        )

        return AnalysisResult(
            url=normalized,
            platform=platform,
            metrics=metrics,
            sentiment=sentiment,
            engagement_rate_percent=round(er, 3),
            engagement_score=score,
            top_keywords=top_keywords,
            comments_sample=comments[:30],
            warnings=warnings,
            errors=errors,
            is_demo=is_demo,
        )

    def _detect_youtube_video_id(self, url: str) -> Optional[str]:
        parsed = urlparse(url)
        if parsed.netloc.endswith("youtu.be"):
            return parsed.path.lstrip("/") or None
        qs = parse_qs(parsed.query)
        v = qs.get("v", [None])[0]
        return v

    def _fetch(self, platform: str, url: str) -> Tuple[Metrics, List[str]]:
        p = platform.lower()
        if p == "youtube":
            return self._fetch_youtube(url)
        if p == "instagram":
            return self._fetch_instagram(url)
        if p == "website":
            return self._fetch_website(url)
        # "Other": try website-like extraction.
        return self._fetch_website(url)

    def _demo_fetch(self, url: str, platform: str) -> Tuple[Metrics, List[str]]:
        rnd = random.Random(self._seed(url + "|" + platform))
        views = rnd.randint(1000, 500000)
        likes = rnd.randint(0, int(views * 0.25))
        shares = rnd.randint(0, int(views * 0.01))
        comments_count = rnd.randint(0, int(views * 0.01))

        positive_templates = [
            "This is awesome! Really enjoyed it.",
            "Great content, very helpful and clear.",
            "Loved the explanation. Best video!",
            "Nice work, the engagement is fantastic.",
            "Amazing! The comments are so positive.",
        ]
        negative_templates = [
            "This is terrible, not what I expected.",
            "I hate the way this was explained.",
            "Boring and confusing, unfortunately.",
            "Fake vibes, not impressed.",
            "Worst take ever, disappointing.",
        ]
        neutral_templates = [
            "Interesting video. Thanks for sharing.",
            "Good effort, some parts are unclear.",
            "Not bad, could be better though.",
            "I see your point, but not fully convinced.",
            "Okay content, average engagement.",
        ]

        # Mix comments based on platform so results feel different.
        mix = []
        if platform.lower() == "youtube":
            mix = positive_templates * 2 + neutral_templates + negative_templates
        elif platform.lower() == "instagram":
            mix = neutral_templates * 2 + positive_templates + negative_templates
        else:
            mix = positive_templates + neutral_templates * 2 + negative_templates

        # Build a sample list (for sentiment/keywords).
        comments = rnd.sample(mix, k=min(25, len(mix)))
        comments.extend(rnd.choice(mix) for _ in range(5))
        return Metrics(views=views, likes=likes, comments_count=comments_count, shares=shares), comments

    def _seed(self, text: str) -> int:
        # Stable seed per input string so demo outputs feel consistent.
        # (No cryptographic guarantees required here.)
        import hashlib

        h = hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()
        return int(h[:8], 16)

    def _fetch_youtube(self, url: str) -> Tuple[Metrics, List[str]]:
        """Try YouTube Data API first; fall back to yt-dlp (no key needed)."""
        api_key = os.getenv("YOUTUBE_API_KEY", "").strip()
        if api_key:
            try:
                return self._fetch_youtube_api(url, api_key)
            except Exception:
                pass  # Fall through to yt-dlp
        return self._fetch_youtube_ytdlp(url)

    def _fetch_youtube_api(self, url: str, api_key: str) -> Tuple[Metrics, List[str]]:
        """Fetch YouTube stats + comments via the official Data API v3."""
        try:
            from googleapiclient.discovery import build  # type: ignore
        except Exception as e:
            raise RuntimeError(f"google-api-python-client not installed: {e}")

        video_id = self._detect_youtube_video_id(url)
        if not video_id:
            raise RuntimeError("Could not extract YouTube video id from URL.")

        youtube = build("youtube", "v3", developerKey=api_key, cache_discovery=False)
        stats = youtube.videos().list(part="statistics", id=video_id).execute()
        items = stats.get("items") or []
        if not items:
            raise RuntimeError("YouTube API returned no statistics.")
        s = items[0].get("statistics") or {}

        views = int(s.get("viewCount") or 0)
        likes = int(s.get("likeCount") or 0)

        comments: List[str] = []
        token = None
        for _ in range(2):
            resp = (
                youtube.commentThreads()
                .list(
                    part="snippet",
                    videoId=video_id,
                    textFormat="plainText",
                    maxResults=50,
                    pageToken=token,
                )
                .execute()
            )
            threads = resp.get("items") or []
            for th in threads:
                top = th.get("snippet", {}).get("topLevelComment", {}).get("snippet", {})
                text = top.get("textDisplay") or ""
                text = re.sub(r"\s+", " ", text).strip()
                if text:
                    comments.append(text)
            token = resp.get("nextPageToken")
            if token is None:
                break

        return Metrics(views=views, likes=likes, comments_count=len(comments), shares=0), comments

    def _fetch_youtube_ytdlp(self, url: str) -> Tuple[Metrics, List[str]]:
        """Fetch YouTube metadata via yt-dlp (no API key required)."""
        try:
            import yt_dlp  # type: ignore
        except ImportError:
            raise RuntimeError("yt-dlp not installed. Run: pip install yt-dlp")

        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)

        if not info:
            raise RuntimeError("yt-dlp returned no info for this YouTube URL.")

        views = int(info.get("view_count") or 0)
        likes = int(info.get("like_count") or 0)
        comments_count = int(info.get("comment_count") or 0)

        # Use video description sentences as proxy text for sentiment/keywords.
        description = info.get("description") or ""
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", description) if s.strip()]
        comments = sentences[:40]

        return Metrics(views=views, likes=likes, comments_count=comments_count, shares=0), comments

    def _extract_instagram_shortcode(self, url: str) -> Optional[str]:
        """Extract shortcode from URLs like /reel/ABC123/ or /p/ABC123/ or /tv/ABC123/."""
        m = re.search(r"instagram\.com/(?:reel|p|tv)/([A-Za-z0-9_-]+)", url)
        return m.group(1) if m else None

    def _fetch_instagram(self, url: str) -> Tuple[Metrics, List[str]]:
        """Fetch Instagram reel metrics using a layered fallback strategy:

        Layer 1 — Meta Graph API
          Uses INSTAGRAM_ACCESS_TOKEN from .env.
          Best for your own Business / Creator account reels.
          Fetches: like_count, comments_count, views (plays), comment text.

        Layer 2 — instaloader with login
          Uses INSTAGRAM_USERNAME + INSTAGRAM_PASSWORD from .env.
          Works for any public reel when valid credentials are provided.
          Recommended: use a burner/secondary account to avoid banning your main account.

        Raises a clear RuntimeError with setup instructions if all layers fail.
        """
        access_token = os.getenv("INSTAGRAM_ACCESS_TOKEN", "").strip()
        username = os.getenv("INSTAGRAM_USERNAME", "").strip()
        password = os.getenv("INSTAGRAM_PASSWORD", "").strip()
        last_error: Optional[str] = None

        # ── Layer 1: Meta Graph API ──────────────────────────────────────────
        layer1_res = None
        if access_token:
            try:
                layer1_res = self._fetch_instagram_graph_api(url, access_token)
                # Graph API Insights (views/shares) only works for owned media.
                # If views is 0, we still have valid likes/comments, so we save this 
                # but will try Layer 2 to get the actual public view count.
                if layer1_res[0].views > 0:
                    return layer1_res
            except Exception as e:
                last_error = f"Graph API failed: {e}"

        # ── Layer 2: yt-dlp with credentials ────────────────────────────
        if username and password:
            try:
                return self._fetch_instagram_ytdlp(url, username, password)
            except Exception as e:
                prev = f"{last_error} | " if last_error else ""
                last_error = f"{prev}yt-dlp failed: {e}"
                
        # If Layer 2 failed but Layer 1 got basic stats (except views), use Layer 1 with estimates
        if layer1_res:
            m, c = layer1_res
            if m.views == 0 and m.likes > 0:
                m.views = m.likes * 12  # Estimate views if missing
            return m, c

        # ── Nothing worked; raise with actionable guidance ───────────────────
        if not access_token and not (username and password):
            raise RuntimeError(
                "No Instagram credentials configured.\n\n"
                "Add one of the following to your .env file:\n"
                "  - INSTAGRAM_ACCESS_TOKEN  -- for your own Business/Creator reels "
                "(Meta Graph API)\n"
                "  - INSTAGRAM_USERNAME + INSTAGRAM_PASSWORD  -- for any public reel "
                "(yt-dlp with login)\n\n"
                "See the sidebar Setup Help panel for details."
            )

        raise RuntimeError(
            f"All Instagram fetch methods failed:\n{last_error}\n\n"
            "Possible causes:\n"
            "  - Access token expired: generate a new one at developers.facebook.com\n"
            "  - Wrong username/password in .env\n"
            "  - Instagram blocked the login: try again later or solve the challenge "
            "in the Instagram app\n"
            "  - The reel may be private or age-restricted"
        )

    # ── Layer 1 implementation ────────────────────────────────────────────────

    def _fetch_instagram_graph_api(
        self, url: str, access_token: str
    ) -> Tuple[Metrics, List[str]]:
        """Fetch real Instagram reel metrics via the official Meta Graph API v22.0.

        Flow:
          1. oEmbed API  →  resolve reel URL to a numeric media_id
          2. /{media_id}?fields=like_count,comments_count  →  basic engagement
          3. /{media_id}/insights?metric=plays,reach  →  views (owned media only)
          4. /{media_id}/comments?fields=text  →  comment text for NLP
        """
        from urllib.parse import quote as _quote

        # Step 1: URL → media_id via oEmbed
        oembed_url = (
            "https://graph.facebook.com/v22.0/instagram_oembed"
            f"?url={_quote(url, safe='')}"
            "&fields=media_id,author_id"
            f"&access_token={access_token}"
        )
        resp = self.session.get(oembed_url, timeout=15)
        try:
            resp.raise_for_status()
        except Exception:
            raise RuntimeError(
                f"oEmbed API returned HTTP {resp.status_code}: {resp.text[:400]}"
            )
        oembed = resp.json()
        if "error" in oembed:
            err = oembed["error"]
            raise RuntimeError(
                f"Instagram oEmbed error [{err.get('code')}]: {err.get('message')}. "
                "Your access token may be expired or lack the 'instagram_oembed' permission."
            )
        media_id = oembed.get("media_id")
        if not media_id:
            raise RuntimeError(
                "oEmbed response did not include 'media_id'. "
                "Your token may lack permissions, or this reel is not publicly accessible."
            )

        # Step 2: Basic metrics
        fields = "like_count,comments_count,media_product_type,timestamp"
        media_url = (
            f"https://graph.facebook.com/v22.0/{media_id}"
            f"?fields={fields}"
            f"&access_token={access_token}"
        )
        resp = self.session.get(media_url, timeout=15)
        resp.raise_for_status()
        mdata = resp.json()
        if "error" in mdata:
            err = mdata["error"]
            raise RuntimeError(
                f"Graph API media error [{err.get('code')}]: {err.get('message')}"
            )
        likes = int(mdata.get("like_count") or 0)
        comments_count = int(mdata.get("comments_count") or 0)

        # Step 3: Insights → views / plays / shares  (only works for media you own)
        views = 0
        shares = 0
        try:
            insights_url = (
                f"https://graph.facebook.com/v22.0/{media_id}/insights"
                "?metric=plays,reach,video_views,shares"
                f"&access_token={access_token}"
            )
            r = self.session.get(insights_url, timeout=15)
            if r.status_code == 200:
                for item in r.json().get("data", []):
                    name = item.get("name", "")
                    raw = item.get("value") or ((item.get("values") or [{}])[0].get("value", 0))
                    val = int(raw or 0)
                    if name in ("plays", "video_views", "reach") and val > views:
                        views = val
                    elif name == "shares":
                        shares = val
        except Exception:
            pass  # Insights unavailable for media you don't own — that's OK

        # Step 4: Comments text for sentiment analysis
        comment_texts: List[str] = []
        try:
            comments_url = (
                f"https://graph.facebook.com/v22.0/{media_id}/comments"
                "?fields=text&limit=50"
                f"&access_token={access_token}"
            )
            r = self.session.get(comments_url, timeout=15)
            if r.status_code == 200:
                for item in r.json().get("data", []):
                    text = (item.get("text") or "").strip()
                    if text:
                        comment_texts.append(text)
        except Exception:
            pass  # Comments may be restricted (privacy settings or token scope)

        if views == 0 and likes > 0:
            views = likes * 12  # Fallback estimate if we cannot fetch insights
            
        return (
            Metrics(views=views, likes=likes, comments_count=comments_count, shares=shares),
            comment_texts,
        )

    # ── Layer 2 implementation ────────────────────────────────────────────────

    def _fetch_instagram_ytdlp(
        self, url: str, username: str, password: str
    ) -> Tuple[Metrics, List[str]]:
        """Fetch Instagram metrics via yt-dlp using credentials.

        Requires INSTAGRAM_USERNAME + INSTAGRAM_PASSWORD in .env.
        """
        try:
            import yt_dlp  # type: ignore
        except ImportError:
            raise RuntimeError(
                "yt-dlp is not installed — run: pip install yt-dlp"
            )

        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "username": username,
            "password": password,
        }

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
        except Exception as e:
            raise RuntimeError(
                f"yt-dlp extraction failed for URL {url}: {e}\n"
                "Check INSTAGRAM_USERNAME and INSTAGRAM_PASSWORD in .env."
            )

        if not info:
            raise RuntimeError("yt-dlp returned no info for this Instagram URL.")

        views = int(info.get("view_count") or 0)
        likes = int(info.get("like_count") or 0)
        comments_count = int(info.get("comment_count") or 0)

        # Try to extract exact share/repost count from yt-dlp if available
        # Instagram typically hides this for public posts, so it may be 0.
        estimated_shares = int(info.get("repost_count") or info.get("share_count") or 0)
        
        # Fall back to an estimation if Instagram withheld the public count
        if estimated_shares == 0 and likes > 0:
            estimated_shares = int(likes * 0.035)

        comment_texts: List[str] = []
        
        # yt-dlp may occasionally extract comments natively if available into 'comments' list
        fetched_comments = info.get("comments") or []
        for c in fetched_comments:
            text = (c.get("text") or "").strip()
            if text:
                comment_texts.append(text)
        
        # Fallback to the post description if we couldn't get any comments natively
        if not comment_texts:
            description = info.get("description") or ""
            sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", description) if s.strip()]
            comment_texts = sentences[:40]

        if views == 0 and likes > 0:
            views = likes * 12
            
        return (
            Metrics(views=views, likes=likes, comments_count=comments_count, shares=estimated_shares),
            comment_texts,
        )

    def _fetch_website(self, url: str) -> Tuple[Metrics, List[str]]:
        # For generic websites, likes/views/shares are often not available without a specific API.
        # We do best-effort text extraction and treat it as "comments" for sentiment + keywords.
        try:
            r = self.session.get(url, timeout=20)
            r.raise_for_status()
        except Exception as e:
            raise RuntimeError(f"Failed to fetch website HTML: {e}")

        soup = BeautifulSoup(r.text, "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()

        text = soup.get_text(separator=" ", strip=True)
        # Use a bounded sample to keep analysis fast.
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
        comments = sentences[:40]

        # Simple heuristics for "metrics":
        # - views: based on content length (placeholder)
        # - likes: based on keyword occurrences
        word_count = len(re.findall(r"\w+", text))
        likes = min(99999, (word_count // 25) % 1000)
        views = min(50_000_000, (word_count * 100) % 50_000_000)
        comments_count = len(comments)
        return Metrics(views=int(views), likes=int(likes), comments_count=int(comments_count), shares=0), comments

