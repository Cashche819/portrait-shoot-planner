from pathlib import Path
from tempfile import TemporaryDirectory
import json,sys,unittest
from playwright.sync_api import sync_playwright, Error
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'portrait-shoot-planner/scripts'))
import social_search as m
m.BrowserError=Error
note="a1234567890abcdef1234567"
article="https://mp.weixin.qq.com/s/TEST_123"
class Test(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.p=sync_playwright().start()
  cls.b=cls.p.chromium.launch(channel="chrome",headless=True)
 @classmethod
 def tearDownClass(cls):
  cls.b.close()
  cls.p.stop()
 def setUp(self):
  # Offline fixtures intercept every request. Only the parser is under test.
  from unittest import mock
  guard=mock.patch.object(m,"require_wechat")
  guard.start()
  self.addCleanup(guard.stop)
 def fixture(self,site,html,detail=''):
  ctx=self.b.new_context()
  item=dict(search_url=m.search_url(site,'海滨公园 & 栏杆'),site=site,query='【测试】 <script> [岸]',results=[])
  def route(r):
   r.fulfill(status=200,content_type='text/html; charset=utf-8',body=html if r.request.url==item['search_url'] else detail)
  ctx.route('**/*',route)
  try:
   m.search(ctx,site,item,5,3 if detail else 0)
   return item
  finally:
   ctx.close()
 def test_xhs(self):
  card=f'<section><a class="cover" href="/search_result/{note}?xsec_token=FAKE">封面</a><div class="title">傍晚</div><a class="author"><span class="name">测试作者</span></a></section>'
  res=self.fixture("xhs",card*2,'<div id="noteContainer">图组<div class="swiper-slide"><img src="https://example.org/a.jpg"></div></div>')
  self.assertEqual(res['status'],'OK')
  self.assertEqual(len(res['results']),1)
  self.assertNotIn('FAKE',str(res))
  self.assertEqual(res['results'][0]['author'],'测试作者')
  self.assertEqual(res['results'][0]['detail']['image_elements'],1)
 def test_wx(self):
  res=self.fixture("wechat",f'<div class="search_list_item"><a href="{article}?token=FAKE"><span class="article__title-text">倚栏</span><span class="source__title">测试作者</span><span class="source__text date">昨日</span></a></div>','<div id="js_content">文字<img data-src="https://example.org/a.jpg"><img data-src="https://example.org/b.jpg"></div>')
  self.assertEqual(res['results'][0]['url'],article)
  self.assertEqual(res['results'][0]['detail']['image_elements'],2)
  with TemporaryDirectory() as d:
   p=Path(d)
   m.save(p,[res])
   self.assertNotIn('FAKE',next(p.glob('*.json')).read_text())
   self.assertNotIn('<script>',next(p.glob('*.md')).read_text())
   self.assertEqual(json.loads(next(p.glob('*.json')).read_text())['searches'][0]['results'][0]['date_text'],'昨日')
 def test_popup(self):
  res=self.fixture('wechat',f"""<div class="search_list_item" onclick="window.open('{article}?token=FAKE')"><div class="article__title-text">公园</div></div>""")
  self.assertEqual(res['results'][0]['url'],article)
 def test_gate(self):
  for text,expected in [('请先登录','LOGIN_REQUIRED'),('环境异常','VERIFICATION_REQUIRED'),('访问频繁','RATE_LIMITED'),('暂无搜索结果','NO_RESULTS')]:
   self.assertEqual(self.fixture('wechat',text)['status'],expected)
  self.assertEqual(m.state('加载中...',0),'LOADING_TIMEOUT')
  self.assertEqual(m.state('仅有页头',0),'PAGE_UNRECOGNIZED')
  self.assertEqual(m.state('',0,403),'HTTP_ERROR')
 def test_restriction(self):
  self.assertEqual(m.state('',0,461),'NETWORK_RESTRICTED')
  self.assertEqual(self.fixture('xhs','安全限制 当前网络存在风险，请切换可靠网络后重试 300012')['status'],'NETWORK_RESTRICTED')
 def test_isolation(self):
  from types import SimpleNamespace
  from unittest.mock import patch
  args=SimpleNamespace(query=["场景","场景","转身"],limit=2,inspect=0,headless=True)
  def launch(p,site,headless):
   ctx=self.b.new_context()
   def route(r):
    if site=="xhs":
     html="安全限制 当前网络存在风险"
    elif "weread.qq.com" in r.request.url:
     html="<div>我的书架</div>"
    else:
     html=f'<div class="search_list_item"><a href="{article}"><span class="article__title-text">样例</span></a></div>'
    r.fulfill(status=200,content_type='text/html; charset=utf-8',body=html)
   ctx.route('**/*',route)
   ctx.new_page()
   return ctx
  with patch.object(m,"launch",launch):
   records=m.run(self.p,args,["xhs","wechat"])
  self.assertEqual([r["status"] for r in records],["NETWORK_RESTRICTED","SKIPPED","OK","OK"])
 def test_validation(self):
  for bad in [article.replace('.com/','.com.evil/'),'javascript:alert(1)','https://weixin.sogou.com/link','https://mp.weixin.qq.com/s?token=FAKE']:
   self.assertFalse(m.source_url('wechat',bad))
  self.assertEqual(m.source_url("wechat","https://mp.weixin.qq.com/s?__biz=xx&mid=1&idx=2&sn=yyy&pass_ticket=FAKE"),"https://mp.weixin.qq.com/s?__biz=xx&mid=1&idx=2&sn=yyy")
  self.assertFalse(m.source_url('xhs','https://example.org/explore/'+note))
  self.assertIn('%26',m.search_url("wechat","海 & 风"))
if __name__=='__main__':unittest.main(verbosity=2)
