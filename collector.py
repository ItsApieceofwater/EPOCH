import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime
import requests

HEADERS = {
    "User-Agent": "EpochArchiveApp/1.0 (https://localhost; educational project)"
}

BBC_WORLD_RSS = "https://feeds.bbci.co.uk/news/world/rss.xml"
ONE_HOUR = 3600  # seconds

_CACHE: dict[str, dict] = {}
_BBC_CACHE: dict = {"timestamp": 0.0, "updated_str": "", "items": []}

_STOPWORDS = {
    "the", "and", "for", "with", "from", "that", "this", "into", "were", "was",
    "are", "been", "have", "has", "had", "its", "their", "they", "which", "who",
    "what", "when", "where", "how", "also", "more", "most", "other", "such",
    "than", "then", "over", "after", "before", "between", "during", "through",
}

# Curated historical counterparts for major news themes (Old on left vs. New BBC on right)
HISTORICAL_ANCHORS = [
    {
        "match_words": {"war", "strike", "military", "army", "attack", "peace", "missile", "troops"},
        "old_year": "1945",
        "old_title": "Post-WWII Global Order",
        "old_summary": "World powers rebuilt treaties and borders after decades of large-scale conflict.",
    },
    {
        "match_words": {"ai", "tech", "chip", "cyber", "software", "robot", "apple", "google", "meta"},
        "old_year": "1969",
        "old_title": "Early ARPANET & Mainframes",
        "old_summary": "The first packet-switched network linked four university computers in the US.",
    },
    {
        "match_words": {"economy", "inflation", "bank", "trade", "tariff", "market", "price", "debt"},
        "old_year": "1973",
        "old_title": "1970s Oil & Inflation Shock",
        "old_summary": "Energy embargoes reshaped global supply chains, prices, and central bank policy.",
    },
    {
        "match_words": {"climate", "storm", "heat", "flood", "wildfire", "energy", "oil", "gas"},
        "old_year": "1972",
        "old_title": "First UN Environment Summit",
        "old_summary": "Nations met in Stockholm to place global environmental issues on the world agenda.",
    },
    {
        "match_words": {"election", "president", "vote", "minister", "government", "law", "court"},
        "old_year": "1989",
        "old_title": "End of the Cold War Era",
        "old_summary": "Political shifts across Europe redrew alliances and democratic institutions.",
    },
    {
        "match_words": {"space", "moon", "mars", "nasa", "rocket", "satellite", "orbit"},
        "old_year": "1969",
        "old_title": "Apollo 11 Moon Landing",
        "old_summary": "NASA landed the first humans on the Moon, opening the modern space age.",
    },
]

DEFAULT_ANCHOR = {
    "old_year": "1950",
    "old_title": "Mid-Century Global Turning Point",
    "old_summary": "Earlier decades tackled similar turning points with slower media and local policy.",
}


def shorten_text(text: str, max_len: int = 115) -> str:
    clean = " ".join((text or "").split())
    if len(clean) <= max_len:
        return clean
    trimmed = clean[:max_len].rsplit(" ", 1)[0].rstrip(".,;:")
    return f"{trimmed}..."


def extract_years(text: str) -> list[int]:
    matches = re.findall(r"\b(1\d{3}|20\d{2})\b", text or "")
    return sorted({int(y) for y in matches})


def keywords(text: str) -> set[str]:
    words = re.findall(r"[a-z]{4,}", (text or "").lower())
    return {w for w in words if w not in _STOPWORDS}


def search_wikipedia_with_extracts(query: str, limit: int = 14) -> list[dict]:
    url = "https://en.wikipedia.org/w/api.php"
    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": query,
        "gsrlimit": limit,
        "prop": "extracts|info",
        "exintro": True,
        "explaintext": True,
        "exsentences": 1,
        "inprop": "url",
        "format": "json",
    }
    resp = requests.get(url, params=params, headers=HEADERS, timeout=10)
    resp.raise_for_status()
    pages = resp.json().get("query", {}).get("pages", {})
    return list(pages.values())


def build_parallels(earlier: list[dict], later: list[dict], max_pairs: int = 5) -> list[dict]:
    used_later: set[int] = set()
    pairs: list[dict] = []

    for e_item in earlier:
        e_words = keywords(f"{e_item['title']} {e_item['summary']}")
        best_idx = None
        best_score = -1
        best_shared: list[str] = []

        for idx, l_item in enumerate(later):
            if idx in used_later:
                continue
            l_words = keywords(f"{l_item['title']} {l_item['summary']}")
            shared = sorted(e_words & l_words)
            if len(shared) > best_score:
                best_score = len(shared)
                best_idx = idx
                best_shared = shared

        if best_idx is not None:
            used_later.add(best_idx)
            pairs.append({
                "earlier": e_item,
                "later": later[best_idx],
                "shared_themes": best_shared[:3],
            })

        if len(pairs) >= max_pairs:
            break

    return pairs


def gather_and_compare(topic: str, limit: int = 14) -> dict:
    cache_key = topic.strip().lower()
    if cache_key in _CACHE:
        return _CACHE[cache_key]

    try:
        pages = search_wikipedia_with_extracts(topic, limit=limit)
    except requests.exceptions.RequestException as e:
        err_msg = str(e)
    if "429" in err_msg or "Too Many Requests" in err_msg:
        msg = "Wait a moment and try again."
    else:
        msg = "Could not load results right now. Please try again."
        return {
            "comparison": {
                "topic": topic,
                "year_range": "Unavailable",
                "earlier_span": "N/A",
                "later_span": "N/A",
                "earlier_highlights": [f"Request limit hit: {e}"],
                "later_highlights": ["Wait a moment and try again."],
            },
            "parallels": [],
        }

    records = []
    for page in pages:
        title = shorten_text(page.get("title", ""), max_len=65)
        raw_extract = page.get("extract", "")
        years = extract_years(raw_extract)
        records.append({
            "title": title,
            "summary": shorten_text(raw_extract, max_len=115),
            "year": years[0] if years else None,
            "url": page.get("fullurl", ""),
        })

    dated = [r for r in records if r["year"] is not None]
    dated.sort(key=lambda r: r["year"])

    midpoint = len(dated) // 2
    earlier = dated[:midpoint]
    later = dated[midpoint:]

    result = {
        "comparison": {
            "topic": topic,
            "year_range": f"{dated[0]['year']} - {dated[-1]['year']}" if dated else "N/A",
            "earlier_span": f"{earlier[0]['year']} - {earlier[-1]['year']}" if earlier else "N/A",
            "later_span": f"{later[0]['year']} - {later[-1]['year']}" if later else "N/A",
            "earlier_highlights": [r["title"] for r in earlier[:4]],
            "later_highlights": [r["title"] for r in later[:4]],
        },
        "parallels": build_parallels(earlier, later, max_pairs=5),
    }

    _CACHE[cache_key] = result
    return result


def fetch_bbc_headlines(force_refresh: bool = False) -> dict:
    """Fetch BBC World RSS feed and cache it for 1 hour."""
    now = time.time()
    is_stale = (now - _BBC_CACHE["timestamp"]) >= ONE_HOUR

    if not force_refresh and not is_stale and _BBC_CACHE["items"]:
        next_refresh_in = max(0, int((ONE_HOUR - (now - _BBC_CACHE["timestamp"])) // 60))
        return {
            "updated_str": _BBC_CACHE["updated_str"],
            "next_refresh_mins": next_refresh_in,
            "comparisons": _BBC_CACHE["items"],
            "error": None,
        }

    try:
        resp = requests.get(BBC_WORLD_RSS, headers=HEADERS, timeout=10)
        resp.raise_for_status()
        root = ET.fromstring(resp.content)
        rss_items = root.findall("./channel/item")[:6]

        comparisons = []
        for item in rss_items:
            title = shorten_text(item.findtext("title", ""), max_len=85)
            desc = shorten_text(item.findtext("description", ""), max_len=115)
            link = item.findtext("link", "#")
            pub_date = item.findtext("pubDate", "Today")

            item_words = keywords(f"{title} {desc}")
            anchor = DEFAULT_ANCHOR
            for candidate in HISTORICAL_ANCHORS:
                if item_words & candidate["match_words"]:
                    anchor = candidate
                    break

            comparisons.append({
                "old_year": anchor["old_year"],
                "old_title": anchor["old_title"],
                "old_summary": anchor["old_summary"],
                "new_date": pub_date,
                "new_title": title,
                "new_summary": desc,
                "new_url": link,
            })

        updated_str = datetime.now().strftime("%b %d, %Y · %I:%M %p")
        _BBC_CACHE["timestamp"] = now
        _BBC_CACHE["updated_str"] = updated_str
        _BBC_CACHE["items"] = comparisons

        return {
            "updated_str": updated_str,
            "next_refresh_mins": 60,
            "comparisons": comparisons,
            "error": None,
        }
    except Exception as e:
        return {
            "updated_str": _BBC_CACHE["updated_str"] or "Not yet updated",
            "next_refresh_mins": 0,
            "comparisons": _BBC_CACHE["items"],
            "error": f"Could not refresh BBC feed right now: {e}",
        }