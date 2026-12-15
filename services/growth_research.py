"""Quota-bounded YouTube research and descriptive experiment comparisons."""
from datetime import date, datetime, timezone
from math import sqrt
import re

VIDEO_URL = 'https://www.googleapis.com/youtube/v3/videos'


def video_ids(ids):
    if not isinstance(ids, list) or not 1 <= len(ids) <= 50:
        raise ValueError('provide 1 to 50 video IDs')
    if any(not isinstance(x, str) or not re.fullmatch(r'[A-Za-z0-9_-]{11}', x) for x in ids):
        raise ValueError('invalid video ID')
    return list(dict.fromkeys(ids))


def public_video_records(data, ids, observed_on):
    """Do not infer Shorts from duration; return facts for operator classification."""
    allowed = set(video_ids(ids))
    date.fromisoformat(observed_on)
    result = []
    for item in data.get('items', []):
        pid = item.get('id')
        snippet = item.get('snippet') or {}
        status = item.get('status') or {}
        stats = item.get('statistics') or {}
        if pid not in allowed or status.get('privacyStatus') != 'public':
            continue
        channel = snippet.get('channelId')
        published = snippet.get('publishedAt')
        if not isinstance(channel, str) or not channel or not isinstance(published, str):
            continue
        try:
            day = datetime.fromisoformat(published.replace('Z', '+00:00')).date().isoformat()
        except ValueError:
            continue
        if day > observed_on:
            continue
        def count(k):
            v = stats.get(k)
            return int(v) if isinstance(v, str) and re.fullmatch(r'[0-9]{1,15}', v) else None
        result.append({'platform':'youtube','source':'youtube_data_api','account_id':channel,'post_id':pid,'title':str(snippet.get('title') or '')[:500],'published_on':day,'observed_on':observed_on,'traffic':'all','format':None,'views':count('viewCount'),'comments':count('commentCount'),'duration':(item.get('contentDetails') or {}).get('duration')})
        allowed.remove(pid)
    return result


async def read_public_videos(client, token, ids):
    ids = video_ids(ids)
    response = await client.get(VIDEO_URL, headers={'Authorization':'Bearer '+token}, params={'part':'snippet,status,statistics,contentDetails','id':','.join(ids)})
    response.raise_for_status()
    return public_video_records(response.json(), ids, datetime.now(timezone.utc).date().isoformat())


def experiment(variants):
    """Descriptive CTR with Wilson interval; no causal or native-test winner claim."""
    if not isinstance(variants,list) or not 2 <= len(variants) <= 10:
        raise ValueError('provide 2 to 10 variants')
    seen = set()
    output = []
    for row in variants:
        name, n, k = row['name'], row['impressions'], row['clicks']
        if not isinstance(name,str) or not name.strip() or len(name)>100 or name in seen:
            raise ValueError('unique variant names required')
        if type(n) is not int or type(k) is not int or not 0 < n <= 10**12 or not 0 <= k <= n:
            raise ValueError('invalid counts')
        seen.add(name)
        p = k/n
        z = 1.95996398454
        d = 1+z*z/n
        center = (p+z*z/(2*n))/d
        half = z*sqrt(p*(1-p)/n+z*z/(4*n*n))/d
        output.append({'name':name,'impressions':n,'clicks':k,'ctr':p,'wilson_95':[max(0,center-half),min(1,center+half)]})
    return {'variants':output,'winner':None,'note':'Imported counts only. Wilson intervals assume independent Bernoulli trials; repeated viewers, unequal traffic, placement and timing can invalidate that assumption. Not a native experiment result or causal comparison.'}
