"""
Documentation-gap statistics (task 12, outline 2.9).

Universe: every country with exposure > 0 in the exposure file, including countries with no
records. Documents = unique source documents per country (unique URL/DOI, else title) among
country-level entries of database/sds_impacts_meta_deduped_v2_iso3.csv -- not entries.

  concentration curve + Gini   countries ordered by documents per unit exposure; x = cumulative share
                               of exposure, y = cumulative share of documents; Gini = 1 - 2*area.
                               All sources vs literature only; bootstrap 95% CIs (countries resampled).
  negative binomial (NB2)      documents ~ log(exposure) [+ log(research output) + income + English +
                               internet]; IRRs with 95% CIs; McFadden pseudo-R2 with and without the
                               capacity covariates.
  under-documentation index    observed / expected documents from the exposure-only model;
                               priority gaps = bottom decile of the index among the top half by exposure.
  capacity index (task 18)     PC1 of standardized log research output, income group (1-4) and internet %
                               (collinear, r ~ 0.6); NB refit on log exposure + index, IRR per 1 SD.
  any-document model (task 19) logistic: has >= 1 document ~ log exposure + capacity index (OR per 1 SD);
                               for non-literature outcomes also a hurdle count part (zero-truncated NB2).
  Each run is repeated for Human Health documents and for non-literature documents only
  (news, ReliefWeb, social media), because SCImago research output is itself counted from Scopus.

Exposure input (one of):
  --exposure CSV --exposure-col pop_above_10      e.g. compute_country_exposure.py output (year == 'all' rows)
  --yang [path to countrymortality.xlsx]          INTERIM: Yang et al. (2022) dust-related deaths, column N;
                                                  outputs are labelled "interim: Yang et al. deaths"
Covariates (optional): --covariates database/country_covariates.csv with columns iso3, research_output,
  income_group, english_official (Y/N), internet_pct. Without it only the exposure-only model runs.

  python3 scripts/gap_statistics.py --yang ~/Downloads/countrymortality.xlsx
  python3 scripts/gap_statistics.py --self-test
Outputs: manuscript/analysis/gap/<label>/ (gini.csv, concentration_curve.csv, nb_models.csv,
         under_documentation.csv, logistic_any_document.csv, capacity_index.csv, README.txt)
"""
import argparse, collections, csv, json, math, os
import numpy as np
from scipy import optimize, special

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
ISO_CSV = os.path.join(ROOT, 'database', 'sds_impacts_meta_deduped_v2_iso3.csv')
WORLD = os.path.join(HERE, '_cache', 'world.geojson')
OUTROOT = os.path.join(ROOT, 'manuscript', 'analysis', 'gap')
NATIONAL = {'sovereign', 'territory', 'disputed'}
YANG_ALIASES = {  # Yang et al. names that differ from Natural Earth names
    'United States of America': 'USA', 'United States': 'USA', 'Russian Federation': 'RUS', 'Iran (Islamic Republic of)': 'IRN',
    'Republic of Korea': 'KOR', 'South Korea': 'KOR', "Democratic People's Republic of Korea": 'PRK', 'North Korea': 'PRK',
    'Viet Nam': 'VNM', 'Syrian Arab Republic': 'SYR', "Lao People's Democratic Republic": 'LAO', 'Bolivia (Plurinational State of)': 'BOL',
    'Venezuela (Bolivarian Republic of)': 'VEN', 'United Republic of Tanzania': 'TZA', 'Republic of Moldova': 'MDA',
    'Democratic Republic of the Congo': 'COD', 'Congo': 'COG', "Côte d'Ivoire": 'CIV', "Cote d'Ivoire": 'CIV', 'Ivory Coast': 'CIV',
    'Taiwan (Province of China)': 'TWN', 'Taiwan': 'TWN', 'Türkiye': 'TUR', 'Turkey': 'TUR', 'Czechia': 'CZE', 'Czech Republic': 'CZE',
    'Eswatini': 'SWZ', 'Swaziland': 'SWZ', 'North Macedonia': 'MKD', 'Macedonia': 'MKD', 'Cabo Verde': 'CPV', 'Cape Verde': 'CPV',
    'Palestine': 'PSE', 'West Bank': 'PSE', 'Gaza Strip': 'PSE', 'Hong Kong': 'HKG', 'Macao': 'MAC', 'Macau': 'MAC',
    'Brunei Darussalam': 'BRN', 'Timor-Leste': 'TLS', 'East Timor': 'TLS', 'Myanmar': 'MMR', 'Burma': 'MMR',
    'Micronesia (Federated States of)': 'FSM', 'Bahamas': 'BHS', 'The Bahamas': 'BHS', 'Gambia': 'GMB', 'The Gambia': 'GMB',
    'Republic of Serbia': 'SRB', 'Serbia': 'SRB', 'Kosovo': 'XKX', 'South Sudan': 'SSD', 'Somaliland': 'SOM', 'Northern Cyprus': 'CYP',
    'Western Sahara': 'ESH', 'Falkland Islands (Islas Malvinas)': 'FLK', 'Falkland Islands': 'FLK', 'Greenland': 'GRL',
    'Puerto Rico': 'PRI', 'Guadeloupe': 'GLP', 'French Guiana': 'GUF', 'New Caledonia': 'NCL', 'Bosnia and Herzegovina': 'BIH',
    'Dominican Republic': 'DOM', 'Central African Republic': 'CAF', 'Equatorial Guinea': 'GNQ', 'Guinea-Bissau': 'GNB',
    'Solomon Islands': 'SLB', 'United Kingdom': 'GBR', 'United Arab Emirates': 'ARE', 'Saudi Arabia': 'SAU', 'Libya': 'LBY',
    'Libyan Arab Jamahiriya': 'LBY', 'Kyrgyzstan': 'KGZ', 'Kyrgyz Republic': 'KGZ', 'Slovakia': 'SVK', 'Slovak Republic': 'SVK',
    'Republic of the Congo': 'COG', 'Dem. Rep. Congo': 'COD', 'Trinidad and Tobago': 'TTO', 'Papua New Guinea': 'PNG',
    # small islands and territories missing from Natural Earth 1:110m (standard ISO 3166-1 codes)
    'Falkland Islands (Malvinas)': 'FLK', 'French Polynesia': 'PYF', 'Tonga': 'TON', 'Reunion': 'REU', 'Mauritius': 'MUS',
    'Niue': 'NIU', 'Samoa': 'WSM', 'Tokelau': 'TKL', 'Kiribati': 'KIR', 'Maldives': 'MDV', 'Sao Tome and Principe': 'STP',
    'Marshall Islands': 'MHL', 'Palau': 'PLW', 'Curacao': 'CUW', 'Aruba': 'ABW', 'Guam': 'GUM', 'Saint Lucia': 'LCA',
    'Martinique': 'MTQ', 'Dominica': 'DMA', 'Saint Kitts and Nevis': 'KNA', 'Antigua & Barbuda': 'ATG',
    'United States Virgin Islands': 'VIR', 'Cayman Islands': 'CYM', 'Turks and Caicos': 'TCA', 'Bahrain': 'BHR',
    'Palestinian Territory, Occupied': 'PSE', 'Saint Pierre and Miquelon': 'SPM', 'Faroe Islands': 'FRO',
}


# ---------------- documents per country ----------------
def documents():
    with open(ISO_CSV, newline='', encoding='utf-8-sig') as f:
        rows = [r for r in csv.DictReader(f) if r['unit_type'] in NATIONAL]
    docs = collections.defaultdict(lambda: collections.defaultdict(set))
    for r in rows:
        key = r['doi_url'] or r['title']
        docs['all'][r['iso3']].add(key)
        lit = r['source_type'] == 'Literature'
        docs['literature' if lit else 'nonliterature'][r['iso3']].add(key)
        if r['category'] == 'Human Health':
            docs['health_all'][r['iso3']].add(key)
            docs['health_literature' if lit else 'health_nonliterature'][r['iso3']].add(key)
    return {k: {iso: len(v) for iso, v in d.items()} for k, d in docs.items()}


# ---------------- exposure / denominator ----------------
def name_to_iso3():
    m = dict(YANG_ALIASES)
    feats = json.load(open(WORLD))['features']
    for feat in feats:
        p = feat['properties']
        iso = p['ISO_A3_EH'] if p['ISO_A3_EH'] != '-99' else p['ADM0_A3']
        for k in ('NAME', 'NAME_LONG', 'ADMIN', 'FORMAL_EN', 'NAME_SORT', 'GEOUNIT'):
            if p.get(k):
                m.setdefault(p[k], iso)
    # SOVEREIGNT only as a last resort, and only where the sovereign's own polygon carries that name:
    # otherwise "France" would map to the first French territory (ATF) in the file
    for feat in feats:
        p = feat['properties']
        if p.get('SOVEREIGNT') and p['SOVEREIGNT'] == p.get('ADMIN'):
            m.setdefault(p['SOVEREIGNT'], p['ISO_A3_EH'] if p['ISO_A3_EH'] != '-99' else p['ADM0_A3'])
    return m


def load_yang(path):
    from openpyxl import load_workbook
    ws = load_workbook(path, read_only=True, data_only=True).active
    it = ws.iter_rows(values_only=True)
    next(it)
    m = name_to_iso3()
    out, unmatched = {}, []
    for row in it:
        if not row or row[0] is None:
            continue
        name, deaths = str(row[0]).strip(), row[13]  # column N = dust-related deaths (second block "Total")
        iso = m.get(name)
        if iso is None:
            unmatched.append(name)
            continue
        out[iso] = out.get(iso, 0.0) + float(deaths or 0)
    return out, unmatched


def load_exposure(path, col):
    with open(path, newline='', encoding='utf-8-sig') as f:
        return {r['iso3']: float(r[col]) for r in csv.DictReader(f) if r.get('year', 'all') == 'all' and r[col] not in ('', None)}


# ---------------- statistics ----------------
def concentration(exposure, docs):
    iso = list(exposure)
    e = np.array([exposure[i] for i in iso], float); d = np.array([docs.get(i, 0) for i in iso], float)
    order = np.argsort(d / e, kind='stable')
    x = np.concatenate([[0], np.cumsum(e[order]) / e.sum()])
    y = np.concatenate([[0], np.cumsum(d[order]) / d.sum()])
    gini = 1 - 2 * np.trapezoid(y, x)
    return gini, x, y, [iso[i] for i in order]


def bootstrap_gini(exposure, docs, n=2000, seed=42):
    rng = np.random.default_rng(seed)
    iso = list(exposure)
    g = []
    for _ in range(n):
        s = rng.choice(len(iso), len(iso), replace=True)
        e = {f'{iso[i]}#{k}': exposure[iso[i]] for k, i in enumerate(s)}
        d = {f'{iso[i]}#{k}': docs.get(iso[i], 0) for k, i in enumerate(s)}
        if sum(d.values()) > 0:
            g.append(concentration(e, d)[0])
    return np.percentile(g, [2.5, 97.5])


def nb2_fit(y, X):
    """NB2 regression by maximum likelihood; returns params, SEs, loglik, alpha."""
    y = np.asarray(y, float); X = np.asarray(X, float)

    def nll(p):
        b, la = p[:-1], p[-1]
        a = math.exp(la); mu = np.exp(np.clip(X @ b, -30, 30)); r = 1 / a
        ll = special.gammaln(y + r) - special.gammaln(r) - special.gammaln(y + 1) + r * np.log(r / (r + mu)) + y * np.log(mu / (r + mu))
        return -ll.sum()

    b0 = np.zeros(X.shape[1]); b0[0] = math.log(max(y.mean(), 1e-3))
    res = optimize.minimize(nll, np.concatenate([b0, [0.0]]), method='BFGS', options={'gtol': 1e-7, 'maxiter': 5000})
    H = numerical_hessian(nll, res.x)
    cov = np.linalg.pinv(H)
    return res.x[:-1], np.sqrt(np.clip(np.diag(cov)[:-1], 0, None)), -res.fun, math.exp(res.x[-1])


def numerical_hessian(f, x, h=1e-4):
    n = len(x); H = np.zeros((n, n))
    for i in range(n):
        for j in range(i, n):
            e_i = np.zeros(n); e_j = np.zeros(n); e_i[i] = h; e_j[j] = h
            H[i, j] = H[j, i] = (f(x + e_i + e_j) - f(x + e_i - e_j) - f(x - e_i + e_j) + f(x - e_i - e_j)) / (4 * h * h)
    return H


def capacity_index(covariates, iso):
    """Task 18: PC1 of standardized log research output, income group (ordinal 1-4) and internet use (%).
    Returns the index rescaled to mean 0, SD 1 (sign set so research output loads positively),
    the loadings, PC1's share of variance and the correlation matrix of the three inputs."""
    order = {'Low income': 1, 'Lower middle income': 2, 'Upper middle income': 3, 'High income': 4}
    M = np.column_stack([np.log1p([float(covariates[i]['research_output']) for i in iso]),
                         [order[covariates[i]['wb_income_group']] for i in iso],
                         [float(covariates[i]['internet_pct']) for i in iso]])
    Z = (M - M.mean(0)) / M.std(0, ddof=1)
    R = np.corrcoef(Z, rowvar=False)
    vals, vecs = np.linalg.eigh(R)
    v = vecs[:, -1] * (1 if vecs[0, -1] > 0 else -1)
    score = Z @ v
    return score / score.std(ddof=1), v, vals[-1] / vals.sum(), R


def logit_fit(y, X, iters=100):
    """Logistic regression by Newton-Raphson; returns params, SEs, loglik, null loglik, separation flag."""
    y = np.asarray(y, float); X = np.asarray(X, float)
    b = np.zeros(X.shape[1])
    for _ in range(iters):
        p = 1 / (1 + np.exp(-np.clip(X @ b, -30, 30)))
        H = X.T @ (X * (p * (1 - p))[:, None])
        step = np.linalg.solve(H, X.T @ (y - p))
        b += step
        if np.max(np.abs(step)) < 1e-10:
            break
    p = 1 / (1 + np.exp(-np.clip(X @ b, -30, 30)))
    H = X.T @ (X * (p * (1 - p))[:, None])
    se = np.sqrt(np.diag(np.linalg.inv(H)))
    eps = 1e-12
    ll = float(np.sum(y * np.log(p + eps) + (1 - y) * np.log(1 - p + eps)))
    p0 = y.mean(); ll0 = float(len(y) * (p0 * math.log(p0) + (1 - p0) * math.log(1 - p0)))
    return b, se, ll, ll0, bool(np.max(np.abs(b)) > 15 or np.min(np.abs(p - 0.5)) > 0.5 - 1e-6)


def truncnb2_fit(y, X):
    """Zero-truncated NB2 (count part of a hurdle model), fitted on y > 0 only."""
    y = np.asarray(y, float); X = np.asarray(X, float)

    def nll(p):
        b, la = p[:-1], p[-1]
        a = math.exp(la); mu = np.exp(np.clip(X @ b, -30, 30)); r = 1 / a
        ll = special.gammaln(y + r) - special.gammaln(r) - special.gammaln(y + 1) + r * np.log(r / (r + mu)) + y * np.log(mu / (r + mu))
        p0 = np.exp(r * np.log(r / (r + mu)))
        return -(ll - np.log1p(-np.clip(p0, 0, 1 - 1e-12))).sum()

    b0 = np.zeros(X.shape[1]); b0[0] = math.log(max(y.mean(), 1e-3))
    res = optimize.minimize(nll, np.concatenate([b0, [0.0]]), method='Nelder-Mead', options={'maxiter': 40000, 'maxfev': 40000, 'xatol': 1e-8, 'fatol': 1e-10})
    res = optimize.minimize(nll, res.x, method='BFGS', options={'gtol': 1e-7, 'maxiter': 5000})
    cov = np.linalg.pinv(numerical_hessian(nll, res.x))
    return res.x[:-1], np.sqrt(np.clip(np.diag(cov)[:-1], 0, None)), -res.fun, math.exp(res.x[-1])


def ratio_rows(names, b, se, label='IRR'):
    return [{'term': n, 'coef': round(c, 4), 'se': round(s, 4), label: round(math.exp(c), 4),
             f'{label}_low': round(math.exp(c - 1.96 * s), 4), f'{label}_high': round(math.exp(c + 1.96 * s), 4)}
            for n, c, s in zip(['intercept'] + names, b, se)]


def model(y, covars, names):
    X = np.column_stack([np.ones(len(y))] + covars)
    b, se, ll, alpha = nb2_fit(y, X)
    _, _, ll0, _ = nb2_fit(y, np.ones((len(y), 1)))
    rows = [{'term': n, 'coef': round(c, 4), 'se': round(s, 4), 'IRR': round(math.exp(c), 4),
             'IRR_low': round(math.exp(c - 1.96 * s), 4), 'IRR_high': round(math.exp(c + 1.96 * s), 4)}
            for n, c, s in zip(['intercept'] + names, b, se)]
    return rows, 1 - ll / ll0, alpha, np.exp(X @ b)


def analyse(exposure, docs_all, label, covariates=None, outroot=OUTROOT, note=''):
    out = os.path.join(outroot, label)
    os.makedirs(out, exist_ok=True)
    universe = {k: v for k, v in exposure.items() if v > 0}
    results, curves, models, index, logits, cap_rows = [], [], [], [], [], []
    cap = None  # capacity index (task 18), computed once on the countries with all three inputs
    # nonliterature outcomes (news, ReliefWeb, social media; no Scopus papers) test whether the capacity effects
    # survive without the literature: SCImago research output is itself built from Scopus
    for outcome in ('all', 'health_all', 'nonliterature', 'health_nonliterature'):
        pairs = {'all': (('all sources', 'all'), ('literature only', 'literature')),
                 'health_all': (('all sources', 'health_all'), ('literature only', 'health_literature')),
                 'nonliterature': (('non-literature only', 'nonliterature'),),
                 'health_nonliterature': (('non-literature only', 'health_nonliterature'),)}[outcome]
        for src, key in pairs:
            d = docs_all.get(key, {})
            g, x, ycum, order = concentration(universe, d)
            lo, hi = bootstrap_gini(universe, d)
            results.append({'outcome': outcome, 'sources': src, 'gini': round(g, 4), 'ci_low': round(lo, 4), 'ci_high': round(hi, 4),
                            'countries': len(universe), 'countries_with_docs': sum(1 for i in universe if d.get(i, 0) > 0),
                            'documents': sum(d.get(i, 0) for i in universe)})
            curves += [{'outcome': outcome, 'sources': src, 'rank': k, 'iso3': i, 'cum_exposure': round(xx, 5), 'cum_documents': round(yy, 5)}
                       for k, (i, xx, yy) in enumerate(zip([''] + order, x, ycum))]
        iso = sorted(universe)
        y = np.array([docs_all.get(outcome, {}).get(i, 0) for i in iso])
        lx = np.log(np.array([universe[i] for i in iso]))
        rows, r2, alpha, mu = model(y, [lx], ['log_exposure'])
        models += [dict(r, outcome=outcome, model='exposure only', pseudo_R2=round(r2, 4), alpha=round(alpha, 4), n=len(iso)) for r in rows]
        for i, obs, exp in zip(iso, y, mu):
            index.append({'outcome': outcome, 'iso3': i, 'exposure': universe[i], 'documents': int(obs), 'expected': round(exp, 3),
                          'under_documentation_index': round(obs / exp, 4)})
        if covariates:
            # use the capacity covariates that are filled in (research output stays out until SCImago is added)
            avail = [k for k in ('research_output', 'english_official', 'internet_pct', 'wb_income_group')
                     if sum(1 for i in iso if covariates.get(i, {}).get(k) not in (None, '')) >= 0.8 * len(iso)]
            have = [i for i in iso if i in covariates and all(covariates[i].get(k) not in (None, '') for k in avail)]
            yy = np.array([docs_all.get(outcome, {}).get(i, 0) for i in have])
            cov, names = [np.log(np.array([universe[i] for i in have]))], ['log_exposure']
            if 'research_output' in avail:
                cov.append(np.log1p(np.array([float(covariates[i]['research_output']) for i in have]))); names.append('log1p_research_output')
            if 'english_official' in avail:
                cov.append(np.array([covariates[i]['english_official'] in ('Y', 'Yes', '1', 'True') for i in have], float)); names.append('english_official')
            if 'internet_pct' in avail:
                cov.append(np.array([float(covariates[i]['internet_pct']) for i in have]) / 10); names.append('internet_per_10pct')
            if 'wb_income_group' in avail:
                order = ['Low income', 'Lower middle income', 'Upper middle income', 'High income']
                levels = [l for l in order if any(covariates[i]['wb_income_group'] == l for i in have)]
                for lev in levels[1:]:
                    cov.append(np.array([covariates[i]['wb_income_group'] == lev for i in have], float)); names.append(f'income: {lev} (vs {levels[0]})')
            if 'research_output' in avail:  # reduced model: research output correlates with income and internet (r ~ 0.6)
                rows_r, r2_r, alpha_r, _ = model(yy, cov[:2], names[:2])
                models += [dict(r, outcome=outcome, model='exposure + research output', pseudo_R2=round(r2_r, 4), alpha=round(alpha_r, 4), n=len(have))
                           for r in rows_r]
            rows_f, r2_f, alpha_f, _ = model(yy, cov, names)
            _, r2_e, _, _ = model(yy, [cov[0]], ['log_exposure'])
            models += [dict(r, outcome=outcome, model='exposure + capacity', pseudo_R2=round(r2_f, 4), alpha=round(alpha_f, 4), n=len(have),
                            pseudo_R2_exposure_only_same_n=round(r2_e, 4), covariates_missing='' if 'research_output' in avail else 'research_output (SCImago pending)')
                       for r in rows_f]
            if all(k in avail for k in ('research_output', 'wb_income_group', 'internet_pct')):
                if cap is None:
                    z, load, share, R = capacity_index(covariates, have)
                    cap = {'iso': have, 'z': z, 'loadings': load, 'share': share}
                    cap_rows = [{'iso3': i, 'capacity_index': round(v, 4)} for i, v in zip(have, z)]
                    cap_meta = {'pc1_variance_share': round(share, 4),
                                'loading_log_research_output': round(load[0], 4), 'loading_income_ordinal': round(load[1], 4),
                                'loading_internet_pct': round(load[2], 4),
                                'r_research_income': round(R[0, 1], 3), 'r_research_internet': round(R[0, 2], 3), 'r_income_internet': round(R[1, 2], 3)}
                assert cap['iso'] == have
                lxh, zc = cov[0], cap['z']
                rows_c, r2_c, alpha_c, _ = model(yy, [lxh, zc], ['log_exposure', 'capacity_index_per_SD'])
                models += [dict(r, outcome=outcome, model='exposure + capacity index', pseudo_R2=round(r2_c, 4), alpha=round(alpha_c, 4),
                                n=len(have), **cap_meta) for r in rows_c]
                # task 19: does a country have any document at all? (logistic; optional hurdle NB as sensitivity)
                Xl = np.column_stack([np.ones(len(have)), lxh, zc])
                anyd = (yy > 0).astype(float)
                b, se, ll, ll0, sep = logit_fit(anyd, Xl)
                logits += [dict(r, outcome=outcome, model='logistic: any document ~ log exposure + capacity index', n=len(have),
                                n_with_documents=int(anyd.sum()), pseudo_R2=round(1 - ll / ll0, 4), separation=sep)
                           for r in ratio_rows(['log_exposure', 'capacity_index_per_SD'], b, se, 'OR')]
                if outcome in ('nonliterature', 'health_nonliterature'):
                    pos = yy > 0
                    bt, st, llt, at = truncnb2_fit(yy[pos], Xl[pos])
                    logits += [dict(r, outcome=outcome, model='hurdle count part: zero-truncated NB2, countries with >= 1 document',
                                    n=int(pos.sum()), n_with_documents=int(pos.sum()), alpha=round(at, 4), hurdle_loglik=round(ll + llt, 3))
                               for r in ratio_rows(['log_exposure', 'capacity_index_per_SD'], bt, st, 'IRR')]
    # priority gaps: bottom decile of the index among the top half by exposure
    for outcome in ('all', 'health_all'):
        sub = [r for r in index if r['outcome'] == outcome]
        med = np.median([r['exposure'] for r in sub])
        hi_exp = sorted([r for r in sub if r['exposure'] >= med], key=lambda r: r['under_documentation_index'])
        cut = max(1, len(hi_exp) // 10)
        for r in hi_exp[:cut]:
            r['priority_gap'] = 'yes'
    for name, rows in (('gini.csv', results), ('concentration_curve.csv', curves), ('nb_models.csv', models), ('under_documentation.csv', index),
                       ('logistic_any_document.csv', logits), ('capacity_index.csv', cap_rows)):
        if not rows:
            continue
        keys = sorted({k for r in rows for k in r}, key=lambda k: list(rows[0]).index(k) if k in rows[0] else 99)
        with open(os.path.join(out, name), 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
    with open(os.path.join(out, 'README.txt'), 'w', encoding='utf-8') as f:
        f.write(f'{label}\n{note}\nUniverse: {len(universe)} countries with denominator > 0 (zero-document countries included).\n'
                'Documents = unique source documents per country (country-level entries only).\n'
                'nb_models.csv: exposure only; exposure + research output; exposure + capacity (separate covariates); '
                'exposure + capacity index (PC1, IRR per 1 SD; loadings and PC1 variance share in the row).\n'
                'logistic_any_document.csv: OR per 1 SD for having >= 1 document; hurdle count part (zero-truncated NB2) '
                'for the non-literature outcomes. capacity_index.csv: index value per country.\n'
                'Countries without income group or internet data drop out of the covariate models.\n')
    return results, models, index, logits


def self_test():
    rng = np.random.default_rng(3)
    n = 150
    iso = [f'C{i:03d}' for i in range(n)]
    expo = dict(zip(iso, np.exp(rng.normal(10, 2, n))))
    b0, b1, alpha = -8.0, 0.8, 0.7
    mu = np.exp(b0 + b1 * np.log([expo[i] for i in iso]))
    r = 1 / alpha
    y = rng.negative_binomial(r, r / (r + mu))
    b, se, ll, a_hat = nb2_fit(y, np.column_stack([np.ones(n), np.log([expo[i] for i in iso])]))
    assert abs(b[1] - b1) < 3 * se[1] + 0.05, (b, se)
    prop = {i: expo[i] / 1e3 for i in iso}
    g_eq, *_ = concentration(expo, {i: max(1, round(prop[i])) for i in iso})
    g_one, *_ = concentration(expo, {iso[0]: 100})
    assert g_eq < 0.1 and g_one > 0.9, (g_eq, g_one)
    print(f'self-test passed: NB2 slope {b[1]:.3f} ± {se[1]:.3f} (true {b1}), alpha {a_hat:.2f} (true {alpha}); '
          f'Gini {g_eq:.3f} when documents follow exposure, {g_one:.3f} when one country holds them all')
    # logistic and zero-truncated NB recover known coefficients
    x = rng.normal(0, 1, 2000); X = np.column_stack([np.ones(2000), x])
    yb = rng.random(2000) < 1 / (1 + np.exp(-(-0.5 + 1.2 * x)))
    bl, sl, *_ = logit_fit(yb, X)
    assert abs(bl[1] - 1.2) < 3 * sl[1], (bl, sl)
    mu = np.exp(0.3 + 0.6 * x); r = 1 / 0.5
    yc = rng.negative_binomial(r, r / (r + mu)); pos = yc > 0
    bt, st, _, at = truncnb2_fit(yc[pos], X[pos])
    assert abs(bt[1] - 0.6) < 3 * st[1] and abs(bt[0] - 0.3) < 3 * st[0] + 0.05, (bt, st)
    # PCA index: three inputs driven by one factor -> PC1 share high, all loadings positive, SD 1
    f = rng.normal(0, 1, 300); fake = {f'C{i}': {'research_output': math.exp(8 + 2 * f[i] + rng.normal(0, .5)),
            'wb_income_group': ['Low income', 'Lower middle income', 'Upper middle income', 'High income'][int(np.clip(np.round(1.5 + f[i]), 0, 3))],
            'internet_pct': float(np.clip(50 + 25 * f[i] + rng.normal(0, 8), 0, 100))} for i in range(300)}
    zc, load, share, _ = capacity_index(fake, list(fake))
    assert share > 0.75 and (load > 0).all() and abs(zc.std(ddof=1) - 1) < 1e-9, (share, load)
    print(f'  logistic slope {bl[1]:.3f} ± {sl[1]:.3f} (true 1.2); zero-truncated NB slope {bt[1]:.3f} ± {st[1]:.3f} (true 0.6), '
          f'alpha {at:.2f} (true 0.5); PCA share {share:.2f}, loadings {np.round(load, 2)}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--exposure'); ap.add_argument('--exposure-col', default='pop_above_10')
    ap.add_argument('--yang', nargs='?', const=os.path.expanduser('~/Downloads/countrymortality.xlsx'))
    ap.add_argument('--covariates'); ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        self_test(); raise SystemExit
    cov = None
    if a.covariates:
        with open(a.covariates, newline='', encoding='utf-8-sig') as f:
            cov = {r['iso3']: r for r in csv.DictReader(f)}
    docs = documents()
    if a.yang:
        expo, unmatched = load_yang(a.yang)
        label, note = 'interim_yang_deaths', 'INTERIM: denominator = Yang et al. (2022) dust-related deaths (countrymortality.xlsx, column N).'
        if unmatched:
            note += f'\nUnmatched country names ({len(unmatched)}): ' + '; '.join(unmatched)
    elif a.exposure:
        expo = load_exposure(a.exposure, a.exposure_col)
        label, note = f'exposure_{a.exposure_col}', f'Denominator = {a.exposure_col} from {os.path.basename(a.exposure)}.'
    else:
        ap.error('give --exposure or --yang (or --self-test)')
    res, models, index, logits = analyse(expo, docs, label, cov, note=note)
    print(note.split('\n')[0])
    for r in res:
        print(f"  {r['outcome']:<10} {r['sources']:<15} Gini {r['gini']:.3f} [{r['ci_low']:.3f}, {r['ci_high']:.3f}]  "
              f"{r['countries_with_docs']}/{r['countries']} countries with documents, {r['documents']} documents")
    for m in models:
        if m['term'] != 'intercept':
            print(f"  NB {m['outcome']:<10} {m['model']:<20} {m['term']:<22} IRR {m['IRR']:.3f} [{m['IRR_low']:.3f}, {m['IRR_high']:.3f}]  pseudo-R2 {m['pseudo_R2']:.3f}")
    cm = next((m for m in models if m['model'] == 'exposure + capacity index'), None)
    if cm:
        print(f"  capacity index = PC1 of log research output, income (1-4), internet %: {cm['pc1_variance_share']:.0%} of variance; "
              f"loadings {cm['loading_log_research_output']}, {cm['loading_income_ordinal']}, {cm['loading_internet_pct']}")
    for m in logits:
        if m['term'] != 'intercept':
            k = 'OR' if 'OR' in m else 'IRR'
            print(f"  {k:<3} {m['outcome']:<20} {m['model'][:40]:<40} {m['term']:<22} {m[k]:.3f} [{m[k+'_low']:.3f}, {m[k+'_high']:.3f}]  "
                  f"{m['n_with_documents']}/{m['n']}")
    print('  priority gaps (all documents): ' + ', '.join(r['iso3'] for r in index if r.get('priority_gap') and r['outcome'] == 'all'))
    if a.yang and unmatched:
        print(f'  {len(unmatched)} Yang et al. country names not matched to ISO3 (listed in README.txt)')
