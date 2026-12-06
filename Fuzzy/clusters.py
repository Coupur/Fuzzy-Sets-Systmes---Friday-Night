"""
The three kinds of night: all events grouped by start time and energy with fuzzy c-means
(Book I pp. 82-85, m = 2). Every event belongs to every kind with a membership 0-1, and the
memberships of one event add up to 1. Some events sit in between, e.g. Comedy open mic is
50% out and about, 27% calm evening and 23% big night out.

    KINDS                  the names, calm to lively
    CENTERS                where each kind sits: [start time, energy]
    KIND_OF                {event name: [membership in each kind]}
    kind_of(start, energy) the same for any point on the map

The clusters are made once, when the app starts, from all events, so they're the same for every
user. They don't change the ranking: they're a way to explain and browse the events.

The maths is the same as skfuzzy.cluster.cmeans (the course library), written with numpy like
marlenes_part.py so the app only needs numpy. Checked: the same centers and memberships.

Run this file on its own to see the kinds, and the fuzzy partition coefficient for 2-5 clusters:
    python Fuzzy/clusters.py
"""

import numpy as np

try:
    from Fuzzy.event_data import EVENTS
except ImportError:   # when this file is run on its own
    from event_data import EVENTS


M = 2   # fuzzifier: close to 1 = crisp clusters, bigger = fuzzier. 2 is the usual choice

# named after where their centers are (see the bottom of the file), calm to lively
KINDS = ['Calm evening', 'Out and about', 'Big night out']


def scale(start, energy):
    """Start time (15-24 h) and energy (1-5) both to 0-1, the universes from marlenes_part.
    So one energy level counts as much as 2 h 15 min."""
    return np.column_stack([(np.asarray(start, float) - 15) / 9, (np.asarray(energy, float) - 1) / 4])


def memberships(points, centers, m=M):
    """How much each point belongs to each cluster:  u = 1 / sum over j of (d_k / d_j)^(2 / (m - 1)).
    One row per cluster, one column per point. Every column adds up to 1."""
    d = np.linalg.norm(points[None, :, :] - centers[:, None, :], axis=2)
    d = np.fmax(d, np.finfo(float).eps)   # a point right on a center: no division by 0
    u = d ** (-2 / (m - 1))
    return u / u.sum(axis=0)


def cmeans(points, c, m=M, error=1e-6, maxiter=1000, seed=42):
    """Fuzzy c-means, the same steps as skfuzzy.cluster.cmeans:
    start with random memberships u, then repeat
        centers = mean of the points, each weighted with u^m
        u       = memberships of the points for these centers
    until u stops changing. Returns the centers, u and the fuzzy partition coefficient
    (FPC: 1 = crisp, 1/c = as fuzzy as it gets). The seed only sets the random start."""
    u = np.random.RandomState(seed).rand(c, len(points))
    u /= u.sum(axis=0)
    for _ in range(maxiter):
        um = np.fmax(u, np.finfo(float).eps) ** m
        centers = um @ points / um.sum(axis=1, keepdims=True)
        new = memberships(points, centers, m)
        done = np.linalg.norm(new - u) < error
        u = new
        if done:
            break
    fpc = float((u ** 2).sum() / len(points))
    return centers, u, fpc


# ---------------------------------------------------------------------------
# The three kinds of night, made once from all events
# ---------------------------------------------------------------------------

POINTS = scale([e['start'] for e in EVENTS], [e['energy'] for e in EVENTS])
_centers, _u, FPC = cmeans(POINTS, len(KINDS))
_order = np.argsort(_centers[:, 1])   # calm to lively, so the names always fit
_SCALED = _centers[_order]

CENTERS = [[round(float(15 + 9 * t), 2), round(float(1 + 4 * e), 2)] for t, e in _SCALED]
KIND_OF = {e['name']: [round(float(x), 3) for x in _u[_order][:, i]] for i, e in enumerate(EVENTS)}


def kind_of(start, energy):
    """How much a point (start time, energy) belongs to each kind, e.g. the user's selection."""
    u = memberships(scale([start], [energy]), _SCALED)[:, 0]
    return [round(float(x), 3) for x in u]


# Run this file on its own to test it:  python Fuzzy/clusters.py
if __name__ == "__main__":
    clock = lambda h: f"{int(h)}:{round(h % 1 * 60):02d}"

    print("Fuzzy partition coefficient (1 = crisp, 1/c = as fuzzy as it gets):")
    for c in (2, 3, 4, 5):
        print(f"  {c} clusters: {cmeans(POINTS, c)[2]:.2f}")

    main = np.argmax([KIND_OF[e['name']] for e in EVENTS], axis=1)
    print("\nThe three kinds of night (with their most typical events):")
    for k, (name, (t, e)) in enumerate(zip(KINDS, CENTERS)):
        typical = sorted(EVENTS, key=lambda ev: -KIND_OF[ev['name']][k])[:4]
        print(f"  {name:<14} energy {e:.1f}, around {clock(t)}, main kind of {int((main == k).sum())} events: "
              + ", ".join(ev['name'] for ev in typical) + ", ...")

    top = np.max([KIND_OF[e['name']] for e in EVENTS], axis=1)
    print(f"\n{int((top > 0.7).sum())} of {len(EVENTS)} events belong over 70% to one kind.")
    print("In between (no kind over 50%):")
    for e, t in zip(EVENTS, top):
        if t < 0.5:
            print(f"  {e['name']:<34} " + ", ".join(f"{n} {u:.0%}" for n, u in zip(KINDS, KIND_OF[e['name']])))
