"""Offline preparation of an existing candidate CSV; requires pandas and numpy.
No scraping, geocoding, price imputation or model training is performed.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path
import numpy as np
import pandas as pd

VERSION = '1.0'
NUMERIC = ['rent_eur', 'area_m2', 'rooms']


def norm(value):
    return re.sub(r'\s+', ' ', str(value).casefold()).strip()


def prepare(input_path, output_dir):
    input_path, output_dir = Path(input_path), Path(output_dir)
    if input_path.resolve() == (output_dir / 'listings_prepared.csv').resolve():
        raise ValueError('Input must not be an output file')
    df = pd.read_csv(input_path, dtype={'listing_id': str, 'postal_code': str})
    required = ['listing_id', 'title', 'description', 'postal_code', 'street',
                'locality', 'source', 'property_group_id'] + NUMERIC
    missing = set(required) - set(df.columns)
    if missing:
        raise ValueError(f'Missing columns: {sorted(missing)}')
    if df.listing_id.isna().any() or df.listing_id.duplicated().any():
        raise ValueError('Listing IDs must be present and unique')
    original_columns = df.columns.tolist()
    for col in NUMERIC:
        df[col] = pd.to_numeric(df[col], errors='coerce')
    reasons = {i: [] for i in df.index}
    evidence = []

    def flag(mask, reason):
        for i in df.index[mask.fillna(False)]:
            reasons[i].append(reason)

    title = df.title.fillna('').map(norm)
    desc = df.description.fillna('').map(norm)
    df['description_is_template'] = desc.str.startswith('wohnung zu mieten in ')
    # Mentions are text features, NOT confirmed amenities or absence indicators.
    feature_patterns = {
        'mentions_balcony': r'\bbalkon\w*|\bloggia\b',
        'mentions_terrace': r'\bterrass\w*|\bterass\w*',
        'mentions_garden': r'\bgarten\w*',
        'mentions_new_build': r'\bneubau\w*',
        'mentions_furnishing': r'\bmöbliert\w*|\bteilmöbliert\w*|\bvollmöbliert\w*|\bfurnished\b',
        'mentions_time_limit': r'\bbefristet\b|\bzwischenmiete\b|\bauf zeit\b',
        'mentions_wbs': r'\bwbs\b',
        'mentions_rent_incentive': r'mietfrei|mietfreien|mieten frei|einführungsangebot',
    }
    for column, pattern in feature_patterns.items():
        df[column] = title.str.contains(pattern, regex=True, na=False)
    df['wbs_title_evidence'] = 'not_mentioned'
    df.loc[df.mentions_wbs, 'wbs_title_evidence'] = 'mentioned_review'
    df.loc[title.str.contains(r'\bohne\s+wbs\b|\bkein\s+wbs\b'), 'wbs_title_evidence'] = 'explicit_without'
    df['area_m2_checked'] = df.area_m2
    df['area_precision_note'] = 'listing_card_value_may_be_rounded'
    # Review override is guarded by the evidence, not applied by ID alone.
    verified = df.listing_id.eq('60986419') & desc.str.contains('34,25 m²', regex=False)
    df.loc[verified, 'area_m2_checked'] = 34.25
    df.loc[verified, 'area_precision_note'] = '34.25_explicit_in_own_description'
    df['rent_type_checked'] = 'unknown'
    df['rent_type_evidence'] = ''
    cold = (df.listing_id.eq('60986419') & desc.str.contains('kaltmiete 685,00 €', regex=False)
            & df.rent_eur.eq(685))
    df.loc[cold, 'rent_type_checked'] = 'cold'
    df.loc[cold, 'rent_type_evidence'] = 'Kaltmiete 685,00 € in own description equals rent_eur'
    # Evidence audit: never assign the type of a keyword to an unrelated price.
    pattern = r'\b(?:kaltmiete\w*|warmmiete\w*|nettokaltmiete\w*|gesamtmiete|pauschalmiete|warm|kalt)\b|all[ -]inclusive'
    for row in df.itertuples():
        for field in ['title', 'description']:
            value = getattr(row, field)
            text = '' if pd.isna(value) else str(value)
            for match in re.finditer(pattern, text, re.I):
                evidence.append({'listing_id': row.listing_id, 'rent_eur': row.rent_eur,
                                 'field': field, 'keyword': match.group(),
                                 'context': text[max(0, match.start()-60):match.end()+140]})
    # Conservative scope rules; 'WG geeignet' and 'Nachmieter gesucht' are not exclusions.
    flag(title.str.contains(r'\btauschwohnung\b|\bwohnungstausch\b|\bnur\s+tausch\b'), 'exchange_offer')
    flag(title.str.contains(r'\bwg[ -]*zimmer\b|\bwohngemeinschaft\s+1\s+vollmöbliertes\s+zimmer\b|\b\d+\s*m[²2]?\s+in\s+wg\b'), 'room_offer')
    ambiguity = r'\bwg[ -]neugründung\b|\bwg[ -]living\b|\b1\s+wg\b'
    flag(title.str.contains(ambiguity), 'shared_housing_scope_review')
    # Reviewed price-basis conflicts, conditional on the current text and price.
    conflicts = {'60945160': (690, '740'), '60763450': (590, '850'), '60695031': (760, '935')}
    for listing_id, (price, amount) in conflicts.items():
        mask = df.listing_id.eq(listing_id) & df.rent_eur.eq(price) & title.str.contains(amount, regex=False)
        flag(mask, 'explicit_warm_amount_differs_from_price_field')
    for col in NUMERIC:
        flag(~np.isfinite(df[col]) | df[col].le(0), f'invalid_{col}')
    flag(~df.postal_code.fillna('').str.fullmatch(r'\d{5}'), 'invalid_postal_code')
    df['price_per_m2_checked'] = (df.rent_eur / df.area_m2_checked.where(df.area_m2_checked.gt(0))).round(2)
    # Suspicious extremes receive review flags, not automatic deletion.
    df['area_extreme_review'] = df.area_m2_checked.lt(10) | df.area_m2_checked.gt(500)
    flag(df.area_extreme_review, 'area_requires_review')
    df['preparation_reasons'] = ['; '.join(reasons[i]) for i in df.index]
    df['preparation_status'] = np.where(df.preparation_reasons.eq(''), 'candidate', 'held_for_review')
    prepared = df[df.preparation_status.eq('candidate')].copy()
    held = df[df.preparation_status.ne('candidate')].copy()
    # Keep all potential duplicate matches in one connected group for later ML splitting.
    parent = {i: i for i in prepared.index}
    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    def connect(indices):
        indices = list(indices)
        for i in indices[1:]:
            parent[root(i)] = root(indices[0])
    work = prepared.copy()
    work['_title'] = work.title.fillna('').map(norm)
    work['_street'] = work.street.fillna('').map(norm)
    groupspecs = [(['property_group_id'], work.property_group_id.notna()),
                  (['_title', 'postal_code'] + NUMERIC, work._title.ne('')),
                  (['_street', 'postal_code'] + NUMERIC, work._street.ne(''))]
    for keys, mask in groupspecs:
        grouping = keys[0] if len(keys) == 1 else keys
        for indices in work.loc[mask].groupby(
            grouping, dropna=False
        ).groups.values():
            connect(indices)
    components = {}
    for i in prepared.index:
        components.setdefault(root(i), []).append(i)
    for indices in components.values():
        gid = 'group_' + min(prepared.loc[indices, 'listing_id'])
        prepared.loc[indices, 'split_group_id'] = gid
        prepared.loc[indices, 'potential_duplicate_group_size'] = len(indices)
    # Existing unresolved pair is retained; no newly detected pair is silently removed.
    reports = output_dir / 'reports'
    reports.mkdir(parents=True, exist_ok=True)
    def save(table, name):
        table.to_csv(reports / name, index=False, encoding='utf-8-sig')
    for name, table in [('listings_all_decisions.csv', df), ('listings_prepared.csv', prepared), ('listings_review_queue.csv', held)]:
        table.to_csv(output_dir / name, index=False, encoding='utf-8-sig')
    save(pd.DataFrame(evidence, columns=['listing_id','rent_eur','field','keyword','context']), 'rent_evidence.csv')
    save(prepared[prepared.potential_duplicate_group_size.gt(1)], 'duplicate_groups.csv')
    cols = ['rent_eur', 'area_m2_checked', 'rooms', 'price_per_m2_checked']
    save(prepared[cols].describe().rename_axis('statistic').reset_index(), 'descriptive_statistics.csv')
    save(pd.DataFrame({'column': prepared.columns, 'missing_count': prepared.isna().sum().values,
                      'missing_percent': prepared.isna().mean().values*100}), 'missing_values.csv')
    iqr_rows = []
    for col in cols:
        q1, q3 = prepared[col].quantile([.25, .75]); iqr = q3-q1
        low, high = q1-1.5*iqr, q3+1.5*iqr
        count = int(((prepared[col]<low)|(prepared[col]>high)).sum())
        iqr_rows.append(dict(variable=col,Q1=q1,Q3=q3,IQR=iqr,lower_bound=low,upper_bound=high,
                             outlier_count=count,outlier_percent=100*count/max(len(prepared),1)))
    save(pd.DataFrame(iqr_rows), 'iqr_report.csv')
    for method in ['pearson','spearman']:
        # Derived price/m² deliberately omitted from this basic matrix.
        save(prepared[['rent_eur','area_m2_checked','rooms']].corr(method=method).rename_axis('variable').reset_index(), f'correlation_{method}.csv')
    for col in ['source','locality','rent_type_checked','wbs_title_evidence']:
        save(prepared[col].value_counts(dropna=False).rename_axis(col).reset_index(name='count'), f'counts_{col}.csv')
    summary = dict(pipeline_version=VERSION,input_sha256=hashlib.sha256(input_path.read_bytes()).hexdigest(),
                   input_rows=len(df),prepared_rows=len(prepared),review_rows=len(held),
                   template_descriptions=int(df.description_is_template.sum()),
                   rent_type_counts=prepared.rent_type_checked.value_counts().to_dict(),
                   missing_street=int(prepared.street.isna().sum()),
                   area_precision_corrections=int(verified.sum()),
                   potential_duplicate_rows=int(prepared.potential_duplicate_group_size.gt(1).sum()),
                   review_reasons=held.preparation_reasons.str.split('; ').explode().value_counts().to_dict())
    (output_dir / 'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    # Explicit feature allowlist. Do NOT feed all dataframe columns to a model.
    features = ['area_m2_checked','rooms','postal_code','locality'] + list(feature_patterns)
    (output_dir / 'feature_schema.json').write_text(json.dumps({
        'target':'rent_eur', 'candidate_features': features, 'split_group':'split_group_id',
        'interpretation':'advertised price of unknown basis for most rows, not legal/fair rent',
        'exclude_from_features':['price_per_m2','price_per_m2_checked','price_per_m2_original','rent_eur',
                                 'title','description','listing_id','url','page_number','parsed_at','warm_rent_eur_evidence'],
        'notes':['Mention flags are title evidence, not confirmed amenities.',
                 'Do not impute or scale before train/test split.',
                 'Use grouped splitting; this snapshot does not support temporal validation.',
                 'WBS and temporary rentals remain present and require segment analysis.',
                 'Unknown rent basis is not resolved by this pipeline.']},ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


if __name__ == '__main__':
    base = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=base/'data/processed/berlin_apartment_candidates_dedup.csv')
    parser.add_argument('--output', type=Path, default=base/'data/prepared_v1')
    args = parser.parse_args()
    prepare(args.input, args.output)
