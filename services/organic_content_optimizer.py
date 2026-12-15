"""Deterministic owned-content packaging; no external services or engagement writes."""
from __future__ import annotations

import re
from urllib.parse import urlencode

STOP = frozenset('the and for with from that this your you how are into what why'.split())


def optimize(record: dict) -> dict:
    provider = record['provider']
    if provider not in {'linkedin', 'youtube'}:
        raise ValueError('unsupported source')
    title = ' '.join(record['title'].split())
    description = record['description'].strip()
    url = record['url']
    if provider == 'youtube':
        expected = 'https://www.youtube.com/watch?v=' + record['post_id']
    else:
        expected = 'https://www.linkedin.com/feed/update/' + record['post_id'] + '/'
    if url != expected:
        raise ValueError('unexpected source URL')
    words = re.findall(r'[A-Za-z][A-Za-z0-9-]{2,}', title.lower())
    terms = list(dict.fromkeys(w for w in words if w not in STOP))[:8]
    first = next((line.strip() for line in description.splitlines() if line.strip()), '')
    summary = ' '.join(description.split())[:360]
    checks = {
        'title_present': bool(title),
        'description_present': bool(description),
        'topic_terms_present': bool(terms),
        'opening_line_present': bool(first),
        'opening_line_under_140_characters': bool(first) and len(first) <= 140,
    }
    if provider == 'youtube':
        checks['title_under_70_characters'] = bool(title) and len(title) <= 70
    links = {}
    for channel in ('linkedin', 'youtube', 'newsletter', 'website'):
        links[channel] = 'https://tapasadvisory.com/?' + urlencode({
            'utm_source': channel, 'utm_medium': 'organic',
            'utm_campaign': 'tapas_content', 'utm_content': provider + '_' + record['post_id'],
        })
    destination = 'linkedin' if provider == 'youtube' else 'youtube'
    return {
        'heuristic': {'checks': checks, 'passed': sum(checks.values()), 'total': len(checks),
                      'meaning': 'editorial checklist, not a reach or ranking prediction'},
        'keyword_candidates': terms, 'keyword_demand': None,
        'thumbnail_brief': {'headline': ' '.join(title.split()[:6]), 'review_required': True} if provider == 'youtube' else None,
        'drafts': {
            'website': {'title': title, 'summary': summary, 'source_url': url, 'status': 'review_required'},
            'newsletter': {'subject': title, 'body': summary + '\n\n' + url, 'status': 'review_required', 'audience': 'opt_in_only'},
            'companion': {'platform': destination, 'text': title + '\n\n' + summary + '\n\n' + url, 'status': 'review_required'},
            'advocacy': {'text': 'If relevant to your audience, consider sharing this resource in your own words: ' + url,
                         'status': 'review_required', 'participation': 'voluntary_no_reciprocity'},
        },
        'website_tracking_links': links,
        'measurement': {'search_volume': None, 'ctr': None, 'retention': None, 'predicted_reach': None},
        'paid_promotion_enabled': False,
    }


def measured_change(observations: list[tuple[str, int]]) -> dict | None:
    """Compare cumulative counts, without asserting organic or causal attribution."""
    if len(observations) < 2:
        return None
    ordered = sorted(observations, key=lambda pair: pair[0])
    start, end = ordered[0], ordered[-1]
    if start[0] == end[0] or any(type(x[1]) is not int or x[1] < 0 for x in ordered):
        return None
    return {'from': start[0], 'to': end[0], 'view_count_change': end[1] - start[1],
            'source': 'YouTube Data API videos.list', 'attribution': 'unknown'}
