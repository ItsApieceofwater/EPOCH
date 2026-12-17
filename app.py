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


@app.route("/headlines")
def headlines():
    force = request.args.get("refresh") == "1"
    bbc = fetch_bbc_headlines(force_refresh=force)
    now_str = datetime.now().strftime("%a, %b %d, %Y · %I:%M %p")
    return render_template("headlines.html", bbc=bbc, now_str=now_str)


if __name__ == "__main__":
    app.run(debug=True, port=5000)