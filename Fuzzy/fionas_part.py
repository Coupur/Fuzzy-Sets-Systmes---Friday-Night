"""
Fiona's part: money, group size and "can kids come" membership functions,
the relevance score. The data is in event_data.py.

    rank(user)  ->  list of events, best first, each with its scores
"""

import numpy as np

try:
    # when app.py uses this file
    from Fuzzy.marlenes_part import energy_membership, time_membership, keyword_fit, date_passes
    from Fuzzy.Samuels_Fuzzy_Functions import plan_trip, trip_score, BERN
    from Fuzzy.event_data import EVENTS, SAMPLE_USER, RATING_AGE
except ImportError:
    # when this file is run on its own
    from marlenes_part import energy_membership, time_membership, keyword_fit, date_passes
    from Samuels_Fuzzy_Functions import plan_trip, trip_score, BERN
    from event_data import EVENTS, SAMPLE_USER, RATING_AGE

def shape(a, b, c, d, x):
    """Trapezoid fuzzy set: rises from a to b, stays at 1 until c, falls to d."""
    up = (x >= a).astype(float) if b == a else (x - a) / (b - a)
    down = (x <= d).astype(float) if d == c else (d - x) / (d - c)
    return np.clip(np.minimum(up, down), 0, 1)


# ---------------------------------------------------------------------------
# Money range membership function
# ---------------------------------------------------------------------------

MONEY = np.linspace(0, 300, 1501)

MONEY_SOFTNESS = 1.0 # how wide the slopes get at importance 0 (1.0 = as wide as the range)


def money_membership(max_money, importance, min_money=0, x=MONEY):
    """Fuzzy set for 'how much I want to spend' in CHF.

    max_money   upper end of the range
    min_money   lower end of the range (default 0)
    importance  0-10: 10 = crisp rectangle, 0 = very soft slopes
    """
    importance = float(np.clip(importance, 0, 10))
    softness = (10 - importance) / 10                         # 0 = crisp, ..., 1 = very soft slope
    w = softness * MONEY_SOFTNESS * (max_money - min_money)

    a = max(min_money - w, 0)
    b = min_money
    c = max_money
    d = max_money + w
    return shape(a, b, c, d, x)


# ---------------------------------------------------------------------------
# Group size membership function
# ---------------------------------------------------------------------------

PEOPLE = np.linspace(0, 20, 1001)

GROUP_SOFTNESS = 1.0


def group_membership(size, importance, x=PEOPLE):
    """Fuzzy set for 'a group of at least this size'.

    size        the group size (number of people)
    importance  0-10: 10 = crisp  (rectangle), 0 = very soft ramp
    """
    importance = float(np.clip(importance, 0, 10))
    softness = (10 - importance) / 10
    w = softness * GROUP_SOFTNESS * size

    a = max(size - w, 0)    # the ramp starts here (not below 0)
    b = size                # from here on the membership is 1
    top = x.max()
    return shape(a, b, top, top, x)


# ---------------------------------------------------------------------------
# "Can kids come?" membership function
# (not the same as the fuzzy keyword "Is it for kids?")
# ---------------------------------------------------------------------------

AGE = np.linspace(0, 18, 1801)
KIDS_OK_SOFTNESS = 1.0


def kids_ok_membership(min_age, importance, x=AGE):
    """Fuzzy set 'for a child of this age it's OK to attend the event'.

    min_age     minimum age of the event (like a film rating: 0, 6, 18 etc.)
    importance  0-10: 10 = crisp step (rectangle), 0 = very soft ramp
    x           the age of the child
    """
    importance = float(np.clip(importance, 0, 10))
    softness = (10 - importance) / 10
    w = softness * KIDS_OK_SOFTNESS * min_age

    a = max(min_age - w, 0)
    top = x.max()
    return shape(a, min_age, top, top, x)


# ---------------------------------------------------------------------------
# Score of one event for each criterion
# ---------------------------------------------------------------------------

def at(x):
    return np.array([float(x)]) # reads the curve at that point


def trip_for(event, u):
    """How do we get to the event? (Sam's plan_trip with the user's answers)"""
    origin = u.get('from') or BERN
    modes = u.get('modes') or ['walk']
    group_size = (u.get('group') or {}).get('size', 1)
    return plan_trip(origin, modes, group_size, event)


# Every score function gets (event, u, trip) and returns a score 0-1, or None if not used.

def score_money(event, u, trip):
    if u.get('money') is None:
        return None
    m = u['money']
    total_cost = event['price'] + trip['cost_each']
    return float(money_membership(m['max'], m['importance'], m['min'], x=at(total_cost))[0])


def score_group(event, u, trip):
    if u.get('group') is None:
        return None
    g = u['group']
    return float(group_membership(g['size'], g['importance'], x=at(event['capacity']))[0])


def score_kids_ok(event, u, trip):
    if u.get('kids_ok') is None: # no kids come -> this criterion is left out
        return None
    k = u['kids_ok']
    # movie ratings as ages: G 0, PG 6, PG-13 12, R 16, NC-17 18
    event_age = RATING_AGE[event['rating']]
    allowed_age = k['age']
    return float(kids_ok_membership(event_age, k['importance'], x=at(allowed_age))[0])


def score_energy(event, u, trip):
    if u.get('energy') is None:
        return None
    e = u['energy']
    return energy_membership(e['word'], e['importance'], event['energy'])


def score_time(event, u, trip):
    if not u.get('times'): # no time selected -> this criterion is left out
        return None
    mu = time_membership(event['start'])
    # the user can tick several times: the event fits if it fits ONE of them (generous OR)
    return generous_or([mu[t] for t in u['times']])


def score_distance(event, u, trip):
    """How well the trip fits the user's energy (Sam's trip_score)."""
    energy_level = (u.get('energy') or {}).get('level', 3)    # 3 if missing
    return trip_score(trip, energy_level, event)


def generous_or(mu):
    """1 - product of (1 - score): high as soon as one score is high."""
    return float(1 - np.prod(1 - np.asarray(mu, float)))


def keyword_importances(u):
    """The selected keywords with their importance (0-10): {keyword: importance}.
    Keywords with importance 0 are left out. Works with a dict {keyword: importance}
    and with the list of keywords + one importance for each one of them."""
    kws = u.get('keywords')
    if not kws:
        return {}
    if not isinstance(kws, dict):
        kws = {k: u.get('keyword_importance', DEFAULT_WEIGHT) for k in kws}
    return {k: imp for k, imp in kws.items() if imp > 0}


# Keywords: Marlene's values are averaged, so a missing keyword lowers the score, and a missing
# keyword with a high importance lowers it more. All there -> 1, none there -> 1 - average importance
def score_keywords(event, u, trip):
    imps = keyword_importances(u)
    if not imps: # no keywords selected
        return None
    betas = {k: float(np.clip(imp / 10, 0, 1)) for k, imp in imps.items()}    # slider 0-10 -> 0-1
    total = sum(keyword_fit(1 if k in event['keywords'] else 0, b) for k, b in betas.items())
    fit = total / len(betas)
    beta = sum(betas.values()) / len(betas)
    return 1 + (fit - beta) / 2


SCORERS = {
    'money': score_money,
    'group size': score_group,
    'kids_ok': score_kids_ok,
    'energy': score_energy,
    'time': score_time,
    'distance': score_distance,
    'keywords': score_keywords,
}


# ---------------------------------------------------------------------------
# Relevance of the events
# ---------------------------------------------------------------------------
DEFAULT_WEIGHT = 5   # importance for criteria like time

def weight(name, u, score):
    """The importance (0-10) of one criterion is used as the weight in the average.
    If the importance is 10 and the event doesn't fulfill the criterion, the weight is doubled (20)."""
    if name == 'keywords':
        imps = keyword_importances(u)
        w = sum(imps.values()) / len(imps) if imps else DEFAULT_WEIGHT # average of the keyword importances
    else:
        key = {'money': 'money', 'group size': 'group', 'kids_ok': 'kids_ok', 'energy': 'energy'}.get(name)
        w = u[key]['importance'] if key and u.get(key) else DEFAULT_WEIGHT
    if w >= 10 and score == 0:
        w = 2 * w
    return w


def weighted_average(scores, weights):
    """Calculated the weighted average. If importance == 0, criterion is ignored."""
    if not scores:
        return 1.0
    if sum(weights) == 0:
        return float(np.mean(scores))
    return float(np.dot(scores, weights) / sum(weights))


def relevance(event, u, trip=None):
    """Relevance of one event for the user's wishes"""
    if trip is None:
        trip = trip_for(event, u)
    scores = {name: f(event, u, trip) for name, f in SCORERS.items()}
    scores = {k: v for k, v in scores.items() if v is not None}
    weights = [weight(k, u, s) for k, s in scores.items()]
    return weighted_average(list(scores.values()), weights), scores

TIME_SLOTS = {'early evening': (15, 18), 'evening': (18, 21), 'night': (21, 24)}   # start hours

def crisp_filter(u, events=EVENTS):
    """Crisp baseline: every wish is a yes/no rule, an event is shown only if ALL rules pass.
    Returns the events sorted by date and price since there is no ranking."""
    shown = []
    for e in events:
        if not date_passes(e['date'], u.get('dateFrom'), u.get('dateTo')):
            continue
        trip = trip_for(e, u)
        level = round((u.get('energy') or {}).get('level', 3))
        ok = True
        if u.get('times'):
            ok &= any(TIME_SLOTS[t][0] <= e['start'] < TIME_SLOTS[t][1] for t in u['times'])
        if u.get('money'):
            ok &= u['money']['min'] <= e['price'] + trip['cost_each'] <= u['money']['max']
        if u.get('group'):
            ok &= e['capacity'] >= u['group']['size']
        if u.get('kids_ok'):
            ok &= RATING_AGE[e['rating']] <= u['kids_ok']['age']
        if u.get('energy'):
            ok &= abs(e['energy'] - level) <= 1         # event energy at most 1 level away
            ok &= trip['effort'] <= (level - 1) * 2.5   # trip not harder than my energy
        if u.get('keywords'):           # must have at least one selected keyword
            ok &= any(k in e['keywords'] for k in u['keywords'])
        if ok:
            shown.append(e)
    return sorted(shown, key=lambda e: (e['date'], e['price']))


def first_drop_reason(event, u, trip=None):
    """All crisp rules that fail for this event, as 'reason: importance, ...'.
    Returns '—' if no rule fails (i.e. event is in crisp list)."""
    if trip is None:
        trip = trip_for(event, u)
    level = round((u.get('energy') or {}).get('level', 3))
    reasons = []
    # order matches crisp_filter
    if not date_passes(event['date'], u.get('dateFrom'), u.get('dateTo')):
        reasons.append(f"date: {DEFAULT_WEIGHT}")
    if u.get('times'):
        if not any(TIME_SLOTS[t][0] <= event['start'] < TIME_SLOTS[t][1] for t in u['times']):
            reasons.append(f"time: {DEFAULT_WEIGHT}")
    if u.get('money'):
        total = event['price'] + trip['cost_each']
        if not (u['money']['min'] <= total <= u['money']['max']):
            reasons.append(f"money: {u['money']['importance']}")
    if u.get('group'):
        if not (event['capacity'] >= u['group']['size']):
            reasons.append(f"group size: {u['group']['importance']}")
    if u.get('kids_ok'):
        if not (RATING_AGE[event['rating']] <= u['kids_ok']['age']):
            reasons.append(f"kids_ok: {u['kids_ok']['importance']}")
    if u.get('energy'):
        if not (abs(event['energy'] - level) <= 1 and trip['effort'] <= (level - 1) * 2.5):
            reasons.append(f"energy: {u['energy']['importance']}")
    if u.get('keywords'):
        imps = keyword_importances(u)
        need = list(imps.keys()) if imps else (u['keywords'] if isinstance(u['keywords'], list) else [])
        if need and not any(k in event['keywords'] for k in need):
            avg = sum(imps.values()) / len(imps) if imps else u.get('keyword_importance', DEFAULT_WEIGHT)
            reasons.append(f"keywords: {avg:g}")
    return ", ".join(reasons) if reasons else "—"


def all_drop_reasons(event, u, trip=None):
    """Alias for first_drop_reason (now returns all reasons)."""
    return first_drop_reason(event, u, trip)


def rank(u, events=EVENTS):
    """All events with their relevance, best first.

    Events outside the chosen dates are not shown at all (crisp date filter).
    Each row also has the trip (how to get there) and the total cost (ticket + travel).
    Returns a plain list of dicts (not a pandas pd.DataFrame(rank(user)))
    """
    rows = []
    for e in events:
        if not date_passes(e['date'], u.get('dateFrom'), u.get('dateTo')):   # Marlene's date filter
            continue
        trip = trip_for(e, u)
        total, scores = relevance(e, u, trip)
        rows.append(dict(event=e['name'], relevance=total, **scores,
                         total_cost=round(e['price'] + trip['cost_each'], 2), trip=trip))
    rows.sort(key=lambda r: r['relevance'], reverse=True)
    return rows


# Run this file on its own to test it:  python Fuzzy/fionas_part.py
if __name__ == "__main__":
    ranking = rank(SAMPLE_USER)
    # fuzzy ranking
    for r in ranking:
        scores = "  ".join(f"{k} {v:.2f}" for k, v in r.items()
                           if k not in ('event', 'relevance', 'total_cost', 'trip'))
        print(f"{r['relevance']:.2f}  {r['event']:<22} {scores}  ({r['trip']['mode']}, CHF {r['total_cost']})")

    # comparison with crisp filter
    crisp = crisp_filter(SAMPLE_USER)
    crisp_names = {e['name'] for e in crisp}
    print("\nNumber of events the crisp filter lets through:", len(crisp))
    print("Number of events the fuzzy system ranks:", len(ranking))
    print("Events that pass the crisp filter:", [e['name'] for e in crisp])

    print("\nFuzzy ranking compared with the crisp filter:")
    event_by_name = {e['name']: e for e in EVENTS}
    for r in ranking:
        status = 'in crisp list' if r['event'] in crisp_names else 'dropped by crisp'
        reason = first_drop_reason(event_by_name[r['event']], SAMPLE_USER, r['trip']) if status == 'dropped by crisp' else "—"
        print(f"{r['relevance']:.2f}  {r['event']:<35} {status}  {reason}")

    # Explain why Karaoke night (0.86) is dropped by crisp despite high fuzzy score
    k_event = next(e for e in EVENTS if e['name'] == 'Karaoke night')
    k_trip = trip_for(k_event, SAMPLE_USER)
    k_score = score_kids_ok(k_event, SAMPLE_USER, k_trip)
    print("\nWhy 'Karaoke night'  0.86  is 'dropped by crisp'  kids_ok: 3 :")
    print(f"  Crisp filter is AND over all criteria — one failure drops the event.")
    print(f"  - kids_ok: event rating {k_event['rating']} -> min age {RATING_AGE[k_event['rating']]} "
          f"vs child age {SAMPLE_USER['kids_ok']['age']} : {RATING_AGE[k_event['rating']]} <= {SAMPLE_USER['kids_ok']['age']} is False -> FAIL (importance {SAMPLE_USER['kids_ok']['importance']})")
    print(f"  - All other crisp checks pass: date True, time True (start {k_event['start']} in night), "
          f"money {k_event['price']}+{k_trip['cost_each']:.0f}={k_event['price']+k_trip['cost_each']:.0f} in 0-40 True, "
          f"capacity {k_event['capacity']}>=6 True, energy diff 1 True, effort {k_trip['effort']:.2f}<=5.0 True, keywords has 'social' True")
    print(f"  Fuzzy kids_ok is soft (importance {SAMPLE_USER['kids_ok']['importance']}, soft ramp) so it scores {k_score:.2f} not 0, "
          f"and the weighted average stays high at 0.86. Crisp is strict 0/1, so the 4th column now shows 'kids_ok: 3'.")
