"""Offline analytics for Tapas Advisory; imported evidence, never provider writes."""
from collections import Counter, defaultdict
from datetime import date, timedelta
from statistics import median
import re

SOURCES = {'youtube': {'youtube_studio', 'youtube_data_api'}, 'linkedin': {'linkedin_native_export'}}
METRICS = {'views', 'impressions', 'clicks', 'reactions', 'comments', 'shares', 'watch_seconds', 'followers_gained'}
STOP = set('the and for with from that this your you how are into what why'.split())


def _count(value):
    if value is None:
        return None
    if type(value) is not int or value < 0 or value > 10**15:
        raise ValueError('metric must be a nonnegative integer or null')
    return value


def analyze(records, as_of, owned_accounts):
    """Compare matched platform/format/age/source cohorts of >=5 distinct posts."""
    if not isinstance(records, list) or len(records) > 500:
        raise ValueError('provide at most 500 records')
    day = date.fromisoformat(as_of)
    seen, rows = set(), []
    for raw in records:
        if not isinstance(raw, dict):
            raise ValueError('record must be an object')
        p, source = raw.get('platform'), raw.get('source')
        if p not in SOURCES or source not in SOURCES[p]:
            raise ValueError('unsupported provenance')
        account, post = raw.get('account_id'), raw.get('post_id')
        if not all(isinstance(v, str) and 0 < len(v) <= 200 for v in (account, post)):
            raise ValueError('account and post required')
        observed = date.fromisoformat(raw['observed_on'])
        published = date.fromisoformat(raw['published_on'])
        if observed != day or published > observed:
            raise ValueError('use one observation date and valid publication date')
        key = (p, account, post)
        if key in seen:
            raise ValueError('duplicate post')
        seen.add(key)
        fmt = raw.get('format')
        if fmt not in ({'long_video','short'} if p == 'youtube' else {'text','document','image','video','article'}):
            raise ValueError('invalid format')
        title = raw.get('title', '')
        if not isinstance(title, str) or len(title) > 500:
            raise ValueError('invalid title')
        if raw.get('traffic') not in {'organic','all','unknown'}:
            raise ValueError('traffic attribution required')
        metrics = {m: _count(raw.get(m)) for m in METRICS}
        age = (observed - published).days
        age_band = '0-2d' if age < 3 else '3-7d' if age < 8 else '8-30d' if age < 31 else '31-90d' if age < 91 else '91d+'
        primary = 'views' if p == 'youtube' else 'impressions'
        denom = metrics['impressions']
        # Generic clicks are not YouTube thumbnail CTR.
        ctr = (metrics['clicks']/denom if p == 'linkedin' and denom and metrics['clicks'] is not None and metrics['clicks'] <= denom else None)
        interactions = [metrics[k] for k in ('reactions','comments','shares')]
        er = sum(interactions)/denom if p == 'linkedin' and denom and all(v is not None for v in interactions) else None
        rows.append(dict(platform=p, source=source, account_id=account, post_id=post, format=fmt, title=title, traffic=raw['traffic'], age_band=age_band, owned=owned_accounts.get(p)==account, primary_metric=primary, primary_value=metrics[primary], click_rate=ctr, interaction_rate=er, metrics=metrics))
    cohorts = defaultdict(list)
    for row in rows:
        key = tuple(row[k] for k in ('platform','format','age_band','source','traffic'))
        if row['primary_value'] is not None:
            cohorts[key].append(row)
    for row in rows:
        key = tuple(row[k] for k in ('platform','format','age_band','source','traffic'))
        peers = [r['primary_value'] for r in cohorts[key] if (r['account_id'],r['post_id']) != (row['account_id'],row['post_id'])]
        baseline = median(peers) if len(peers) >= 5 else None
        row['peer_count'] = len(peers)
        row['peer_median'] = baseline
        row['outlier_ratio'] = round(row['primary_value']/baseline, 3) if baseline and row['primary_value'] is not None else None
    topics = Counter()
    for row in rows:
        for word in set(re.findall(r'[a-z][a-z0-9-]{2,}',row['title'].lower()))-STOP:
            topics[(row['platform'], word)] += 1
    return {'as_of':as_of, 'records':rows, 'topic_frequency':[{'platform':p,'term':w,'observed_titles':n,'search_volume':None} for (p,w),n in sorted(topics.items(),key=lambda v:(-v[1],v[0]))[:50]], 'provenance':'operator-imported source data; not independently authenticated', 'method':'matched age/format/platform/source/traffic; peer median excludes focal post; not causal', 'paid_promotion_enabled':False}


def calendar(start):
    day = date.fromisoformat(start)
    return [{'date':(day+timedelta(days=offset)).isoformat(),'action':action,'status':'review_required'} for offset,action in [(0,'Check public visibility and metadata'),(1,'Review website and opt-in newsletter drafts'),(3,'Inspect source-reported performance and companion draft'),(7,'Compare matched cohort and retention'),(14,'Review next editorial experiment')]]
