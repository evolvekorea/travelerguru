"""Generate static archive cards and related links for Traveler Guru.

build(root, stage, date) reads the prepared overlay first. It returns only
changed UTF-8 documents so the publisher can include them in its transaction.
"""
from html import escape as h
from pathlib import Path

import json
import re

CATEGORIES = {'food': '맛집', 'travel': '여행기', 'stay': '숙소', 'other': '여행 가이드'}
COUNTRIES = {'korea': '대한민국', 'indonesia': '인도네시아'}
FOLDERS = [c + '/' + k for c in COUNTRIES for k in ('food', 'travel', 'stay')] + ['other']
# Prefer nearby reviews. Cuisine and trip stops connect places without a local cluster.
GROUPS = [
    '하남 미사리 미사역 스타필드하남', '목포', '군산', '광화문 정동직영점 도렴빌딩',
    '강원 횡성 춘천 평창', '성수', '잠실 송파 석촌호수', '우붓 Ubud',
    '짱구', '사파리 라이언 와룽레공', 'KE432 KE433 공항 에어포트',
    '짬뽕 탕수육 짜장 중화요리 안동반점 강동원 중국집', '막국수 비빔국수 메밀 면옥',
    '빵 제과점 두쫀쿠 크림라떼 카페 빙수', '한돈 냉삼 곱창 생고기 육회 직화구이',
    '룸 코스요리 샤브샤브 파스타 후토마끼', '멕시칼리 타코', '추어탕 쫄복탕 곰탕',
]
# Explicit links connect the flights, daily itinerary, stays and restaurant visits.
BALI = {
    '/other/2': ['/other/3', '/indonesia/travel/발리여행-1-2일차', '/other/제네시스에어포트'],
    '/other/3': ['/other/2', '/indonesia/travel/발리여행-7일차', '/other/제네시스에어포트'],
    '/indonesia/travel/발리여행-1-2일차': ['/other/2', '/indonesia/stay/마라리버사파리롯지', '/indonesia/food/9', '/indonesia/food/10'],
    '/indonesia/travel/발리여행-3일차': ['/indonesia/stay/카만달루우붓', '/indonesia/food/13', '/indonesia/food/15'],
    '/indonesia/travel/발리여행-4일차': ['/indonesia/stay/카만달루우붓', '/indonesia/food/14', '/indonesia/food/16', '/indonesia/food/17'],
    '/indonesia/travel/발리여행-7일차': ['/other/3'],
}


def groups(p):
    text = p['title'] + ' ' + p['excerpt']
    return {i for i, g in enumerate(GROUPS) if any(word in (p['title'] if i < 7 else text) for word in g.split())}


def related(post, posts):
    url = post['url']
    selected = BALI.get(url, [])
    tags = groups(post)
    def score(p):
        dst = p['url']
        if dst in selected:
            return 100 - selected.index(dst)
        if url in BALI.get(dst, []):
            return 75
        if p['category'] == post['category'] == 'other':
            return 60
        if post['country'] != p['country'] or 'other' in (p['category'], post['category']):
            return 0
        common = tags & groups(p)
        location = any(i < 10 for i in common)
        city = p['title'].split()[0].strip('[]')
        same_city = len(city) >= 2 and city in post['title'] and city != '발리'
        return 1 + 20 * (location or same_city) + 8 * len(common) + 2 * (p['category'] == post['category'])
    ranked = sorted(((score(p), p) for p in posts if p['url'] != url),
                    key=lambda pair: (pair[0], pair[1]['date']), reverse=True)
    close = [p for points, p in ranked if points > 3]
    return close[:6] if len(close) >= 2 else [p for points, p in ranked if points > 0][:3]


def card(p, compact=False):
    url, title, thumb, desc = (h(p[k]) for k in ('url', 'title', 'thumb', 'excerpt'))
    cat = CATEGORIES[p['category']]
    if compact:
        return (f'<a class="card" href="{url}"><img class="card-img" src="{thumb}" alt="{title}" loading="lazy" decoding="async">'
                f'<div class="card-body"><span class="card-cat"># {cat}</span><h3 class="card-title">{title}</h3>'
                f'<p class="card-excerpt">{desc}</p></div></a>')
    badge = '<span class="rec">👍 추천</span>' if p.get('recommend') is True else ''
    place = COUNTRIES.get(p['country'], '여행 준비')
    date = h(p['date'].replace('-', '.'))
    return (f'<a class="post" href="{url}"><div class="picture"><img src="{thumb}" alt="{title}" loading="lazy" decoding="async">{badge}</div>'
            f'<div class="meta"><span>{place} · {cat}</span><span>{date}</span></div><h3>{title}</h3><p>{desc}</p></a>')


def replace_one(text, pattern, value):
    text, count = re.subn(pattern, lambda m: value(m) if callable(value) else value, text, flags=re.S)
    if count != 1:
        raise ValueError(f'Expected one match for {pattern}, found {count}')
    return text


def slot(text, key, markup):
    # Named end markers make complex nested HTML safe to replace on later runs.
    end = f'<!-- /{key} -->'
    pattern = rf'(<[\w-]+ [^<>]*\bid="{key}"[^<>]*>)'
    if end in text:
        pattern += '.*?' + re.escape(end)
    return replace_one(text, pattern, lambda m: m[1] + markup + end)


def listing(text, folder, posts):
    country, _, category = folder.partition('/')
    if folder == 'other':
        category = 'other'
    name = ' '.join(filter(None, (COUNTRIES.get(country), CATEGORIES.get(category))))
    pool = [p for p in posts if (p['category'] == 'other' if category == 'other'
                                else p['country'] == country and p['category'] != 'other')]
    items = [p for p in pool if not category or p['category'] == category]
    filters = []
    for cat in (['other'] if category == 'other' else ['', 'travel', 'food', 'stay']):
        url = '/other/' if cat == 'other' else '/' + country + '/' + (cat + '/' if cat else '')
        count = sum(not cat or p['category'] == cat for p in pool)
        css = 'filter active' if category == cat else 'filter'
        current = ' aria-current="page"' if category == cat else ''
        filters.append(f'<a class="{css}" href="{url}"{current}>{CATEGORIES.get(cat,"전체 기록")} {count}</a>')
    for key, content in [('breadCountry', name), ('countryName', name), ('countryEn', country.upper() if country in COUNTRIES else 'TRAVEL ARCHIVE'),
                         ('countryDescription', '직접 다녀온 곳의 이야기와 여행 준비 정보'), ('filters', ''.join(filters)),
                         ('resultCount', f'{len(items)}개의 기록'),
                         ('listPosts', '\n'.join(map(card, items)) or '<p class="empty">아직 등록된 기록이 없습니다. 다른 분류를 살펴보세요.</p>')]:
        text = slot(text, key, content)
    return text


def home(text, posts):
    recent = [p for p in posts if p['category'] != 'other'][:3]
    text = slot(text, 'recent', '\n'.join(map(card, recent)))
    countries = []
    for key, name in COUNTRIES.items():
        count = sum(p['country'] == key and p['category'] != 'other' for p in posts)
        countries.append(f'<a class="country" href="/{key}/"><div><h3>{name}</h3><small>{count}개의 기록</small></div><span class="round" aria-hidden="true">→</span></a>')
    text = slot(text, 'countries', ''.join(countries))
    lead = next(p for p in posts if p['category'] == 'travel')
    text = replace_one(text, r'id="featureLink"(?: href="[^"]*")?><img id="featureImage"[^>]*>',
                       f'id="featureLink" href="{h(lead["url"])}"><img id="featureImage" src="{h(lead["thumb"])}" alt="{h(lead["title"])}">')
    text = slot(text, 'featureTitle', h(lead['title']))
    text = slot(text, 'featureMeta', '여행기록 · ' + h(lead['date'].replace('-', '.')))
    return slot(text, 'featureExcerpt', h(lead['excerpt']))


def build(root, stage, date):
    root, stage = Path(root), Path(stage)
    result = {}
    def read(key):
        path = stage / key if (stage / key).is_file() else root / key
        if not path.resolve().is_relative_to((stage if path.is_relative_to(stage) else root).resolve()):
            raise ValueError(str(path))
        return path.read_text(encoding='utf-8')

    posts = []
    for folder in FOLDERS:
        for p in json.loads(read(folder + '/index.json').lstrip('\ufeff')):
            url = p['url']
            if not re.fullmatch('/' + folder + r'/[\w-]+', url):
                raise ValueError('Invalid post URL: ' + url)
            posts.append(dict(p, category=folder.split('/')[-1]))
    posts.sort(key=lambda p: p['date'], reverse=True)
    if len({p['url'] for p in posts}) != len(posts):
        raise ValueError('Duplicate post URL')
    for folder in ['', *COUNTRIES, *FOLDERS]:
        key = (folder + '/' if folder else '') + 'index.html'
        before = read(key)
        text = listing(before, folder, posts) if folder else home(before, posts)
        if text != before:
            result[key] = text
    for p in posts:
        key = p['url'][1:] + '.html'
        before = read(key)
        cards = '\n'.join(card(item, True) for item in related(p, posts))
        # The publisher serializes the template via BeautifulSoup, which can reorder attributes.
        text = replace_one(before, r'(<div [^>]*\bid="rel-row"[^>]*>).*?</section>',
                           lambda m: m[1] + '\n' + cards + '\n</div></section>')
        if text != before:
            result[key] = text
    xml = read('sitemap.xml')
    for key in result:
        url = 'https://travelerguru.co.kr/' + (key[:-10] if (key == 'index.html' or key.endswith('/index.html')) else key[:-5])
        pattern = r'(<loc>' + re.escape(url) + r'</loc>\s*<lastmod>)[^<]*'
        xml = replace_one(xml, pattern, lambda m: m[1] + date)
    if xml != read('sitemap.xml'):
        result['sitemap.xml'] = xml
    return result


if __name__ == '__main__':
    import argparse
    from datetime import date
    parser = argparse.ArgumentParser(description='Update static links from the published post indexes.')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    edits = build(root, root, date.today().isoformat())
    for name, text in edits.items():
        print(name)
        if not args.check:
            (root / name).write_text(text, encoding='utf-8')
    if args.check and edits:
        raise SystemExit('Regenerate static links before deploying.')
