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
    marker    only on the ticket page ("Why am I seeing this?"): {x, y}, where this event sits on the curve

The ticket page's graphs (app.py /api/explain) are energy_why_graph(answers, event), time_why_graph,
price_why_graph, group_why_graph, trip_why_graph and kids_why_graph: one graph each, with the event's dot.

It also scores energy and kids with the page's answers (see "Scores for the website" below),
and makes the evening map on the results page (see "Evening map" at the bottom):

    evening_map(answers)  ->  {"kinds": [...], "you": {...}, "bubble": [...], "events": {...}}
"""

import numpy as np

from Fuzzy import clusters, fionas_part, marlenes_part
from Fuzzy.Samuels_Fuzzy_Functions import BERN, MODES, SPECIAL, distance_km
from Fuzzy.event_data import EVENTS, RATING_AGE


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
    clock = f"{int(start)}:{round(start % 1 * 60):02d}"
    g = graph(f"Why this time? Your {', '.join(times)} vs {clock} → {my:.2f} (OR {why:.2f})",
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
    # zoom in on the budget, where its soft slope reaches 0 (max + w, as in money_membership) and the event
    # (with a taxi an event can cost more than 300)
    end = m["max"] + (10 - m["importance"]) / 10 * fionas_part.MONEY_SOFTNESS * (m["max"] - m["min"])
    xmax = int(np.ceil(max(120, total + 30, end + 10) / 10) * 10)
    x = np.linspace(0, xmax, xmax * 4 + 1)   # every 25 centimes, so a crisp "Must" edge is drawn where it is
    y = fionas_part.money_membership(m["max"], m["importance"], m["min"], x=x)
    # the same number as the price score in the list
    mem = float(fionas_part.money_membership(m["max"], m["importance"], m["min"], x=fionas_part.at(total))[0])
    ticks = [[c, str(c)] for c in range(0, xmax + 1, 50 if xmax <= 250 else 100)]
    values = [["min", m["min"]], ["max", m["max"]], ["importance", m["importance"]],
              ["event cost", total], ["membership", round(mem, 2)]]
    g = graph(f"Why this price? Your {m['min']}-{m['max']} CHF (imp {m['importance']}) vs {total} CHF → {mem:.2f}",
              x, 1, ticks, [line(y, f"{m['min']}-{m['max']} CHF", on=True)], PRICE_FORMULAS, values)
    g["marker"] = {"x": float(total), "y": round(mem, 3)}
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
    # the same number as the group score in the list
    mem = float(fionas_part.group_membership(size, imp, x=fionas_part.at(cap))[0])
    ticks = [[n, str(n)] for n in (1, 2, 4, 6, 8)] + [[10, "10+"]]
    values = [["your group", size], ["importance", imp], ["event capacity", cap], ["membership", round(mem, 2)]]
    g = graph(f"Why this group? You {size} (imp {imp}) vs cap {cap} → {mem:.2f}",
              x, 1, ticks, [line(y, f"group {size}", on=True)], GROUP_FORMULAS, values)
    # the axis ends at "10+" like the slider, so a bigger event sits at the end (most have room for more than 10)
    g["marker"] = {"x": float(min(cap, 10)), "y": round(mem, 3)}
    return g


def kids_why_graph(u, event):
    """Kids graph as on the questions page (the event's minimum age along the bottom) + this event's dot."""
    k = u.get("kids_ok")
    if not k or event is None:
        return None
    g = kids_graph(u)
    event_age = RATING_AGE[event["rating"]]
    # the same number as the kids score in the list (score_kids_ok)
    mem = float(fionas_part.kids_ok_membership(event_age, k["importance"], x=fionas_part.at(k["age"]))[0])
    g["title"] = f"Why kids ok? Youngest {k['age']} (imp {k['importance']}) vs event from {event_age} → {mem:.2f}"
    g["values"] += [["event minimum age", event_age], ["membership", round(mem, 2)]]
    g["marker"] = {"x": float(event_age), "y": round(mem, 3)}
    return g


def trip_why_graph(u, event, trip=None):
    """Focused travel graph: distance vs travel score + event's distance dot."""
    if not u.get("energy") or event is None:
        return None
    if trip is None:
        trip = fionas_part.trip_for(event, u)
    # from where the user starts (the event's distance_km is from Bern HB). Not trip["km"]: that one is
    # rounded to 0.1 km, and for a tired user the curve is so steep near 0 km that the dot would miss it
    km = distance_km(u.get("from") or BERN, event)
    # same x as trip_graph, longer if the event is further away than 60 km
    end = max(60, int(np.ceil(km / 10) * 10))
    x = np.linspace(0, end, end * 4 + 1)
    # this event's curve: how special it is (repeats) changes how much a long trip matters
    events = [{"distance_km": v, "repeats": event.get("repeats", "weekly")} for v in x]
    y = [fionas_part.score_distance(e, u, fionas_part.trip_for(e, u)) for e in events]
    # membership at this event's distance
    mem = float(fionas_part.score_distance(event, u, trip))
    ticks = [[k, f"{k} km"] for k in range(0, end + 1, 10 if end <= 60 else 20)]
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


# ---------------------------------------------------------------------------
# Evening map
# Every event at (start time, energy), coloured by its kind of night (clusters.py).
# What the user picked is the fuzzy set "close to what I picked":
#     close(t, e) = time fit(t) · energy fit(e)
# the same time and energy fits as in the ranking, joined with the product (a fuzzy AND).
# The bubble on the map is drawn from its alpha-cuts, so an event inside the 80% line
# fits the user's times and energy at least 80%.
# ---------------------------------------------------------------------------

BUBBLE = [0.2, 0.35, 0.5, 0.65, 0.8, 0.95]   # the alpha-cuts, drawn on top of each other


def time_fit_curve(u):
    """Time fit over T (15-24 h): the ticked times joined with Fiona's generous OR, as in score_time.
    No time ticked: time is left out of the ranking, so every time fits."""
    times = u.get("times") or []
    if not times:
        return np.ones_like(marlenes_part.T)
    return 1 - np.prod([1 - marlenes_part.TIME_SETS[t] for t in times], axis=0)


def stretches(mask):
    """[first, last] index of every stretch where mask is True."""
    edges = np.flatnonzero(np.diff(np.concatenate([[0], mask.astype(int), [0]])))
    return edges.reshape(-1, 2) - [0, 1]


def drop_flat(points):
    """Leaves out the points in the middle of a flat stretch (the line looks the same)."""
    return [p for i, p in enumerate(points)
            if i in (0, len(points) - 1) or not points[i - 1][1] == p[1] == points[i + 1][1]]


def alpha_cut(alpha, t_fit, e_fit, every=5):
    """Where close(t, e) = t_fit(t) · e_fit(e) is at least alpha, as polygons of [start, energy] points.
    Goes along the time axis in 3 min steps: at each time, the energies that are close enough."""
    T, E = marlenes_part.T[::every], marlenes_part.ENERGY_UNIVERSE
    lo, hi = np.full(len(T), np.nan), np.full(len(T), np.nan)
    for i, ft in enumerate(t_fit[::every]):
        inside = np.flatnonzero(ft * e_fit >= alpha)
        if len(inside):
            lo[i], hi[i] = E[inside[0]], E[inside[-1]]
    shapes = []
    for a, b in stretches(~np.isnan(lo)):
        top = drop_flat([[T[i], hi[i]] for i in range(a, b + 1)])
        bottom = drop_flat([[T[i], lo[i]] for i in range(b, a - 1, -1)])
        shapes.append(np.round(top + bottom, 3).tolist())
    return shapes


def nearest(start, core):
    """The start time closest to this one that the user picked fully (time fit 1)."""
    return min((min(max(start, a), b) for a, b in core), key=lambda t: abs(t - start))


def evening_map(u):
    """Everything the evening map needs for the user's answers (same JSON as /api/search).

    kinds    the three kinds of night: name and center [start, energy]
    you      level  = the user's energy
             core   = the times the user picked fully (time fit 1), [from, to] for each stretch
             start  = centre of gravity of the time fit, the x of the user's point
             kind   = how much that point belongs to each kind of night
    bubble   the alpha-cuts of "close to what I picked": alpha and polygons
    events   for each event: close (0-1), near = the closest point the user picked fully,
             hours / levels = how far the event is from it (+ = later / livelier)
    """
    level, importance = u["energy"]["level"], u["energy"]["importance"]
    T = marlenes_part.T
    t_fit = time_fit_curve(u)
    e_fit = energy_level_curve(level, importance)
    core = [[round(float(T[a]), 2), round(float(T[b]), 2)] for a, b in stretches(t_fit > 1 - 1e-9)]
    start = float(np.sum(T * t_fit) / np.sum(t_fit))

    events = {}
    for e in EVENTS:
        # the ranking's own time and energy scores, so the map and the event page agree
        time, energy = fionas_part.score_time(e, u, None), score_energy(e, u, None)
        close = (1 if time is None else time) * (1 if energy is None else energy)
        near = nearest(e["start"], core)
        events[e["name"]] = {"close": round(close, 3), "near": [near, level],
                             "hours": round(e["start"] - near, 2), "levels": round(e["energy"] - level, 2)}

    return {
        "kinds": [{"name": n, "center": c} for n, c in zip(clusters.KINDS, clusters.CENTERS)],
        "you": {"level": level, "core": core, "start": round(start, 2), "kind": clusters.kind_of(start, level)},
        "bubble": [{"alpha": a, "shapes": alpha_cut(a, t_fit, e_fit)} for a in BUBBLE],
        "events": events,
    }
