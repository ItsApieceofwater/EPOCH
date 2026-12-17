from datetime import datetime
from flask import Flask, render_template, request
from collector import gather_and_compare, fetch_bbc_headlines

app = Flask(__name__)


@app.route("/", methods=["GET", "POST"])
def index():
    topic = request.values.get("topic", "Space exploration").strip() or "Space exploration"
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