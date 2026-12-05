"""
Points and equations for the membership graphs on the website (same graphs as in the notebooks).
The curves come straight from the membership functions the ranking uses.
The equations are those same functions written out: if you change a function, change its text here too.

    graphs(answers)  ->  {"price": {...}, "energy": {...}, ...}

Each graph has:
    title     what x is
    x         values along the bottom (evenly spaced)
    step      the hover reads the curve in steps of this size
    ticks     [x, text] labels along the bottom
    lines     the curves: name, y, and on (True = the user picked this one)
    formulas  [name, rows], each row is [value, condition]
    values    [variable, number] what the variables are right now
    table     only for travel: the numbers of each transport mode

It also scores energy and kids with the page's answers (see "Scores for the website" below).
"""

import numpy as np

from Fuzzy import fionas_part, marlenes_part
from Fuzzy.Samuels_Fuzzy_Functions import MODES, SPECIAL
from Fuzzy.event_data import RATING_AGE


# ---------------------------------------------------------------------------
# Scores for the website
# The page sends an energy level (1-5, smooth) instead of a word, and the
# youngest child's age instead of a rating. Fiona's and Marlene's files stay as
# they are: the two scores below replace hers in the ranking (bottom of section).
# ---------------------------------------------------------------------------

# The slider on the website is smooth, so the user can be between two words:
# 4.3 = 70% good + 30% buzzing. On a whole number it's the same as energy_membership.

def energy_level_curve(level, importance):
    words = list(marlenes_part.CENTERS)
    low = min(int(level), 4)    # the word left of the slider (1-4)
    p = level - low             # how far towards the next word (0-1)
    return ((1 - p) * marlenes_part.energy_curve(words[low - 1], importance)
            + p * marlenes_part.energy_curve(words[low], importance))


def energy_level_membership(level, importance, event_energy):
    curve = energy_level_curve(level, importance)
    return round(float(np.interp(event_energy, marlenes_part.ENERGY_UNIVERSE, curve)), 3)


def score_energy(event, u, trip):
    if u.get('energy') is None:
        return None
    e = u['energy']
    return energy_level_membership(e['level'], e['importance'], event['energy'])


def score_kids_ok(event, u, trip):
    if u.get('kids_ok') is None:   # no kids come -> this criterion is left out
        return None
    k = u['kids_ok']
    event_age = RATING_AGE[event['rating']]
    child_age = k['age']   # the youngest child's age, from the page
    return float(fionas_part.kids_ok_membership(event_age, k['importance'], x=fionas_part.at(child_age))[0])


# fionas_part.rank() looks its score functions up in SCORERS, so this swaps in the two above
fionas_part.SCORERS['energy'] = score_energy
fionas_part.SCORERS['kids_ok'] = score_kids_ok


# ---------------------------------------------------------------------------
# Equations
# ---------------------------------------------------------------------------

TIME_FORMULAS = {
    "early evening": [["1", "x ≤ 18"], ["(19.5 − x) / 1.5", "18 < x < 19.5"], ["0", "x ≥ 19.5"]],
    "evening": [["0", "x ≤ 16.5"], ["(x − 16.5) / 1.5", "16.5 < x < 18"], ["1", "18 ≤ x ≤ 21"],
                ["(22.5 − x) / 1.5", "21 < x < 22.5"], ["0", "x ≥ 22.5"]],
    "night": [["0", "x ≤ 19.5"], ["(x − 19.5) / 1.5", "19.5 < x < 21"], ["1", "x ≥ 21"]],
}

# w = how wide the slope is, a = where the left slope starts
PRICE_FORMULAS = [
    ["w", [["(1 − importance / 10) · (max − min)", ""]]],
    ["a", [["min − w", "min > w"], ["0", "min ≤ w"]]],
    ["fit", [["0", "x < a"], ["(x − a) / (min − a)", "a ≤ x < min"], ["1", "min ≤ x ≤ max"],
             ["(max + w − x) / w", "max < x < max + w"], ["0", "x ≥ max + w"]]],
]

GROUP_FORMULAS = [
    ["w", [["(1 − importance / 10) · size", ""]]],
    ["fit", [["0", "x < size − w"], ["(x − size + w) / w", "size − w ≤ x < size"], ["1", "x ≥ size"]]],
]

KIDS_FORMULAS = [
    ["w", [["(1 − importance / 10) · x", ""]]],
    ["fit", [["1", "x ≤ age"], ["(age − x + w) / w", "age < x < age + w"], ["0", "x ≥ age + w"]]],
]

ENERGY_FORMULAS = [
    ["σ", [["1.15 − 0.0556 · importance", "importance < 9"],
           ["0.65 − 0.35 · (importance − 9)", "importance ≥ 9"]]],
    ["k", [["1.25", "word 1 or 5"], ["1", "word 2, 3, 4"]]],
    ["f(word)", [["1", "importance = 0"], ["e^(−(x − word)² / (2 · (k · σ)²))", "importance > 0"]]],
    ["fit", [["(1 − p) · f(low) + p · f(low + 1)", ""]]],
]


TRIP_FORMULAS = [
    ["minutes", [["wait + 60 / speed · x", ""]]],
    ["effort", [["hassle + perMin · minutes", ""]]],
    ["mode", [["the one with the lowest effort + cost / 5", ""]]],
    ["E", [["2.5 · (energy − 1)", ""]]],
    ["fit", [["1", "effort ≤ E"], ["0.5^((1 − special) · (effort − E))", "effort > E"]]],
]


def modes_table(modes):
    """The numbers behind the effort equation, for the ticked modes."""
    rows = [["", "hassle<br>(effort to use it)", "perMin<br>(effort per minute)", "wait<br>(min)", "speed<br>(km/h)"]]
    for mode in modes or ["walk"]:
        m = MODES[mode]
        rows.append([mode, m["hassle"], m["effort_per_min"], m["wait"], m["speed"]])
    return rows


# ---------------------------------------------------------------------------
# Graphs
# ---------------------------------------------------------------------------

def line(y, name="", on=True):
    return {"name": name, "on": on, "y": np.round(y, 3).tolist()}


def graph(title, x, step, ticks, lines, formulas, values):
    return {"title": title, "x": np.round(x, 3).tolist(), "step": step, "ticks": ticks,
            "lines": lines, "formulas": formulas, "values": values}


def time_graph(u):
    ticks = [[15, "15:00"], [16.5, "early evening"], [18, "18:00"], [19.5, "evening"],
             [21, "21:00"], [22.5, "night"], [24, "24:00"]]
    lines = [line(y, name, name in u["times"]) for name, y in marlenes_part.TIME_SETS.items()]
    formulas = [[name, rows] for name, rows in TIME_FORMULAS.items() if name in u["times"]]
    return graph("Time: x = start time", marlenes_part.T, 0.25, ticks, lines, formulas, [])


def price_graph(u):
    m = u["money"]
    x = np.linspace(0, 300, 301)
    y = fionas_part.money_membership(m["max"], m["importance"], m["min"], x=x)
    ticks = [[c, str(c)] for c in (0, 100, 200, 300)]
    values = [["min", m["min"]], ["max", m["max"]], ["importance", m["importance"]]]
    return graph("Price: x = ticket + travel (CHF)", x, 1, ticks, [line(y)], PRICE_FORMULAS, values)


def energy_graph(u):
    e = u["energy"]
    ticks = [[center, f"{word} {center}"] for word, center in marlenes_part.CENTERS.items()]
    lines = [line(marlenes_part.energy_curve(word, e["importance"]), word, on=False)
             for word in marlenes_part.CENTERS]
    lines.append(line(energy_level_curve(e["level"], e["importance"])))
    low = min(int(e["level"]), 4)
    values = [["energy", e["level"]], ["low", low], ["p", round(e["level"] - low, 2)], ["importance", e["importance"]]]
    return graph("Energy: x = event's energy", marlenes_part.ENERGY_UNIVERSE, 1, ticks, lines, ENERGY_FORMULAS, values)


def trip_graph(u):
    x = np.linspace(0, 60, 241)
    events = [{"distance_km": km, "repeats": "weekly"} for km in x]
    y = [fionas_part.score_distance(e, u, fionas_part.trip_for(e, u)) for e in events]
    ticks = [[km, f"{km} km"] for km in (0, 20, 40, 60)]
    values = [["energy", u["energy"]["level"]], ["special", SPECIAL["weekly"]]]
    g = graph("Travel: x = distance (km), weekly event", x, 1, ticks, [line(y)], TRIP_FORMULAS, values)
    g["table"] = modes_table(u["modes"])
    return g


def group_graph(u):
    g = u["group"]
    x = np.linspace(1, 10, 91)   # same as the slider: solo to 10+
    y = fionas_part.group_membership(g["size"], g["importance"], x=x)
    ticks = [[n, str(n)] for n in (1, 2, 4, 6, 8)] + [[10, "10+"]]
    values = [["size", g["size"]], ["importance", g["importance"]]]
    return graph("Group: x = event's capacity", x, 1, ticks, [line(y)], GROUP_FORMULAS, values)


def kids_graph(u):
    # the notebook fixes the event and varies the child's age. The user picks the age here,
    # so this is the same function with the event's minimum age along the bottom
    k = u["kids_ok"]
    age = k["age"]
    x = np.linspace(0, 18, 181)
    y = [fionas_part.kids_ok_membership(min_age, k["importance"], x=fionas_part.at(age))[0] for min_age in x]
    ticks = [[a, str(a)] for a in RATING_AGE.values()]
    values = [["age", age], ["importance", k["importance"]]]
    return graph("Kids: x = event's minimum age", x, 1, ticks, [line(y)], KIDS_FORMULAS, values)


def energy_why_graph(u, event):
    """Focused 'Why am I seeing this?' graph for Energy: only the user's curve + this event's dot."""
    e = u.get("energy")
    if not e or event is None:
        return None
    event_energy = event.get("energy")
    if event_energy is None:
        return None
    y = energy_level_curve(e["level"], e["importance"])
    mem = round(float(np.interp(event_energy, marlenes_part.ENERGY_UNIVERSE, y)), 3)
    x = marlenes_part.ENERGY_UNIVERSE
    ticks = [[c, f"{w} {c}"] for w, c in marlenes_part.CENTERS.items()]
    values = [["your level", e["level"]], ["importance", e["importance"]],
              ["event energy", event_energy], ["membership", mem]]
    g = graph(f"Why this energy? You {e['level']:.1f} (imp {e['importance']}) vs event {event_energy} → {mem:.2f}",
              x, 1, ticks, [line(y, f"you {e['level']:.1f}", on=True)], ENERGY_FORMULAS, values)
    g["marker"] = {"x": float(event_energy), "y": float(mem)}
    return g


def time_why_graph(u, event):
    """Focused time graph: only user's selected slots + event's start dot."""
    times = u.get("times") or []
    if not times or event is None:
        return None
    start = event.get("start")
    if start is None:
        return None
    ticks = [[15, "15:00"], [16.5, "early evening"], [18, "18:00"], [19.5, "evening"],
             [21, "21:00"], [22.5, "night"], [24, "24:00"]]
    # only the selected slots, highlighted
    lines = [line(marlenes_part.TIME_SETS[name], name, on=True) for name in times if name in marlenes_part.TIME_SETS]
    mus = marlenes_part.time_membership(start)
    selected = [mus[t] for t in times if t in mus]
    # generous OR the app uses for scoring
    why = round(float(1 - np.prod([1 - m for m in selected])) if selected else 0.0, 3) if selected else 0.0
    # marker is the best membership among selected slots
    my = max(selected) if selected else 0.0
    values = [["your times", ", ".join(times)], ["event start", start], ["membership", my], ["OR score", why]]
    g = graph(f"Why this time? Your {', '.join(times)} vs {start:.2f}h → {my:.2f} (OR {why:.2f})",
              marlenes_part.T, 0.25, ticks, lines, [[n, r] for n, r in TIME_FORMULAS.items() if n in times], values)
    g["marker"] = {"x": float(start), "y": float(my)}
    return g


def price_why_graph(u, event, trip=None):
    """Focused price graph: user's budget curve + event's total cost dot."""
    m = u.get("money")
    if not m or event is None:
        return None
    if trip is None:
        trip = fionas_part.trip_for(event, u)
    total = round(event["price"] + trip["cost_each"], 2)
    x = np.linspace(0, 300, 301)
    y = fionas_part.money_membership(m["max"], m["importance"], m["min"], x=x)
    # find membership at total
    mem = float(np.interp(total, x, y))
    # clamp x view to show both budget and event
    xmax = max(120, total + 30, m["max"] + 30)
    xmax = min(300, xmax)
    ticks = [[c, str(c)] for c in (0, 50, 100, 150, 200) if c <= xmax]
    if xmax not in [t[0] for t in ticks]:
        ticks.append([xmax, str(int(xmax))])
    values = [["min", m["min"]], ["max", m["max"]], ["importance", m["importance"]],
              ["event cost", total], ["membership", round(mem, 2)]]
    g = graph(f"Why this price? Your {m['min']}-{m['max']} CHF (imp {m['importance']}) vs {total} CHF → {mem:.2f}",
              x, 1, ticks, [line(y, f"{m['min']}-{m['max']} CHF", on=True)], PRICE_FORMULAS, values)
    # keep full x but marker tells where to look; viewer will autoscale via ticks
    g["marker"] = {"x": float(total), "y": float(round(mem, 3))}
    g["xlim"] = [0, float(xmax)]
    return g


def group_why_graph(u, event):
    """Focused group graph: user's group size curve + event's capacity dot."""
    g_cfg = u.get("group")
    if not g_cfg or event is None:
        return None
    size = g_cfg["size"]
    imp = g_cfg["importance"]
    cap = event.get("capacity")
    if cap is None:
        return None
    x = np.linspace(1, 10, 91)
    y = fionas_part.group_membership(size, imp, x=x)
    mem = float(np.interp(cap, x, y))
    ticks = [[n, str(n)] for n in (1, 2, 4, 6, 8)] + [[10, "10+"]]
    values = [["your group", size], ["importance", imp], ["event capacity", cap], ["membership", round(mem, 2)]]
    g = graph(f"Why this group? You {size} (imp {imp}) vs cap {cap} → {mem:.2f}",
              x, 1, ticks, [line(y, f"group {size}", on=True)], GROUP_FORMULAS, values)
    g["marker"] = {"x": float(cap), "y": float(round(mem, 3))}
    return g


def trip_why_graph(u, event, trip=None):
    """Focused travel graph: distance vs travel score + event's distance dot."""
    if not u.get("energy") or event is None:
        return None
    if trip is None:
        trip = fionas_part.trip_for(event, u)
    km = event.get("distance_km", trip.get("km", 0))
    # reuse trip curve but focused view: same x as trip_graph
    x = np.linspace(0, 60, 241)
    events = [{"distance_km": v, "repeats": event.get("repeats", "weekly")} for v in x]
    y = [fionas_part.score_distance(e, u, fionas_part.trip_for(e, u)) for e in events]
    # membership at this event's distance
    mem = float(fionas_part.score_distance(event, u, trip))
    ticks = [[k, f"{k} km"] for k in (0, 10, 20, 30, 40, 60) if k <= 60]
    values = [["your energy", u["energy"]["level"]], ["modes", ", ".join(u.get("modes") or ["walk"])],
              ["event km", round(km, 1)], ["membership", round(mem, 2)], ["mode", trip.get("mode", "")]]
    g = graph(f"Why this travel? {km:.1f} km via {trip.get('mode','?')} → {mem:.2f}",
              x, 1, ticks, [line(np.array(y), "travel", on=True)], TRIP_FORMULAS, values)
    g["marker"] = {"x": float(km), "y": float(mem)}
    g["table"] = modes_table(u.get("modes"))
    return g


def graphs(u):
    """All graphs for the user's answers (same JSON as /api/search)."""
    result = {
        "time": time_graph(u),
        "price": price_graph(u),
        "energy": energy_graph(u),
        "trip": trip_graph(u),
        "group": group_graph(u),
    }
    if u.get("kids_ok"):
        result["kids"] = kids_graph(u)
    return result
