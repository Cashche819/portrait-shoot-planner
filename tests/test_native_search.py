"""No external navigation. Test DOM, full page redirects and native source accounting."""
import unittest,sys,json
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'portrait-shoot-planner/scripts'))
import social_search as m
from workflow import source_mix

class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine=sync_playwright().start()
        cls.chrome=cls.engine.chromium.launch(channel="chrome",headless=True)
    @classmethod
    def tearDownClass(cls):
        cls.chrome.close()
        cls.engine.stop()
    def setUp(self):
        # Offline fixtures intercept every request. Only the parser is under test.
        from unittest import mock
        guard=mock.patch.object(m,"require_wechat")
        guard.start()
        self.addCleanup(guard.stop)
        self.context=self.chrome.new_context()
        self.context.new_page()
        self.addCleanup(self.context.close)
        self.visits=[]
    def trial(self,site,html,query=None,body=None):
        article='<div id="js_content"><p>正文</p><img src="https://example.org/a.svg"><img src="https://example.org/b.svg"><img src="https://example.org/a.svg"></div>'
        def handle(route):
            url=route.request.url
            if url.endswith('.svg'):
                route.fulfill(content_type="image/svg+xml",body='<svg xmlns="http://www.w3.org/2000/svg" width="640" height="800"></svg>')
                return
            if url.startswith("https://weread.qq.com/"):out='<p>我的书架</p>'
            elif 'userclientjump?' in url or 'search_result?keyword=' in url:out=html
            else:
                self.visits.append(url)
                out=body or article
            route.fulfill(content_type="text/html; charset=utf-8",body=out)
        self.context.route('**/*',handle)
        args=SimpleNamespace(query=query or ['街拍'],headless=True,limit=1,inspect=1)
        records=m.run(self.engine,args,[site],active=self.context)
        self.assertFalse(self.context.pages[0].is_closed())
        return records
    def test_popup_and_same_session(self):
        rows=self.trial('wechat','''<div class="search_list_item" onclick="window.open('https://mp.weixin.qq.com/s/Photo?token=SECRET')"><div class="article__title-text">街拍</div></div>''')
        self.assertEqual(len(self.visits),1)
        self.assertEqual(rows[0]['results'][0]['detail']['loaded_large'],2)
        self.assertEqual(m.metrics(rows+rows)['wechat']['multi_image_pages'],1)
        with TemporaryDirectory() as d:
            path=m.save(Path(d),rows)
            for f in path.parent.iterdir():self.assertNotIn('SECRET',f.read_text())
    def test_same_tab(self):
        rows=self.trial('wechat','''<div class="search_list_item" onclick="location.href='https://mp.weixin.qq.com/s/Photo'"><div class="article__title-text">街拍</div></div>''')
        self.assertEqual(m.metrics(rows)['wechat']['opened'],1)
        self.assertEqual(len(self.visits),1)
    def test_search_cover(self):
        k='b'*24
        rows=self.trial('xhs',f'''<section><a href="/explore/{k}">其他链接</a>
            <a class="cover" href="/search_result/{k}?xsec_token=SECRET"><span>回头</span></a>
            <a href="/user/profile/test">示例作者</a></section>''',['街拍','回眸'],
            '<div id="noteContainer"><div class="swiper-slide"><img src="https://example.org/a.svg"><img src="https://example.org/b.svg"></div></div>')
        self.assertEqual(len(self.visits),1)
        self.assertIn('xsec_token=',self.visits[0])
        self.assertNotIn('SECRET',json.dumps(rows))
        self.assertEqual(m.metrics(rows)['xhs']['multi_image_pages'],1)
        self.assertEqual(rows[0]['results'][0]['title'],'回头')
        self.assertEqual(rows[0]['results'][0]['author'],'示例作者')
    def test_stale_image_and_redirect(self):
        rows=self.trial('wechat','<div class="search_list_item"><a class="article__title-text" href="https://mp.weixin.qq.com/s/Photo">测试</a></div>',
            body='<div id="js_content">文本<img data-src="https://example.org/missing.jpg"></div>')
        self.assertEqual(rows[0]['results'][0]['detail']['loaded_large'],0)
    def test_detail_gate(self):
        rows=self.trial('wechat','<div class="search_list_item"><a class="article__title-text" href="https://mp.weixin.qq.com/s/Photo">街拍</a></div>',
            ['广场','公园'],body='请完成验证')
        self.assertEqual([x['status'] for x in rows],['VERIFICATION_REQUIRED','SKIPPED'])
    def test_source_policy(self):
        p={'summary':dict(domains={'k.sina.com.cn':65,'www.xiaohongshu.com':2,'mp.weixin.qq.com':3,'sina.com.cn.example.com':7},warnings=[])}
        self.assertTrue(source_mix(p))
        self.assertEqual(p['summary']['reference_hosts'],dict(sina=65,xhs=2,wechat=3))
        self.assertFalse(source_mix(p,True))
        self.assertFalse(source_mix({'summary':dict(domains={'k.sina.com.cn':1,'mp.weixin.qq.com':9},warnings=[])}))
    def test_login_uses_open_context(self):
        from unittest.mock import patch
        ctx=self.context
        seen=[]
        def route(r):
            text='<div>我的书架</div>' if r.request.url==m.HOME["wechat"] else '<div class="search_list_item"><a class="article__title-text" href="https://mp.weixin.qq.com/s/ABC">公园</a></div>'
            r.fulfill(content_type="text/html; charset=utf-8",body=text)
        ctx.route("**/*",route)
        def verify(site,active):
            self.assertIs(active,ctx)
            args=SimpleNamespace(query=['公园'],headless=False,limit=1,inspect=0)
            seen.extend(m.run(self.engine,args,[site],active=active))
        with patch.object(m,'launch',return_value=ctx) as launch:
            self.assertEqual(m.login(self.engine,['wechat'],10,verify),0)
            self.assertEqual(launch.call_count,1)
        self.assertEqual(m.metrics(seen)['wechat']['links'],1)

    def test_cdn_variant_and_hidden_images(self):
        rows=self.trial('wechat','<div class="search_list_item"><a class="article__title-text" href="https://mp.weixin.qq.com/s/Photo">街拍</a></div>',
            body='''<div id="js_content">正文
            <img data-src="https://example.org/source" src="https://example.org/a.svg">
            <img data-src="https://example.org/source" src="https://example.org/a.svg">
            <img data-src="https://example.org/source2" src="https://example.org/b.svg">
            <img style="display:none" src="https://example.org/c.svg"></div>''')
        self.assertEqual(rows[0]['results'][0]['detail']['loaded_large'],2)

    def test_login_without_sidebar(self):
        from unittest.mock import patch
        ctx=self.context
        def route(r):
            r.fulfill(content_type='text/html; charset=utf-8',
                body="""<button onclick="setTimeout(()=>this.remove(),700)">登录</button>""")
        ctx.route("**/*",route)
        seen=[]
        with patch.object(m,'launch',return_value=ctx):
            self.assertEqual(m.login(self.engine,['xhs'],10,lambda site,active:seen.append(site)),0)
        self.assertEqual(seen,['xhs'])
