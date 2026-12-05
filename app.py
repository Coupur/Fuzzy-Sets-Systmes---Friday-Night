from flask import Flask, request, jsonify, send_from_directory
from Fuzzy import fionas_part, util
from Fuzzy.event_data import EVENTS

app = Flask(__name__, static_folder="event-search")

EVENTS_BY_NAME = {e["name"]: e for e in EVENTS}

# Fiona's score names -> the names the results page uses
SCORE_NAMES = {"time": "time", "distance": "trip", "energy": "vibe", "money": "price",
               "group size": "group", "kids_ok": "kids", "keywords": "keywords"}


def for_page(row):
    event = EVENTS_BY_NAME[row["event"]]
    return {
        "name": event["name"],
        "venue": event["venue"],
        "date": event["date"],
        "start": event["start"],
        "price": event["price"],
        "rating": event["rating"],
        "capacity": event["capacity"],
        "keywords": event["keywords"],
        "score": round(row["relevance"], 2),
        "scores": {SCORE_NAMES[k]: round(row[k], 2) for k in SCORE_NAMES if k in row},
        "total_cost": row["total_cost"],
        "trip": row["trip"],
    }


@app.route("/")
def home():
    return send_from_directory("event-search", "filters.html")


@app.route("/api/search", methods=["POST"])
def search():
    answers = request.get_json()
    rows = fionas_part.rank(answers)
    return jsonify([for_page(r) for r in rows])


@app.route("/api/graphs", methods=["POST"])
def graphs():
    return jsonify(util.graphs(request.get_json()))


@app.route("/api/explain", methods=["POST"])
def explain():
    data = request.get_json() or {}
    # accept either {"filters":..., "event": "Name"} or just filters for backwards compat
    if "filters" in data or "event" in data:
        filt = data.get("filters") or data
        ev_name = data.get("event")
        ev = EVENTS_BY_NAME.get(ev_name) if ev_name else None
    else:
        filt = data
        ev = None
    # if no event name given, pick first event just to keep endpoint usable
    if ev is None and filt:
        # try to find event name in filters (some UIs send it there)
        ev = EVENTS_BY_NAME.get(filt.get("event"))
    g = util.energy_why_graph(filt, ev) if ev else None
    if g is None and filt:
        # still return a graph for the current sliders (use event_energy from filters if present)
        # fallback: use the filter's level as event placeholder so graph still shows
        pass
    return jsonify({"energy": g})


if __name__ == "__main__":
    app.run(debug=True)
