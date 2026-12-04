"""Publication quality rules; no network or database side effects."""
from datetime import date, timedelta


def editorial_problems(content, material=None):
    errors = []
    sections = content.get('sections')
    if not isinstance(sections,list): return ['sections 배열이 필요합니다.']
    if not isinstance(content.get('tldr'),list) or len(content['tldr'])!=5 or any(not isinstance(line,str) or not line.strip() for line in content['tldr']):
        errors.append('tldr은 비어 있지 않은 5줄이어야 합니다.')
    ids={s.get('id') for s in sections if isinstance(s,dict)}
    if not {'headline','official','community'} <= ids: errors.append('필수 섹션 누락: headline/official/community')
    seen, titles = set(), set()
    for section in sections:
        if not isinstance(section,dict): continue
        sid = section.get('id')
        if sid in seen: errors.append(f'중복 섹션: {sid}')
        seen.add(sid)
        articles = section.get('articles')
        if not isinstance(articles,list):
            errors.append(f'[{sid}] articles 배열이 필요합니다.')
            continue
        if sid == 'headline' and len(articles) != 1: errors.append('헤드라인은 정확히 1건이어야 합니다.')
        if sid in ('official','community') and not articles and not section.get('empty_reason'):
            errors.append(f'[{sid}] 자료 부족 사유(empty_reason)가 필요합니다.')
        for article in articles:
            if not isinstance(article,dict): continue
            if not article.get('sources') or not isinstance(article['sources'],list) or any(not isinstance(ref,dict) or not str(ref.get('url','')).startswith(('https://','http://')) for ref in article['sources']):
                errors.append('기사별 유효한 출처 링크가 필요합니다.')
            title = str(article.get('title','')).strip()
            if title in titles: errors.append(f'중복 기사 제목: {title}')
            titles.add(title)
            paragraphs = article.get('paragraphs')
            if not isinstance(paragraphs,list) or (sid != 'humor' and not paragraphs) or any(not isinstance(p,str) or not p.strip() for p in paragraphs):
                errors.append(f'[{sid}] 비어 있거나 잘못된 기사 본문: {title}')
    try:
        start,end = date.fromisoformat(content['week_start']),date.fromisoformat(content['week_end'])
        if start.weekday()!=0 or end-start!=timedelta(days=6): errors.append('발행 기간은 월요일부터 일요일까지 7일이어야 합니다.')
    except (ValueError,KeyError,TypeError): errors.append('유효한 발행 기간이 필요합니다.')
    if material is None or material.get('schema_version',0)<3: return errors
    review = content.get('_meta',{}).get('editorial_review',{})
    if not isinstance(review,dict): return errors+['editorial_review 객체가 필요합니다.']
    if not str(review.get('coverage_note','')).strip(): errors.append('기간별 수집량·실패·분야 편중 검토(coverage_note)가 필요합니다.')
    if not str(review.get('visual_note','')).strip(): errors.append('표지·카드의 주제 적합성/모바일 가독성 검토(visual_note)가 필요합니다.')
    notes = review.get('source_notes',{})
    posts = {p['url']:p for key in ('official_posts','updated_official_posts','community_posts','supplemental_posts') for p in material.get(key,[]) if p.get('url')}
    for section in sections:
        if not isinstance(section,dict) or not isinstance(section.get('articles'),list): continue
        for article in section['articles']:
            if not isinstance(article,dict): continue
            for source in article.get('sources') or []:
                if not isinstance(source,dict): continue
                url = source.get('url')
                note = notes.get(url,{}) if isinstance(notes,dict) else {}
                if not isinstance(note,dict) or not str(note.get('finding','')).strip(): errors.append(f'채택 출처의 사실/조건 검토 기록 누락: {url}')
                if posts.get(url,{}).get('has_image') and not str(note.get('image_check','')).strip(): errors.append(f'첨부 이미지 확인/사용 제외 판단 누락: {url}')
    return errors


def issue_render_digest(issue):
    import copy
    import hashlib
    import json
    content=copy.deepcopy(issue)
    content.pop('_meta',None)
    return hashlib.sha256(json.dumps(content,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
