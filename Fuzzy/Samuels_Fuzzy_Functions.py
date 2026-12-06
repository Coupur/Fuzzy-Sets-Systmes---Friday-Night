"""
Sam's part: how to get to an event (distance, best way to get there, cost) and how well
that trip fits the user's energy. fionas_part.py uses plan_trip() and trip_score() in the ranking.
"""

import math

if __package__:
    from Fuzzy.event_data import EVENTS, SAMPLE_USER
else:
    from event_data import EVENTS, SAMPLE_USER


# speed in km/h, wait in minutes, hassle = effort just for using it, effort per minute of travel
MODES = {
    "walk":   {"speed": 5,  "wait": 0,  "hassle": 0.0, "effort_per_min": 0.15},
    "bike":   {"speed": 15, "wait": 2,  "hassle": 0.5, "effort_per_min": 0.12},
    "public": {"speed": 25, "wait": 10, "hassle": 1.5, "effort_per_min": 0.05},
    "car":    {"speed": 35, "wait": 10, "hassle": 2.0, "effort_per_min": 0.04},
    "taxi":   {"speed": 35, "wait": 8,  "hassle": 1.5, "effort_per_min": 0.02},
}

DETOUR = 1.3                # roads aren't straight
CHF_PER_EFFORT_POINT = 5    # CHF 5 feels about as bad as 1 point of effort
BERN = {"name": "Bern HB", "lat": 46.9490, "lon": 7.4391}

# how special an event is: the more special, the less a long trip matters
SPECIAL = {"weekly": 0.1, "monthly": 0.3, "seasonal": 0.5, "once": 0.7, "yearly": 1.0}


def distance_km(origin, event):
    if "lat" not in event:
        return event["distance_km"]
    dy = (event["lat"] - origin["lat"]) * 111
    dx = (event["lon"] - origin["lon"]) * 111 * math.cos(math.radians(origin["lat"]))
    return math.sqrt(dx * dx + dy * dy) * DETOUR


def cost_per_person(mode, km, group_size):
    if mode == "public":
        return 3.0 if km <= 5 else 3.0 + 0.30 * km
    if mode == "taxi":
        taxis = math.ceil(group_size / 4)
        return taxis * (6.80 + 3.80 * km) / group_size
    if mode == "car":
        cars = math.ceil(group_size / 5)
        return cars * (0.20 * km + 5) / group_size
    return 0.0   # walk, bike


def plan_trip(origin, modes, group_size, event):
    km = distance_km(origin, event)

    options = []
    for mode in modes:
        if mode not in MODES:
            continue
        m = MODES[mode]
        minutes = m["wait"] + km / m["speed"] * 60
        options.append({
            "mode": mode,
            "minutes": round(minutes),
            "cost_each": round(cost_per_person(mode, km, group_size), 2),
            "effort": m["hassle"] + minutes * m["effort_per_min"],   # not rounded, so the score is smooth
        })

    # easiest way there, counting money as effort too
    options.sort(key=lambda o: o["effort"] + o["cost_each"] / CHF_PER_EFFORT_POINT)
    best = options[0]

    return {
        "km": round(km, 1),
        "mode": best["mode"],
        "minutes": best["minutes"],
        "cost_each": best["cost_each"],
        "effort": best["effort"],
        "options": options,
    }


def trip_score(trip, energy_level, event):
    energy = (energy_level - 1) * 2.5   # energy 1-5 -> 0-10, same scale as effort

    if trip["effort"] <= energy:
        match = 1.0
    else:
        match = 2 ** -(trip["effort"] - energy)   # halves for every point too hard

    special = SPECIAL.get(event.get("repeats"), 0)
    return match ** (1 - special)


# Run this file on its own to test it:  python Fuzzy/Samuels_Fuzzy_Functions.py
if __name__ == "__main__":
    group_size = SAMPLE_USER["group"]["size"]
    energy_level = SAMPLE_USER["energy"]["level"]
    for event in EVENTS:
        trip = plan_trip(BERN, SAMPLE_USER["modes"], group_size, event)
        score = trip_score(trip, energy_level, event)
        print(f"{score:.2f}  {event['name'][:30]:<30} {trip['km']:>5} km  {trip['mode']:<6} "
              f"{trip['minutes']:>3} min  CHF {trip['cost_each']:.2f}  ({event.get('repeats', '')})")
