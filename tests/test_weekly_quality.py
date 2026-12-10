import copy
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image, ImageFont
from crawler.weekly_editorial import select_community, relevant_sprites, patch_keywords
from crawler.weekly_quality import editorial_problems
from scripts.weekly_news_render import render_issue_images, validate_rendered_images
from scripts.weekly_news_generate import _collect_images
from test_weekly_news import sample_issue, sample_material


class WeeklyQualityTests(unittest.TestCase):
    def test_empty_and_duplicate_articles(self):
        issue=sample_issue(sample_material())
        issue['sections'][0]['articles']=[]
        issue['sections'][1]['articles'][0]['paragraphs']=[]
        errors=editorial_problems(issue)
        self.assertTrue(any('헤드라인' in e for e in errors))
        self.assertTrue(any('기사 본문' in e for e in errors))
        issue['week_end']='2026-07-25'
        self.assertTrue(any('7일' in e for e in editorial_problems(issue)))

    def test_review_and_image_evidence_required(self):
        material=sample_material(); material['schema_version']=3
        material['community_posts'][0]['has_image']=True
        issue=sample_issue(material)
        self.assertTrue(editorial_problems(issue,material))
        issue['_meta']['editorial_review']={'coverage_note':'기간 전체 확인','visual_note':'렌더 후 검수 예정',
            'source_notes':{p['url']:{'finding':'본문과 조건 확인','image_check':'이미지의 수치를 사용하지 않음'} for p in material['official_posts']+material['community_posts']}}
        self.assertEqual(editorial_problems(issue,material),[])
        del issue['_meta']['editorial_review']['source_notes'][material['community_posts'][0]['url']]['image_check']
        self.assertTrue(any('이미지' in e for e in editorial_problems(issue,material)))

    def test_balanced_candidates_and_dedup(self):
        c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
        c.execute('CREATE TABLE community_posts(source,source_post_id,title,excerpt,published_at,first_seen_at,is_recommended,recommends,views)')
        for i in range(20): c.execute('INSERT INTO community_posts VALUES(?,?,?,?,?,?,?,?,?)',('dcinside',str(i),'자유글'+str(i),'본문','2026-07-20','2026-07-20',1,1000-i,5000))
        c.execute('INSERT INTO community_posts VALUES(?,?,?,?,?,?,?,?,?)',('dcinside','21','보스 길뚫 공략','본문','2026-07-21','2026-07-21',0,0,1))
        c.execute('INSERT INTO community_posts VALUES(?,?,?,?,?,?,?,?,?)',('dcinside','22','보스 길뚫 공략','본문','2026-07-21','2026-07-21',0,0,1))
        rows,all_rows=select_community(c,'2026-07-20','2026-07-26',4)
        self.assertEqual(len(rows),4)
        self.assertEqual(sum(r['title']=='보스 길뚫 공략' for r in rows),1)
        self.assertEqual(rows,select_community(c,'2026-07-20','2026-07-26',4)[0])
        self.assertEqual(len(all_rows),22)
        c.close()

    def test_render_manifest_and_corruption(self):
        issue=sample_issue(sample_material());issue['cover']['sprites']=[]
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            render_issue_images(issue,out)
            self.assertEqual(validate_rendered_images(issue,out),[])
            issue['sections'][0]['articles'][0]['paragraphs']=['기사가 변경됨']
            self.assertTrue(any('렌더 이후' in e for e in validate_rendered_images(issue,out)))
            render_issue_images(issue,out)
            (out/'cover.png').write_bytes(b'corrupt')
            self.assertTrue(validate_rendered_images(issue,out))

    def test_all_layouts_and_large_sprite_fit(self):
        from scripts.weekly_news_render import render_scene
        sprite=Image.new('RGBA',(2000,1200),(240,100,20,255))
        with patch('scripts.weekly_news_render._load_sprite',return_value=sprite):
            image=render_scene({'title':'대형 보스','sprites':[{'type':'mob','id':100100}],'caption':'제목 보호'})
            self.assertEqual(image.size,(1200,630))
        for layout,n in [('comparison',2),('briefing',3)]:
            image=render_scene({'layout':layout,'title':'이번 주 핵심','panels':[{'label':'조건 확인','text':'직업과 레벨, 경험치 쿠폰을 구분합니다.'} for _ in range(n)]},'card')
            self.assertEqual(image.size,(800,420))

    def test_missing_card_slot_is_rejected(self):
        issue=sample_issue(sample_material());issue['cover']['sprites']=[]
        issue['sections'][0]['articles'][0]['card']={'title':'카드','sprites':[]}
        with tempfile.TemporaryDirectory() as tmp:
            render_issue_images(issue,Path(tmp))
            del issue['sections'][0]['articles'][0]['card_slot']
            self.assertTrue(validate_rendered_images(issue,Path(tmp)))

    def test_publish_requires_actual_visual_review(self):
        issue=sample_issue(sample_material());issue['cover']['sprites']=[]
        issue['_meta']['material_schema_version']=3
        with tempfile.TemporaryDirectory() as tmp,patch('scripts.weekly_news_generate.OUT_DIR',Path(tmp)):
            render_issue_images(issue,Path(tmp)/'images-2026-07-20')
            with self.assertRaisesRegex(Exception,'육안 검수'): _collect_images('2026-07-20',issue)

class WeeklyIntegrationTests(unittest.TestCase):
    def test_cli_and_api_material_match_on_same_database(self):
        from scripts.weekly_news_generate import _collect_local
        from api.routes import weekly_news
        from starlette.requests import Request
        root=Path(__file__).resolve().parents[1]
        c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
        with sqlite3.connect(f'file:{root}/data/maple.db?mode=ro',uri=True) as original: original.backup(c)
        class KeepOpen:
            def __getattr__(self,name): return getattr(c,name)
            def close(self): pass
        with patch('crawler.db.get_connection',return_value=KeepOpen()),patch.object(weekly_news,'get_connection',return_value=KeepOpen()),patch.object(weekly_news,'_require_admin'):
            local=_collect_local('2026-11-23')
            remote=weekly_news.get_weekly_material(Request({'type':'http','headers':[]}),week_start='2026-11-23',week_end=None,community_limit=40)
        for key in ['community_posts','coverage','sprite_pool','official_posts','schema_version']:
            self.assertEqual(local[key],remote[key])
        self.assertEqual(local['schema_version'],3)
        self.assertNotIn('RANDOM',Path(root/'crawler/weekly_editorial.py').read_text())
        c.close()

    def test_api_published_schema3_rejects_unreviewed_images(self):
        from api.routes.weekly_news import _validate_content
        from fastapi import HTTPException
        material=sample_material();issue=sample_issue(material)
        issue['_meta']['material_schema_version']=3
        with self.assertRaises(HTTPException): _validate_content(issue,published=True)

    def test_keyword_search_preserves_date_scope_and_limits(self):
        import asyncio
        from unittest.mock import AsyncMock
        from crawler.parsers.dcinside import crawl_weekly_search, DcinsideParser
        c=sqlite3.connect(':memory:')
        c.execute('CREATE TABLE community_posts(source,source_post_id,is_recommended)')
        c.execute("INSERT INTO community_posts VALUES('dcinside','1',1)")
        rows=[{'source_post_id':'1','published_at':'2026-07-21'}, {'source_post_id':'2','published_at':'2026-07-27'}]
        client=AsyncMock();client.get.return_value='html'
        with patch.object(DcinsideParser,'parse_list',return_value=rows),patch.object(DcinsideParser,'save') as save:
            result=asyncio.run(crawl_weekly_search(c,client,keywords=['보스']*8,week_start='2026-07-20',week_end='2026-07-26',pages=2))
        self.assertEqual(client.get.await_count,12)
        self.assertEqual(save.call_count,12)
        self.assertEqual(save.call_args.args[1]['is_recommended'],1)
        self.assertFalse(result['complete'])
        self.assertEqual(result['saved'],12)
        c.close()

    def test_session_import_render_review_audit_dry_publish(self):
        from click.testing import CliRunner
        from scripts import weekly_news_generate as gen
        material=sample_material();material['schema_version']=3
        issue=sample_issue(material);issue['cover']['sprites']=[]
        issue['_meta']['editorial_review']={'coverage_note':'합성 테스트 자료','visual_note':'렌더 예정',
            'source_notes':{p['url']:{'finding':'합성 테스트 근거'} for p in material['official_posts']+material['community_posts']}}
        with tempfile.TemporaryDirectory() as tmp,patch.object(gen,'OUT_DIR',Path(tmp)),patch.object(gen,'_resolve_issue_no',return_value=4):
            root=Path(tmp)
            (root/'material-2026-07-20.json').write_text(json.dumps(material))
            input_path=root/'draft.json';input_path.write_text(json.dumps(issue))
            runner=CliRunner()
            for command in [ ['import-issue','--file',str(input_path)], ['render'] ]:
                result=runner.invoke(gen.cli,command+['--week-start','2026-07-20'])
                self.assertEqual(result.exit_code,0,result.output+str(result.exception))
            result=runner.invoke(gen.cli,['audit','--week-start','2026-07-20'])
            self.assertNotEqual(result.exit_code,0)
            for command in [['review-images','--note','합성 테스트 이미지 검수 기록'],['audit'],['publish','--dry-run']]:
                result=runner.invoke(gen.cli,command+['--week-start','2026-07-20'])
                self.assertEqual(result.exit_code,0,result.output+str(result.exception))
            # Re-render invalidates the review even if the article has not changed.
            runner.invoke(gen.cli,['render','--week-start','2026-07-20'])
            self.assertNotEqual(runner.invoke(gen.cli,['publish','--dry-run','--week-start','2026-07-20']).exit_code,0)

    def test_panel_text_wraps_at_spaces(self):
        from PIL import ImageDraw
        from scripts.weekly_news_render import _wrap_lines, _font
        draw=ImageDraw.Draw(Image.new('RGB',(10,10)))
        font=_font(24,True)
        width=draw.textlength('13레벨 이상 캐릭',font=font)
        self.assertEqual(_wrap_lines(draw,'13레벨 이상 캐릭터',font,width),['13레벨 이상','캐릭터'])
        # 띄어쓰기 없는 긴 단어는 글자 단위로라도 자른다
        long_word=_wrap_lines(draw,'가'*40,font,width)
        self.assertGreater(len(long_word),1)
        self.assertEqual(''.join(long_word),'가'*40)

    def test_sprite_pool_matches_korean_names_not_english_or_placeholder(self):
        # 23호 사고: 영문 name 컬럼과 한글 본문을 비교해 몹이 하나도 안 잡히고 '???' NPC만 걸렸다
        c=sqlite3.connect(':memory:')
        for table in ('mobs','npcs','items'):
            c.execute(f'CREATE TABLE {table} (id INTEGER PRIMARY KEY, name TEXT, icon_url TEXT)')
        c.executemany('INSERT INTO mobs VALUES (?,?,?)',[(4230112,'Master Robo','u'),(9400263,'Bergamot','u'),(100100,'Snail','')])
        c.executemany('INSERT INTO npcs VALUES (?,?,?)',[(1204004,'???','u'),(9201000,'Myo Myo','u')])
        names={'mob':{4230112:'마스터 로보',9400263:'베르가모트',100100:'달팽이'},'npc':{1204004:'???',9201000:'보따리상인 묘묘'},'item':{}}
        posts=[{'title':'마스터 로보랑 베르가모트 잡고 달팽이 구경 ???','excerpt':'보따리상인 묘묘 가격'}]
        pool=relevant_sprites(c,posts,names_by_kind=names)
        self.assertEqual({(r['type'],r['id']) for r in pool},{('mob',4230112),('npc',9201000)})
        self.assertEqual(pool[0]['name'],'마스터 로보')
        c.close()
