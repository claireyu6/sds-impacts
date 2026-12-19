"""
Dust health burden (task 12, outline 2.8). Log-linear health impact function:

    deaths = Y0 * (1 - exp(-beta * dC)) * Pop,   beta = ln(RR) / 10   (RR per 10 ug/m3)

Long-term (annual means; PM2.5), Orellano et al. (2024) RRs per 10 ug/m3 PM2.5:
    all-cause 1.095, circulatory 1.127, respiratory 1.136
Short-term (daily; desert-dust PM10), Stafoggia et al. (2016) MED-PARTICLES:
    natural mortality +0.65% per 10 ug/m3, lag 0-1; cardiovascular +1.10%, lag 0-5
    computed day by day with the daily baseline rate (annual / 365) and summed over the year.

Dust attribution for long-term coefficients (they are for total PM2.5):
    proportional  deaths(total PM2.5) * dust / total
    subtraction   deaths(total PM2.5) - deaths(total PM2.5 - dust)
    (with no total PM2.5 given, dust alone is used as dC: the "dust-only" case)
Toxicity weight w (1.0 and 0.5): dust enters as w * dust.

Short-term deaths are already contained in the long-term totals: the two are written to separate
files and must never be added together (sum_long_and_short() refuses).

Inputs: country exposure (compute_country_exposure.py output, or the FUSION/SILAM country file --
see manuscript/analysis/health_burden_FUSION_format.md), GBD 2021 baseline rates (GBD Results tool
CSV; load_gbd), population.
  python3 scripts/health_burden.py --self-test
"""
import argparse, csv, math, os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')

LONG_TERM_RR = {'all-cause': 1.095, 'circulatory': 1.127, 'respiratory': 1.136}           # Orellano et al. 2024, PM2.5
SHORT_TERM = {'natural': (0.0065, (0, 1)), 'cardiovascular': (0.0110, (0, 5))}            # Stafoggia et al. 2016, dust PM10
GBD_CAUSE = {'all-cause': 'All causes', 'circulatory': 'Cardiovascular diseases',
             'respiratory': 'Chronic respiratory diseases', 'natural': 'All causes', 'cardiovascular': 'Cardiovascular diseases'}


def beta_from_rr(rr, per=10.0):
    return math.log(rr) / per


def hif(y0, beta, dc, pop):
    """attributable deaths for baseline rate y0 (per person per period), concentration change dc, population pop"""
    return y0 * (1 - math.exp(-beta * max(dc, 0.0))) * pop


def long_term(dust, pop, y0, cause='all-cause', total=None, method='proportional', weight=1.0):
    beta = beta_from_rr(LONG_TERM_RR[cause])
    d = weight * dust
    if total is None:                      # dust-only case
        return hif(y0, beta, d, pop)
    if method == 'proportional':
        return hif(y0, beta, total, pop) * (d / total if total > 0 else 0.0)
    if method == 'subtraction':
        return hif(y0, beta, total, pop) - hif(y0, beta, max(total - d, 0.0), pop)
    raise ValueError(method)


def short_term(daily_dust, pop, y0_annual, outcome='natural', weight=1.0):
    """daily_dust: list of daily country dust PM10 (ug/m3), in date order; returns deaths summed over the series"""
    pct, (lag0, lag1) = SHORT_TERM[outcome]
    beta = math.log(1 + pct) / 10
    y0d = y0_annual / 365.0
    total = 0.0
    for t in range(len(daily_dust)):
        window = [daily_dust[t - k] for k in range(lag0, lag1 + 1) if t - k >= 0]
        c = weight * sum(window) / len(window)
        total += hif(y0d, beta, c, pop)
    return total


def sum_long_and_short(*_):
    raise RuntimeError('Short-term dust deaths are already inside the long-term totals; never add them.')


def load_gbd(path, year=None):
    """GBD Results tool CSV (measure_name, location_name, sex_name, age_name, cause_name, metric_name, year, val, upper, lower)
    -> {(iso3, cause_name): deaths per person per year} for Deaths / Both / All ages / Rate (per 100,000)."""
    from gap_statistics import name_to_iso3
    names = name_to_iso3()
    out, unmatched = {}, set()
    with open(path, newline='', encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            if (r.get('measure_name', r.get('measure')) != 'Deaths' or r.get('sex_name', r.get('sex')) != 'Both'
                    or r.get('age_name', r.get('age')) != 'All ages' or r.get('metric_name', r.get('metric')) != 'Rate'):
                continue
            if year and str(r['year']) != str(year):
                continue
            loc = r.get('location_name', r.get('location'))
            iso = names.get(loc)
            if not iso:
                unmatched.add(loc); continue
            out[(iso, r.get('cause_name', r.get('cause')))] = float(r['val']) / 1e5
    return out, sorted(unmatched)


FUSION_FORMAT = """# Expected format of the country-level FUSION output (Sofiev's group)

One CSV, one row per country x year x cause x attribution method x model. This file feeds
Fig. 5b (Human Health documents vs dust-attributable deaths) through
`scripts/gap_statistics.py --exposure <file> --exposure-col deaths_mean` (rows filtered to one
cause / method / model first), and the uncertainty bars from deaths_low/high.

| column | type | meaning |
|---|---|---|
| iso3 | text | ISO 3166-1 alpha-3 (territories with their own code, e.g. HKG, PSE, PRI) |
| year | int | calendar year, or `all` for the multi-year mean |
| cause | text | `all-cause`, `respiratory`, `circulatory` (match GBD 2021 cause names in a second column if used) |
| model | text | `FUSION`, `GBD2021`, `Orellano2024` |
| attribution | text | `proportional` or `subtraction` |
| toxicity_weight | float | 1.0 or 0.5 |
| dust_pm25_pw | float | population-weighted annual mean dust PM2.5, ug/m3 |
| total_pm25_pw | float | population-weighted annual mean total PM2.5 (WMO dust + SILAM non-dust), ug/m3 |
| population | float | persons |
| baseline_rate | float | deaths per person per year (GBD 2021) |
| deaths_mean | float | dust-attributable deaths per year |
| deaths_low, deaths_high | float | 95% uncertainty interval |

Short-term (MED-PARTICLES) estimates, if supplied, go in a separate file with the same columns
(model = `Stafoggia2016`); they are never added to the long-term totals.
"""


def self_test():
    y0, pop = 0.008, 1_000_000
    d = long_term(10, pop, y0, 'all-cause')                       # dust-only, 10 ug/m3
    assert abs(d - y0 * pop * (1 - 1 / 1.095)) < 1e-6, d          # = 694.06
    half = long_term(10, pop, y0, 'all-cause', weight=0.5)
    assert abs(half - hif(y0, beta_from_rr(1.095), 5, pop)) < 1e-9 and half < d
    prop = long_term(10, pop, y0, 'all-cause', total=40, method='proportional')
    sub = long_term(10, pop, y0, 'all-cause', total=40, method='subtraction')
    full40 = hif(y0, beta_from_rr(1.095), 40, pop)
    assert abs(prop - full40 * 0.25) < 1e-9 and sub < prop      # log-linear curve flattens: subtraction < proportional
    st = short_term([0] * 300 + [100] * 65, pop, y0, 'natural')  # 65 days at 100 ug/m3 dust PM10
    expected_day = (y0 / 365) * (1 - math.exp(-math.log(1.0065) / 10 * 100)) * pop
    assert 60 * expected_day < st < 66 * expected_day, (st, expected_day)
    try:
        sum_long_and_short(d, st); raise AssertionError('should refuse')
    except RuntimeError:
        pass
    print(f'self-test passed: dust-only 10 ug/m3 -> {d:.1f} deaths per million (all-cause, RR 1.095); w = 0.5 -> {half:.1f}; '
          f'with total PM2.5 40: proportional {prop:.1f}, subtraction {sub:.1f}; short-term 65 dust days at 100 -> {st:.2f}; '
          f'long + short refused')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--self-test', action='store_true')
    ap.add_argument('--write-format', action='store_true', help='write the FUSION output format note')
    a = ap.parse_args()
    if a.write_format or a.self_test:
        path = os.path.join(ROOT, 'manuscript', 'analysis', 'health_burden_FUSION_format.md')
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, 'w', encoding='utf-8').write(FUSION_FORMAT)
        print(f'wrote {os.path.relpath(path, ROOT)}')
    if a.self_test:
        self_test()
