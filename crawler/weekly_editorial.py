"""Shared, deterministic weekly research selection for CLI and API."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import re

SCHEMA_VERSION = 3
TOPICS = {
    'boss': ('보스', '길뚫', '듀나스', '베르가모트', '니벨룽겐', '마수'),
    'hunting': ('사냥', '분당', '경험치', '솔플', '파사', '사냥터'),
    'crafting': ('제작', '메이커', '재료', '칸쟈르', '일비', '강화'),
    'patch': ('패치', '업데이트', '이벤트', '점검', '오류'),
}
KST = timezone(timedelta(hours=9))


def topic(post):
    text = post.get('title', '') + ' ' + (post.get('excerpt') or '')
    return max(TOPICS, key=lambda key: sum(word in text for word in TOPICS[key])) if any(word in text for words in TOPICS.values() for word in words) else 'community'


def select_community(conn, start, end, limit=40):
    # Read the entire stored week: a popular category cannot hide a less popular guide.
    rows = conn.execute('''SELECT * FROM community_posts
        WHERE SUBSTR(COALESCE(published_at,first_seen_at),1,10) BETWEEN ? AND ?
        ORDER BY is_recommended DESC,recommends DESC,views DESC,source,source_post_id''', (start,end)).fetchall()
    groups = defaultdict(list)
    seen = set()
    for row in rows:
        post = dict(row)
        key = re.sub(r'\s+', '', post['title']).casefold()
        if key in seen:
            continue
        seen.add(key)
        post['topic'] = topic(post)
        groups[post['topic']].append(post)
    selected = []
    while len(selected) < limit and any(groups.values()):
        for key in (*TOPICS, 'community'):
            if groups[key] and len(selected) < limit:
                selected.append(groups[key].pop(0))
    return selected, [dict(r) for r in rows]


def relevant_sprites(conn, posts):
    text = ' '.join(p.get('title','') + ' ' + (p.get('content_excerpt') or p.get('excerpt') or '') for p in posts)
    result = []
    for kind, table in [('mob','mobs'),('npc','npcs'),('item','items')]:
        # Keep existing special-mob exclusion; no unrelated random filler.
        extra = 'AND id < 9000000' if kind == 'mob' else ''
        rows = conn.execute(f"SELECT id,name FROM {table} WHERE icon_url IS NOT NULL AND icon_url!='' {extra} ORDER BY id").fetchall()
        matches = [dict(r) for r in rows if len(r['name'] or '') >= 2 and r['name'] in text]
        matches.sort(key=lambda r: (-len(r['name']), r['id']))
        result.extend(dict(type=kind, **r) for r in matches[:20])
    return result


def enrich_material(conn, material, limit=40):
    start,end = material['week_start'],material['week_end']
    posts,all_posts = select_community(conn,start,end,limit)
    material['community_posts'] = posts
    material['schema_version'] = SCHEMA_VERSION
    dates = [(datetime.fromisoformat(start)+timedelta(days=i)).date().isoformat() for i in range(7)]
    counts = Counter((p.get('published_at') or p.get('first_seen_at') or '')[:10] for p in all_posts)
    material['coverage'] = {'daily_counts':{d:counts[d] for d in dates}, 'stored_count':len(all_posts),
        'candidate_count':len(posts), 'excerpt_count':sum(bool(p.get('excerpt')) for p in posts),
        'topics':dict(Counter(p['topic'] for p in posts))}
    warnings = []
    if any(not counts[d] for d in dates): warnings.append('커뮤니티 자료가 없는 날짜가 있습니다. 기간별 수집 누락인지 조용한 날인지 확인하세요.')
    if any(not p.get('excerpt') for p in posts): warnings.append('본문 발췌 없는 후보가 있습니다. 채택 전 원문을 확인하세요.')
    for state in material.get('crawl_status',[]):
        if state.get('needs_attention'): warnings.append(f"{state['source']} 수집 상태 확인 필요")
    material['warnings'] = warnings
    # Official attachment URLs are research pointers, not generated claims.
    from bs4 import BeautifulSoup
    for post in material.get('official_posts',[]) + material.get('updated_official_posts',[]):
        if post.get('post_id'):
            row=conn.execute('SELECT content_html FROM maple_land_posts WHERE post_id=?',(post['post_id'],)).fetchone()
            if row and row[0]:
                post['media_urls']=[i.get('src') for i in BeautifulSoup(row[0],'html.parser').select('img[src]') if i.get('src','').startswith('https://')][:8]
                post['has_image']=bool(post['media_urls'])
    material['sprite_pool'] = relevant_sprites(conn, material.get('official_posts',[]) + material.get('updated_official_posts',[]) + posts)
    return material


def patch_keywords(material):
    """Named entities from official text first; bounded fallback topic searches."""
    text = ' '.join(p.get('title','')+' '+(p.get('content_excerpt') or '') for p in material.get('official_posts',[]) + material.get('updated_official_posts',[]))
    names = re.findall(r'[<〈「“]([^>〉」”\n]{2,24})[>〉」”]',text)
    names += [r['name'] for r in material.get('sprite_pool',[]) if r['name'] in text]
    names += ['공략','사냥 경험치','제작']
    return list(dict.fromkeys(n.strip() for n in names if n.strip()))[:6]
