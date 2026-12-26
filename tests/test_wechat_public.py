"""Offline behavioral checks. No network requests or real signed URLs."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import io,sys,unittest,json
from urllib.error import HTTPError
from email.message import Message
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'portrait-shoot-planner/scripts'))
import public_photos as m
import wechat_public as w

POST='https://mp.weixin.qq.com/s/abcdefghijABCDEFGHIJ'
LINK='http://mp.weixin.qq.com/s?src=11&timestamp=1234567890&ver=1&signature=EXAMPLE_LINK_12345&new=1'
PIC='https://mmbiz.qpic.cn/mmbiz_jpg/abc/0?wx_fmt=jpeg'
META='<meta property="og:url" content="'+POST+'">'
DATA="""window.item_show_type = '8' * 1;
window.picture_page_info_list = [
{ share_cover:{cdn_url:'IGNORE'},cdn_url:'%s',height:'1200'*1, watermark_info:{cdn_url:'DROP'} },
{ cdn_url: '%s', text:'abc[]{}' } ];
window.picture_page_info_list = (list.slice(0,20));""" % (PIC, PIC.replace('abc','xyz'))


def card(i=123456,title='公园长椅侧坐'):
    return f"""<article class="result-card">
    <a data-log='{{"linkid":"source"}}'>花园摄影<span>http://mp.weixin.qq.com</span>今天</a>
    <a href="{LINK.replace('&','&amp;')}" data-log='{{"linkid":"title"}}'><em>{title}</em></a>
    <a data-log='{{"linkid":"summary"}}'>坐姿示范</a>
    <a data-log='{{"linkid":"cover","docid":"{i}"}}'></a></article>"""


def jpeg(color,dimensions=(1080,1440)):
    buf=io.BytesIO()
    Image.new('RGB',dimensions,color).save(buf,'JPEG')
    return buf.getvalue()


class Wechat(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.out=Path(tmp.name)
        self.addCleanup(tmp.cleanup)

    def test_search_no_magic_title_no_secret(self):
        with patch.object(m,'fetch',return_value=card()*2) as f:
            r=m.collect('wechat','公园长椅',self.out,20,index_only=True)
            f.assert_called_once_with(w.SEARCH+w.quote('公园长椅'))
        self.assertEqual((r['indexed_links'],r['status'],r['complete_groups']),(1,'INDEX_ONLY',0))
        self.assertEqual(r['candidates'][0]['account'],'花园摄影')
        self.assertNotIn('signature',json.dumps(r))

    def test_public_redirect_stops_chain(self):
        page=card()+card(123457,'长椅托腮')
        with patch.object(m,'fetch',side_effect=[page,m.StopSource('VERIFICATION_REQUIRED')]) as f:
            r=m.collect('wechat','长椅',self.out,20)
            self.assertEqual(f.call_count,2)
        self.assertEqual(r['inspected_pages'],1)
        self.assertEqual(r['stopped_at'],'post')
        self.assertEqual(r['status'],'VERIFICATION_REQUIRED')
        self.assertNotIn('EXAMPLE_LINK',str(r))

    def test_detect_challenge(self):
        headers=Message()
        headers['location']='https://mp.weixin.qq.com/mp/wappoc_appmsgcaptcha?test'
        with patch.object(m,'build_opener') as op:
            op.return_value.open.side_effect=HTTPError(POST,302,'',headers,None)
            with self.assertRaisesRegex(m.StopSource,'VERIFICATION_REQUIRED'):
                m.fetch(POST)
            op.return_value.open.assert_called_once()

    def test_allowlisted_public_links_only(self):
        self.assertEqual(w.result_url(LINK),LINK.replace('http:','https:'))
        for value in (LINK.replace('.com','.com.evil.test'),LINK.replace('/s?','/other?'),
                      LINK+'&extra=secret',LINK+'#x',LINK+'&src=5',LINK.replace('http:','file:')):
            self.assertIsNone(w.result_url(value))

    def test_album_ignores_nested_thumbnails(self):
        assets=m.wx_page(META+DATA,LINK,'公园长椅')
        self.assertEqual(assets['post'],POST)
        self.assertEqual(assets['images'],[PIC,PIC.replace('abc','xyz')])
        self.assertNotIn('signature',str(assets))

    def test_ambiguous_incomplete_or_wrong_type(self):
        for raw in (DATA.replace("'8'","'0'"),DATA+DATA,DATA.replace("'8'","'11'"),
                    DATA.split(';')[1],DATA.split('];')[0],DATA.replace('cdn_url:', 'cover_url:')):
            self.assertIsNone(w.gallery(raw))
        self.assertIsNone(m.wx_page(DATA,LINK,'无永久链接'))

    def test_complete_hd_vs_partial(self):
        for cap,dim,expect,hd in [(1,1080,0,0),(2,1080,1,1),(2,720,1,0)]:
            with TemporaryDirectory() as tmp,patch.object(m,'fetch',side_effect=[
                  card(),META+DATA,jpeg('blue'),jpeg('red',(dim,1440))]) as f:
                r=m.collect('wechat','长椅',Path(tmp),cap)
                self.assertEqual((r['complete_groups'],r['hd_complete_groups']),(expect,hd))
                self.assertEqual(f.call_count,cap+2)
