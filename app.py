from datetime import datetime
from flask import Flask, render_template, request
from collector import gather_and_compare, fetch_bbc_headlines

app = Flask(__name__)

EMPTY_DATA = {
    "comparison": {
        "topic": "",
        "year_range": "N/A",
        "earlier_span": "N/A",
        "later_span": "N/A",
        "earlier_highlights": [],
        "later_highlights": [],
    },
    "parallels": [],
}


# Cross-topic "What Happened Next" events (different topics, real historical ripples)
CROSS_TOPIC_RIPPLES = [
    (1900, 1929, "1920s", "Radio broadcasting went mainstream", "People started hearing global news live in their living rooms", "https://en.wikipedia.org/wiki/History_of_radio"),
    (1930, 1954, "1945", "The United Nations was founded", "Countries built new international rules to prevent another world war", "https://en.wikipedia.org/wiki/United_Nations"),
    (1955, 1969, "1964", "The Civil Rights Act passed in the U.S.", "Major social movements reshaped public life and equal rights laws", "https://en.wikipedia.org/wiki/Civil_Rights_Act_of_1964"),
    (1970, 1989, "1971", "The first microprocessor launched", "Computers started shrinking from whole rooms down to desktops", "https://en.wikipedia.org/wiki/Intel_4004"),
    (1990, 2006, "1991", "The World Wide Web went public", "Daily communication, shopping, and learning moved online", "https://en.wikipedia.org/wiki/World_Wide_Web"),
    (2007, 2015, "2007", "Smartphones went mainstream", "Cameras, maps, music, and the internet merged into one pocket device", "https://en.wikipedia.org/wiki/IPhone"),
    (2016, 2026, "2022", "Generative AI tools went public", "Writing, coding, art, and everyday search shifted almost overnight", "https://en.wikipedia.org/wiki/ChatGPT"),
]


def _extract_year(val):
    """Safely pull a 4-digit year integer from a string/int."""
    digits = "".join(ch for ch in str(val) if ch.isdigit())
    return int(digits[:4]) if len(digits) >= 4 else None


def build_ripple_chains(data):
    """Turn comparison pairs into cross-topic 'what happens next' ripple chains."""
    chains = []
    used_effects = set()

    for pair in data.get("parallels", [])[:5]:
        earlier = pair.get("earlier", {})
        later = pair.get("later", {})
        trigger_year = _extract_year(earlier.get("year"))

        # Find a cross-topic event that happened shortly after the trigger year
        effect = None
        if trigger_year is not None:
            for start, end, e_year, e_title, e_bridge, e_url in CROSS_TOPIC_RIPPLES:
                if start <= trigger_year <= end and e_title not in used_effects:
                    used_effects.add(e_title)
                    effect = (e_year, e_title, e_bridge, e_url)
                    break

        if effect:
            e_year, e_title, e_bridge, e_url = effect
            chains.append({
                "trigger_year": earlier.get("year", "N/A"),
                "trigger_title": earlier.get("title", "Unknown event"),
                "trigger_url": earlier.get("url", "#"),
                "effect_year": e_year,
                "effect_title": e_title,
                "effect_url": e_url,
                "bridge": f"Around the same era → {e_bridge}",
            })
        else:
            # Fallback to the later event from the comparison if no cross-topic match is left
            chains.append({
                "trigger_year": earlier.get("year", "N/A"),
                "trigger_title": earlier.get("title", "Unknown event"),
                "trigger_url": earlier.get("url", "#"),
                "effect_year": later.get("year", "N/A"),
                "effect_title": later.get("title", "Later development"),
                "effect_url": later.get("url", "#"),
                "bridge": "Meanwhile, later in history",
            })

    return chains


@app.route("/", methods=["GET", "POST"])
def index():
   
    if request.method == "POST":
        topic = request.form.get("topic", "").strip()
    else:
        topic = request.args.get("topic", "").strip()

    if not topic:
        data = EMPTY_DATA
    else:
        data = gather_and_compare(topic=topic, limit=14)

    ripples = build_ripple_chains(data) if topic else []
    now_str = datetime.now().strftime("%a, %b %d, %Y · %I:%M %p")
    return render_template(
        "index.html",
        topic=topic,
        data=data,
        ripples=ripples,
        now_str=now_str,
    )
def _clean_highlights(items):
    cleaned = []
    for item in items or []:
        text = str(item)
        if "429" in text or "Too Many Requests" in text or "en.wikipedia.org/w/api.php" in text:
            cleaned.append("Wait a moment and try again.")
        else:
            cleaned.append(text)
    return cleaned

@app.route("/headlines")
def headlines():
    force = request.args.get("refresh") == "1"
    bbc = fetch_bbc_headlines(force_refresh=force)
    now_str = datetime.now().strftime("%a, %b %d, %Y · %I:%M %p")
    return render_template("headlines.html", bbc=bbc, now_str=now_str)


if __name__ == "__main__":
    app.run(debug=True, port=5000)