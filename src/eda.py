from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / 'reports/figures'
STAT = ROOT / 'reports/statistics'
for p in (FIG, STAT): p.mkdir(parents=True, exist_ok=True)
df = pd.read_csv(ROOT / 'data/prepared_v1/listings_prepared.csv', dtype={'postal_code': 'string'})
price, area, sqm = 'rent_eur', 'area_m2_checked', 'price_per_m2_checked'
flags = [c for c in df if c.startswith('mentions_')]
for c in [price, area, sqm, 'rooms']:
    df[c] = pd.to_numeric(df[c], errors='coerce')
for c in flags:
    df[c] = df[c].astype('string').str.lower().map({'true': 1, 'false': 0, '1': 1, '0': 0})
sns.set_theme(style='whitegrid', palette='deep')

def save(name, title):
    plt.title(title, pad=14)
    plt.tight_layout()
    plt.savefig(FIG / f'{name}.png', dpi=200, bbox_inches='tight')
    plt.close()
    print('Saved:', name)

def start(w=10, h=6):
    plt.figure(figsize=(w,h))

for i,c,label in [(1,price,'Advertised monthly rent (EUR)'),(2,area,'Checked floor area (m²)'),(3,sqm,'Advertised rent per m² (EUR)')]:
    start(); sns.histplot(df[c].dropna(), bins=45); plt.xlabel(label); save(f'{i:02d}_distribution_{c}', label + ' distribution')
start(); sns.scatterplot(data=df,x=area,y=price,alpha=.45); save('04_price_vs_area','Advertised rent vs. floor area')
start(); sns.boxplot(data=df,x='rooms',y=price,showfliers=False); plt.xticks(rotation=45); save('05_price_by_rooms','Rent by room count (fliers hidden)')
cols=[price,area,'rooms',sqm]+flags
corr=df[cols].corr(); corr.to_csv(STAT/'eda_pearson_correlations.csv')
df[cols].corr(method='spearman').to_csv(STAT/'eda_spearman_correlations.csv')
start(14,11); sns.heatmap(corr,annot=True,fmt='.2f',cmap='vlag',center=0,vmin=-1,vmax=1); save('06_correlation_heatmap','Pearson correlations (descriptive only)')
missing=df.isna().sum().sort_values(ascending=False); missing.rename('missing_count').to_csv(STAT/'eda_missing_values.csv')
start(10,9); missing[missing>0].sort_values().plot.barh(); plt.xlabel('Missing rows'); save('07_missing_values','Missing values by column')
postal=df.groupby('postal_code').agg(listings=(price,'size'),median_rent=(price,'median'),mean_rent=(price,'mean'),std_rent=(price,'std'),median_eur_m2=(sqm,'median'),median_area=(area,'median'),valid_rent=(price,'count'),valid_eur_m2=(sqm,'count'))
postal.to_csv(STAT/'eda_postal_statistics.csv')
valid=postal[postal.valid_eur_m2>=10]
start(10,8); valid.nlargest(20,'median_eur_m2').sort_values('median_eur_m2').median_eur_m2.plot.barh(); plt.xlabel('Median advertised EUR/m²'); save('08_postal_price_index','Top postal codes by median EUR/m² (n ≥ 10)')
start(10,8); postal.nlargest(20,'listings').sort_values('listings').listings.plot.barh(); save('09_postal_listing_counts','Most represented postal codes')
start(10,7); df.source.value_counts().head(15).sort_values().plot.barh(); save('10_sources','Listings by source')
start(); df.rent_type_checked.fillna('missing').value_counts().plot.bar(); plt.xticks(rotation=25); save('11_rent_types','Evidence-based rent type')
start(10,7); (df[flags].mean()*100).sort_values().plot.barh(); plt.xlabel('Share of nonmissing flags (%)'); save('12_mention_frequency','Property characteristic mentions (not verified amenities)')
start(10,7); positive=df.loc[df[price]>0,price]; sns.histplot(np.log1p(positive),bins=40); plt.xlabel('log(1 + advertised rent)'); save('13_log_rent','Log-transformed rent distribution')
start(10,7); top=postal.nlargest(10,'listings').index; sns.boxplot(data=df[df.postal_code.isin(top)],x='postal_code',y=sqm,order=list(top),showfliers=False); plt.xticks(rotation=45); save('14_postal_boxplots','EUR/m² by most represented postal codes (fliers hidden)')
segments=[]
for c in flags:
    for v,g in df.groupby(c):
        segments.append({'flag':c,'value':v,'count':len(g),'median_rent':g[price].median(),'median_eur_m2':g[sqm].median()})
seg=pd.DataFrame(segments); seg.to_csv(STAT/'eda_mention_segments.csv',index=False)
start(11,7); sns.barplot(data=seg,x='median_eur_m2',y='flag',hue='value',errorbar=None); save('15_mention_segments','Median EUR/m² by mention status (unadjusted)')
df[[price,area,'rooms',sqm]].describe(percentiles=[.01,.05,.25,.5,.75,.95,.99]).to_csv(STAT/'eda_descriptive_statistics.csv')
summary={'rows':len(df),'columns':len(df.columns),'postal_codes':int(df.postal_code.nunique()),'median_rent_eur':float(df[price].median()),'median_eur_m2':float(df[sqm].median()),'median_area_m2':float(df[area].median()),'rent_std_eur':float(df[price].std()),'rent_types':{str(k):int(v) for k,v in df.rent_type_checked.value_counts(dropna=False).items()},'missing_rooms':int(df.rooms.isna().sum()),'missing_street':int(df.street.isna().sum()),'price_area_pearson':float(corr.loc[price,area]),'postal_codes_with_10_valid_prices_per_m2':len(valid)}
(STAT/'eda_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
print(json.dumps(summary,indent=2))
print('EDA complete. Input unchanged.')
