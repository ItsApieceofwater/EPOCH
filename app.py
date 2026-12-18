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

def build_ripple_chains(data):
    """Turn comparison pairs into 'what happens after' ripple chains."""
    chains = []
    for pair in data.get("parallels", [])[:5]:
        earlier = pair.get("earlier", {})
        later = pair.get("later", {})
        themes = pair.get("shared_themes", [])
        theme_label = ", ".join(themes[:2]) if themes else "related shift"

        chains.append({
            "trigger_year": earlier.get("year", "N/A"),
            "trigger_title": earlier.get("title", "Unknown event"),
            "trigger_url": earlier.get("url", "#"),
            "effect_year": later.get("year", "N/A"),
            "effect_title": later.get("title", "Later development"),
            "effect_url": later.get("url", "#"),
            "bridge": f"Followed by a shift in {theme_label}",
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

    now_str = datetime.now().strftime("%a, %b %d, %Y · %I:%M %p")
    return render_template("index.html", topic=topic, data=data, now_str=now_str)


    ripples = build_ripple_chains(data) if topic else []

    now_str = datetime.now().strftime("%a, %b %d, %Y · %I:%M %p")
    return render_template(
        "index.html",
        topic=topic,
        data=data,
        ripples=ripples,   # <-- AND ADD THIS LINE HERE
        now_str=now_str,
    )


@app.route("/headlines")
def headlines():
    force = request.args.get("refresh") == "1"
    bbc = fetch_bbc_headlines(force_refresh=force)
    now_str = datetime.now().strftime("%a, %b %d, %Y · %I:%M %p")
    return render_template("headlines.html", bbc=bbc, now_str=now_str)


if __name__ == "__main__":
    app.run(debug=True, port=5000)