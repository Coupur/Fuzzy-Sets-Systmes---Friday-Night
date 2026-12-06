from flask import Flask, request, jsonify, send_from_directory
from Fuzzy import clusters, fionas_part, util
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
        "energy": event["energy"],
        "kind": clusters.KIND_OF[event["name"]],   # membership in each kind of night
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
    if "filters" in data or "event" in data:
        filt = data.get("filters") or data
        ev_name = data.get("event")
        ev = EVENTS_BY_NAME.get(ev_name) if ev_name else None
    else:
        filt = data
        ev = None
    if ev is None and filt:
        ev = EVENTS_BY_NAME.get(filt.get("event"))
    if not filt or not ev:
        return jsonify({}), 400
    trip = fionas_part.trip_for(ev, filt)
    return jsonify({
        "energy": util.energy_why_graph(filt, ev),
        "time": util.time_why_graph(filt, ev),
        "price": util.price_why_graph(filt, ev, trip),
        "group": util.group_why_graph(filt, ev),
        "trip": util.trip_why_graph(filt, ev, trip),
        "kids": util.kids_why_graph(filt, ev),
    })


@app.route("/api/map", methods=["POST"])
def evening_map():
    return jsonify(util.evening_map(request.get_json()))


if __name__ == "__main__":
    app.run(debug=True)
