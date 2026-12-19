"""
Event matching (task 13, outline 2.10): do dated non-literature records fall on or just after a
country's dust-event days more often than chance?

Inputs
  records : database/event_dates_nonliterature.csv (source, country, date; 468 of 470 dated)
  dust    : a country-day table, CSV with columns iso3, date (YYYY-MM-DD) and either `event` (0/1)
            or a dust value column named by --value-col, thresholded with --threshold.
            compute_country_exposure.py --daily-out writes this table from the WMO NetCDF.

For each record in a country covered by the dust table: matched if an event day falls in
[record date - lag, record date] (the record appears on the event day or up to `lag` days after).
Baseline: each record moved to a uniformly random day of its own country-year, repeated
--n-perm times (shuffling dates among the records of one country-year would leave the set of
dates, and so the matched share, unchanged). Reports the observed share, the expected share,
their ratio and a one-sided permutation p-value, for lags 0-7, overall and by source.

  python3 scripts/event_matching.py --dust <country_day.csv> [--threshold 50 --value-col dust_pm10]
  python3 scripts/event_matching.py --self-test     # synthetic dust series, no external data
Output: manuscript/analysis/event_matching.csv (or --out)
"""
import argparse, collections, csv, datetime as dt, os, random

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
RECORDS = os.path.join(ROOT, 'database', 'event_dates_nonliterature.csv')
LOOKUP = os.path.join(ROOT, 'database', 'country_iso3_lookup_v2.csv')
DEFAULT_OUT = os.path.join(ROOT, 'manuscript', 'analysis', 'event_matching.csv')


def read(path):
    with open(path, newline='', encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def load_records(path=RECORDS):
    iso = {r['country']: r['iso3'] for r in read(LOOKUP) if r['iso3']}
    out = []
    for r in read(path):
        if r['date'] and r['country'] in iso:
            out.append({'source': r['source'], 'iso3': iso[r['country']], 'date': dt.date.fromisoformat(r['date'])})
    return out


def load_events(path, value_col=None, threshold=None):
    ev = collections.defaultdict(set)
    years = collections.defaultdict(set)
    for r in read(path):
        d = dt.date.fromisoformat(r['date'][:10])
        years[r['iso3']].add(d.year)
        hit = float(r[value_col]) >= threshold if value_col else str(r['event']).strip() in ('1', 'True', 'true')
        if hit:
            ev[r['iso3']].add(d)
    return ev, years


def matched(date, events, lag):
    return any((date - dt.timedelta(days=k)) in events for k in range(lag + 1))


def run(records, events, years, lags=range(8), n_perm=1000, seed=42, label='all'):
    rec = [r for r in records if r['iso3'] in events and r['date'].year in years[r['iso3']]]
    rng = random.Random(seed)
    out = []
    for lag in lags:
        obs = sum(matched(r['date'], events[r['iso3']], lag) for r in rec)
        null = []
        for _ in range(n_perm):
            k = 0
            for r in rec:
                y = r['date'].year
                n_days = 366 if (y % 4 == 0 and (y % 100 or y % 400 == 0)) else 365
                d = dt.date(y, 1, 1) + dt.timedelta(days=rng.randrange(n_days))
                k += matched(d, events[r['iso3']], lag)
            null.append(k)
        exp = sum(null) / n_perm
        p = (1 + sum(x >= obs for x in null)) / (1 + n_perm)
        out.append({'group': label, 'lag_days': lag, 'n_records': len(rec), 'matched': obs,
                    'share_observed': round(obs / len(rec), 4) if rec else '',
                    'share_expected': round(exp / len(rec), 4) if rec else '',
                    'ratio': round(obs / exp, 3) if exp else '', 'p_one_sided': round(p, 4)})
    return out


def analyse(records, events, years, n_perm, out_path):
    rows = run(records, events, years, n_perm=n_perm)
    for src in sorted({r['source'] for r in records}):
        rows += run([r for r in records if r['source'] == src], events, years, lags=(0, 3, 7), n_perm=n_perm, label=src)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    return rows


def self_test():
    """Synthetic daily dust for 3 countries; records placed after events should be detected, random ones not."""
    rng = random.Random(7)
    events, years = collections.defaultdict(set), collections.defaultdict(set)
    for iso in ('AAA', 'BBB', 'CCC'):
        for y in (2020, 2021):
            years[iso].add(y)
            for _ in range(20):  # ~20 event days a year (5%)
                events[iso].add(dt.date(y, 1, 1) + dt.timedelta(days=rng.randrange(365)))
    clustered = []
    for iso in events:
        evs = sorted(events[iso])
        for _ in range(40):
            clustered.append({'source': 'GDELT', 'iso3': iso, 'date': rng.choice(evs) + dt.timedelta(days=rng.randrange(3))})
    random_recs = [{'source': 'GDELT', 'iso3': iso, 'date': dt.date(y, 1, 1) + dt.timedelta(days=rng.randrange(365))}
                   for iso in events for y in (2020, 2021) for _ in range(20)]
    c = {r['lag_days']: r for r in run(clustered, events, years, lags=(0, 3), n_perm=300)}
    n = {r['lag_days']: r for r in run(random_recs, events, years, lags=(0, 3), n_perm=300)}
    assert c[3]['share_observed'] == 1.0 and c[3]['p_one_sided'] < 0.01, c[3]
    assert c[0]['share_observed'] < c[3]['share_observed']  # lags 1-2 only caught by the wider window
    assert n[3]['p_one_sided'] > 0.05 and 0.6 < n[3]['ratio'] < 1.6, n[3]
    print(f"self-test passed: clustered records lag 0-3 share {c[3]['share_observed']} vs expected {c[3]['share_expected']} "
          f"(p = {c[3]['p_one_sided']}); random records ratio {n[3]['ratio']} (p = {n[3]['p_one_sided']})")
    # the real record file loads and joins to ISO3
    real = load_records()
    print(f'real records loadable: {len(real)} dated records with an ISO3 country, '
          f'{len({r["iso3"] for r in real})} countries; waiting for the WMO daily table')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--dust'); ap.add_argument('--value-col'); ap.add_argument('--threshold', type=float)
    ap.add_argument('--n-perm', type=int, default=1000); ap.add_argument('--out', default=DEFAULT_OUT)
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        self_test()
    elif not a.dust:
        ap.error('--dust is required (or --self-test)')
    else:
        ev, yrs = load_events(a.dust, a.value_col, a.threshold)
        rows = analyse(load_records(), ev, yrs, a.n_perm, a.out)
        for r in rows[:8]:
            print(r)
