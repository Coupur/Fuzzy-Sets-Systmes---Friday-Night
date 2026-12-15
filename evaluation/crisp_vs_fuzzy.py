"""
Evaluation: crisp baseline vs. our fuzzy ranking (offline comparison).

Users only ever tested the fuzzy version, so this compares the two systems on the
same inputs instead of asking people:
  1. the sample user (the table from fionas_part.py / the notebook)
  2. 500 simulated searches built from the options of the real search form

Run from the project folder:   python evaluation/crisp_vs_fuzzy.py
"""

import os
import random
import statistics as st
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from Fuzzy.fionas_part import (rank, crisp_filter, first_drop_reason, trip_for,  # noqa: E402
                               TIME_SLOTS, RATING_AGE, EVENTS, SAMPLE_USER)
from Fuzzy.marlenes_part import date_passes  # noqa: E402

# the "How much does it matter?" buttons of the form
IMPORTANCE_WORD = {0: "Doesn't matter", 3: "Nice to have", 7: "Important", 10: "Must"}
CRITERION_WORD = {"kids_ok": "kids", "group size": "group", "money": "price",
                  "energy": "energy", "time": "time", "keywords": "keywords", "date": "date"}


def crisp_filter_or(u, events=EVENTS):
    """Crisp baseline with OR: an event is shown if ANY wish matches (instead of ALL).
    Copied from the teammate's notebook (not on GitHub yet)."""
    shown = []
    for e in events:
        if not date_passes(e['date'], u.get('dateFrom'), u.get('dateTo')):
            continue
        trip = trip_for(e, u)
        level = round((u.get('energy') or {}).get('level', 3))
        ok = False
        has_filter = False
        if u.get('times'):
            has_filter = True
            ok |= any(TIME_SLOTS[t][0] <= e['start'] < TIME_SLOTS[t][1] for t in u['times'])
        if u.get('money'):
            has_filter = True
            ok |= u['money']['min'] <= e['price'] + trip['cost_each'] <= u['money']['max']
        if u.get('group'):
            has_filter = True
            ok |= e['capacity'] >= u['group']['size']
        if u.get('kids_ok'):
            has_filter = True
            ok |= RATING_AGE[e['rating']] <= u['kids_ok']['age']
        if u.get('energy'):
            has_filter = True
            ok |= abs(e['energy'] - level) <= 1
            ok |= trip['effort'] <= (level - 1) * 2.5
        if u.get('keywords'):
            has_filter = True
            ok |= any(k in e['keywords'] for k in u['keywords'])
        if not has_filter:
            ok = True
        if ok:
            shown.append(e)
    return sorted(shown, key=lambda e: (e['date'], e['price']))


def failed_rules(event, u, trip):
    """[(criterion, importance), ...] for every crisp rule the event fails (uses Marlene's
    first_drop_reason so the numbers match the table in the notebook)."""
    text = first_drop_reason(event, u, trip)
    if text == "—":
        return []
    out = []
    for part in text.split(", "):
        name, imp = part.rsplit(": ", 1)
        out.append((name, float(imp)))
    return out


def crisp_version(u):
    """A fair crisp user: on a crisp website you would not set a filter you don't care about,
    so criteria marked "Doesn't matter" (importance 0) are left out of the crisp search."""
    c = dict(u)
    for key in ('money', 'group', 'kids_ok', 'energy'):
        if c.get(key) and c[key]['importance'] == 0:
            c[key] = None
    if isinstance(c.get('keywords'), dict):
        c['keywords'] = {k: v for k, v in c['keywords'].items() if v > 0}
    return c


def compare(u):
    """Everything we measure for one search."""
    ranking = rank(u)
    cu = crisp_version(u)
    and_names = {e['name'] for e in crisp_filter(cu)}
    or_names = {e['name'] for e in crisp_filter_or(cu)}
    by_name = {e['name']: e for e in EVENTS}
    rows = []
    for i, r in enumerate(ranking, 1):
        rows.append(dict(rank=i, event=r['event'], relevance=r['relevance'],
                         total_cost=r['total_cost'], in_and=r['event'] in and_names,
                         in_or=r['event'] in or_names,
                         failed=[] if r['event'] in and_names else failed_rules(by_name[r['event']], cu, r['trip'])))
    return rows, and_names, or_names


# ---------------------------------------------------------------------------
# 1. the sample user
# ---------------------------------------------------------------------------

def sample_user_report():
    rows, and_names, or_names = compare(SAMPLE_USER)
    n = len(rows)
    print("=" * 70)
    print("1. SAMPLE USER  (kids: age 10, 'Nice to have' = 3)")
    print("=" * 70)
    print(f"fuzzy ranks: {n} events | crisp AND shows: {len(and_names)} | crisp OR shows: {len(or_names)}")
    print("fuzzy ranks of the crisp-AND events:", [r['rank'] for r in rows if r['in_and']])
    top10 = rows[:10]
    print(f"fuzzy top 10 hidden by crisp AND: {sum(not r['in_and'] for r in top10)} of 10")
    hidden_top10 = [r for r in top10 if not r['in_and']]
    print("  their reasons:", Counter(", ".join(f"{c}:{i:g}" for c, i in r['failed']) for r in hidden_top10))
    only_nice = sum(all(i < 7 for _, i in r['failed']) for r in hidden_top10)
    print(f"  hidden only by rules the user marked below 'Important': {only_nice} of {len(hidden_top10)}")
    for a in (0.9, 0.85, 0.8, 0.7):
        print(f"  alpha-cut relevance >= {a}: {sum(r['relevance'] >= a for r in rows)} events")
    # near misses on price: hidden by money only, by how much
    m = SAMPLE_USER['money']
    print("price near misses (hidden only by the price rule):")
    for r in rows:
        if [c for c, _ in r['failed']] == ['money']:
            print(f"  #{r['rank']:>2} {r['event']:<35} total CHF {r['total_cost']:.2f} vs max {m['max']}"
                  f"  (relevance {r['relevance']:.2f})")
    # crisp OR has no order: how good are the first 5 events it lists?
    or_rows = sorted((r for r in rows if r['in_or']),
                     key=lambda r: next((e['date'], e['price']) for e in EVENTS if e['name'] == r['event']))
    print("first 5 events of the crisp OR list (date order) and their fuzzy rank:",
          [(r['event'], r['rank']) for r in or_rows[:5]])

    # all wishes set to 'Must': does fuzzy reproduce the crisp result at the top?
    must = {k: (dict(v, importance=10) if isinstance(v, dict) and 'importance' in v else v)
            for k, v in SAMPLE_USER.items()}
    must['keywords'] = {k: 10 for k in SAMPLE_USER['keywords']}
    mrows, mand, _ = compare(must)
    print(f"all importances = Must: crisp AND {len(mand)} events at fuzzy ranks "
          f"{[r['rank'] for r in mrows if r['in_and']]}  "
          f"(top scores {[round(r['relevance'], 2) for r in mrows[:6]]})")
    return rows


# ---------------------------------------------------------------------------
# 2. simulated searches
# ---------------------------------------------------------------------------

ORIGINS = [("Bern HB", 46.9490, 7.4391), ("Bern Länggasse", 46.9580, 7.4290),
           ("Bern Breitenrain", 46.9600, 7.4550), ("Köniz", 46.9240, 7.4140),
           ("Thun", 46.7580, 7.6280), ("Fribourg", 46.8030, 7.1510), ("Biel", 47.1370, 7.2470)]
WORDS = ['drained', 'tired', 'okay', 'good', 'buzzing']
KEYWORDS = ['party', 'dance', 'social', 'quiet', 'creative', 'outdoor', 'food', 'sport',
            'pop', 'techno', 'edm', 'made for kids', 'made for pets']
MODES = ['walk', 'bike', 'public', 'car', 'taxi']
IMPS = [0, 3, 7, 10]


def random_user(rng):
    """One search, using only values the real form can send. No date window (the date is the
    same hard filter in both systems, so it does not change the comparison)."""
    level = rng.uniform(1, 5)
    name, lat, lon = rng.choice(ORIGINS)
    times = [t for t in TIME_SLOTS if rng.random() < 0.5] or [rng.choice(list(TIME_SLOTS))]
    modes = [m for m in MODES if rng.random() < 0.5] or ['public']
    n_kw = rng.choice([0, 1, 1, 2, 2, 3])
    return dict(
        energy=dict(level=level, word=WORDS[round(level) - 1], importance=rng.choice(IMPS)),
        times=times,
        money=dict(min=0, max=rng.randrange(20, 105, 5), importance=rng.choice(IMPS)),
        group=dict(size=rng.randint(1, 10), importance=rng.choice(IMPS)),
        kids_ok=(dict(age=rng.randint(0, 17), importance=rng.choice(IMPS)) if rng.random() < 0.3 else None),
        keywords={k: rng.choice([3, 7, 10]) for k in rng.sample(KEYWORDS, n_kw)},
        modes=modes, **{'from': dict(name=name, lat=lat, lon=lon)},
    )


def simulation_report(n=500, seed=42):
    rng = random.Random(seed)
    res = []
    for _ in range(n):
        u = random_user(rng)
        rows, and_names, or_names = compare(u)
        k = len(and_names)
        top_k = {r['event'] for r in rows[:k]}
        hidden_top5 = [r for r in rows[:5] if not r['in_and']]
        res.append(dict(
            n_all=len(rows), n_and=k, n_or=len(or_names),
            agree=(len(top_k & and_names) / k) if k else None,
            top1_hidden=not rows[0]['in_and'],
            hidden_top5=len(hidden_top5),
            hidden_top5_soft=sum(all(i < 10 for _, i in r['failed']) for r in hidden_top5),
            alpha80=sum(r['relevance'] >= 0.8 for r in rows),
            alpha70=sum(r['relevance'] >= 0.7 for r in rows),
            reasons=Counter(c for r in rows[:10] if not r['in_and'] for c, _ in r['failed']),
        ))
    print()
    print("=" * 70)
    print(f"2. {n} SIMULATED SEARCHES (seed {seed}), {res[0]['n_all']} events each")
    print("=" * 70)
    n_and = [r['n_and'] for r in res]
    n_or = [r['n_or'] for r in res]
    print(f"crisp AND: median {st.median(n_and)} events, "
          f"{sum(x == 0 for x in n_and) / n:.0%} of searches show NOTHING, "
          f"{sum(x <= 2 for x in n_and) / n:.0%} show 2 or fewer")
    print(f"crisp OR : median {st.median(n_or)} events, "
          f"{sum(x >= 0.9 * res[0]['n_all'] for x in n_or) / n:.0%} show 90%+ of all events (no order)")
    print(f"fuzzy    : always ranks all {res[0]['n_all']} (0% empty)")
    ag = [r['agree'] for r in res if r['agree'] is not None]
    print(f"agreement (when crisp AND shows k>0 events, share of them in fuzzy top k): "
          f"mean {st.mean(ag):.0%}, {sum(a == 1 for a in ag) / len(ag):.0%} identical  (n={len(ag)})")
    # only searches where crisp AND shows something (otherwise "hidden" is trivially true)
    ne = [r for r in res if r['n_and'] > 0]
    print(f"in the {len(ne)} searches where crisp AND shows >= 1 event:")
    print(f"  fuzzy #1 is hidden by crisp AND in {sum(r['top1_hidden'] for r in ne) / len(ne):.0%}")
    h5 = sum(r['hidden_top5'] for r in ne)
    print(f"  fuzzy top 5: {h5 / (5 * len(ne)):.0%} hidden by crisp AND; of those, "
          f"{sum(r['hidden_top5_soft'] for r in ne) / max(h5, 1):.0%} fail no 'Must' rule")
    print(f"alpha-cut 0.8: median {st.median(r['alpha80'] for r in res)} events, "
          f"empty in {sum(r['alpha80'] == 0 for r in res) / n:.0%}; "
          f"alpha-cut 0.7: median {st.median(r['alpha70'] for r in res)}, "
          f"empty in {sum(r['alpha70'] == 0 for r in res) / n:.0%}")
    total = Counter()
    for r in res:
        total += r['reasons']
    print("rules that hide fuzzy top-10 events most often:", total.most_common())
    print("distribution of crisp AND counts:", sorted(Counter(n_and).items()))
    return res


# ---------------------------------------------------------------------------
# 3. the survey (n = 6, everyone tested the fuzzy version only)
# ---------------------------------------------------------------------------

def survey_report(path=os.path.join(ROOT, 'evaluation', 'survey.csv')):
    import csv
    with open(path, encoding='utf-8') as f:
        rows = list(csv.reader(f))
    head, data = rows[0], rows[1:]
    print()
    print("=" * 70)
    print(f"3. SURVEY  (n = {len(data)})")
    print("=" * 70)
    for i, q in enumerate(head):
        answers = [r[i] for r in data]
        if all(a.strip().isdigit() for a in answers):
            nums = [int(a) for a in answers]
            print(f"{st.mean(nums):.2f}  median {st.median(nums)}  {sorted(nums)}  {q.strip()}")
        elif set(a.strip() for a in answers) <= {'Yes', 'No'}:
            print(f"{answers.count('Yes')}/{len(answers)} yes  {q.strip()}")


# ---------------------------------------------------------------------------
# 4. charts for the slides (static PNG, light background)
# ---------------------------------------------------------------------------

BLUE, ORANGE = '#257de0', '#f47230'       # categorical slots 1 and 2 (validated pair)
INK, INK2, GRID = '#191919', '#666666', '#e6e6e6'


def _style(ax):
    for side in ('top', 'right', 'left'):
        ax.spines[side].set_visible(False)
    ax.spines['bottom'].set_color(GRID)
    ax.tick_params(colors=INK2, length=0)
    ax.set_axisbelow(True)


def chart_ranking(rows, out, top=12):
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
    rows = rows[:top]
    fig, ax = plt.subplots(figsize=(10, 5.6), dpi=200)
    y = range(len(rows))[::-1]
    for yi, r in zip(y, rows):
        ax.barh(yi, r['relevance'], height=0.62, color=BLUE if r['in_and'] else ORANGE, linewidth=0)
        if not r['in_and']:
            why = ", ".join(f"{CRITERION_WORD[c]} (" + ("no slider" if c in ('time', 'date')
                            else IMPORTANCE_WORD.get(i, f"{i:g}/10")) + ")" for c, i in r['failed'])
            ax.text(r['relevance'] + 0.01, yi, "hidden: " + why, va='center', fontsize=9, color=INK2)
    ax.set_yticks(list(y), [f"#{r['rank']}  {r['event']}" for r in rows], fontsize=10)
    ax.set_xlim(0, 1.45)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_xlabel("Fuzzy relevance score", color=INK2)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    _style(ax)
    ax.tick_params(axis='y', labelcolor=INK)
    ax.legend(handles=[Patch(color=BLUE, label="Crisp filter shows it too"),
                       Patch(color=ORANGE, label="Crisp filter hides it")],
              loc='lower center', bbox_to_anchor=(0.35, 1.0), ncol=2, frameon=False,
              fontsize=10, labelcolor=INK)
    fig.text(0.01, 0.01, "Sample user from event_data.py (kids age 10, kids rule marked 3/10). "
             "Fuzzy top 12 of 51 events.", fontsize=8, color=INK2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out, facecolor='white')
    plt.close(fig)


def chart_counts(res, out):
    import matplotlib.pyplot as plt
    bins = [("0", 0, 0), ("1–2", 1, 2), ("3–5", 3, 5), ("6–10", 6, 10), ("11–20", 11, 20), ("21+", 21, 10**6)]
    n = len(res)
    share = [sum(lo <= r['n_and'] <= hi for r in res) / n for _, lo, hi in bins]
    fig, ax = plt.subplots(figsize=(8, 4.6), dpi=200)
    ax.bar(range(len(bins)), share, width=0.7, color=BLUE, linewidth=0)
    ax.text(0, share[0] + 0.01, f"{share[0]:.0%} show nothing", ha='center', va='bottom',
            fontsize=11, color=INK, fontweight='bold')
    ax.set_xticks(range(len(bins)), [b[0] for b in bins], color=INK)
    ax.set_xlabel("Events shown by the crisp AND filter", color=INK2)
    ax.set_ylabel("Share of searches", color=INK2)
    ax.set_ylim(0, max(share) * 1.18)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    _style(ax)
    fig.text(0.01, 0.01, f"SIMULATED: {n} random searches built from the search form's options, "
             f"{res[0]['n_all']} events each. The fuzzy ranking is never empty.", fontsize=8, color=INK2)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(out, facecolor='white')
    plt.close(fig)


if __name__ == "__main__":
    out_dir = os.path.join(ROOT, 'evaluation', 'output')
    os.makedirs(out_dir, exist_ok=True)
    rows = sample_user_report()
    res = simulation_report()
    survey_report()
    chart_ranking(rows, os.path.join(out_dir, 'ranking_comparison.png'))
    chart_counts(res, os.path.join(out_dir, 'crisp_result_counts_simulated.png'))
    print("\ncharts written to", out_dir)
