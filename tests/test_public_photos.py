import io, json, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'portrait-shoot-planner/scripts'))
import public_photos as m

NOTE='https://www.xiaohongshu.com/discovery/item/'+'a'*24
WX='https://mp.weixin.qq.com/s/'+'b'*22
IMG='https://ci.xiaohongshu.com/abc?imageView2/2/w/1080/format/jpg'
CDN='https://mmbiz.qpic.cn/sz_mmbiz_jpg/abcdef/0?wx_fmt=jpeg'
FEED='https://raw.githubusercontent.com/org/name/main/records.json'
POST=dict(link=WX,item_show_type=8,title='长椅 侧坐',share_imageinfo=[
    dict(cdn_url=CDN,cover_url=CDN.replace('abcdef','cover')),
    dict(cdn_url=CDN.replace('abcdef','ghijkl'))])


def pic(color='blue',size=(700,1080)):
    b=io.BytesIO()
    Image.new('RGB',size,color).save(b,'JPEG')
    return b.getvalue()


class PublicPhotos(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.out=Path(d.name)

    def test_hosts_and_privacy(self):
        for bad in ('https://ci.xiaohongshu.com.attacker.com/x',
                    'https://ci.xiaohongshu.com@localhost/x', IMG+'&token=test',
                    'https://www.xiaohongshu.com/explore/'+24*'1', 'file:///etc/passwd'):
            self.assertIsNone(m.public_url(bad,'xhs'))
        for bad in ('https://localhost/test.json', FEED+'?x=private',
                    'https://raw.githubusercontent.com@localhost/a.json'):
            self.assertIsNone(m.public_url(bad,'feed'))
        for bad in ('用户@xx','/Users/example/pic','158cm','手机号 12345','13800000000','https://a'):
            self.assertRaises(ValueError,m.keywords,bad)
        self.assertEqual(m.public_url(NOTE+'?source=test','note'),NOTE)

    def test_no_redirects_or_retries(self):
        self.assertIsNone(m.NoRedirect().redirect_request(None, None))
        for code in (301,403,429,401):
            with patch.object(m,'build_opener') as op:
                op.return_value.open.side_effect=HTTPError('https://example.org',code,'fail',{},None)
                with self.assertRaisesRegex(m.StopSource,str(code)):
                    m.fetch('https://example.org')
                op.return_value.open.assert_called_once()
        with patch.object(m,'build_opener') as op:
            op.return_value.open.return_value.__enter__.return_value.read.return_value='当前环境异常'.encode()
            self.assertRaises(m.StopSource,m.fetch,'https://example.org')

    def test_xhs_origin_and_index(self):
        item=dict(title='长椅侧坐',link=NOTE,img=IMG.replace('https:','http:'),thumb='ignored')
        rows=[item,dict(item,img=CDN),dict(item,link=WX),dict(item,title='手机壁纸')]
        index='<script id="initData">'+json.dumps({'list':rows})+'</script>'
        with patch.object(m,'fetch',side_effect=[index,pic()]) as get:
            r=m.collect('xhs','长椅',self.out,5)
            self.assertEqual(get.call_count,2)
            self.assertTrue(get.call_args_list[0].args[0].startswith('https://image.so.com/'))
            self.assertEqual(get.call_args_list[1].args,(IMG,True))
        self.assertEqual((r['saved'],r['unique_links'],r['approved']),(1,1,0))
        self.assertFalse(r['groups'][0]['complete'])
        self.assertEqual(r['groups'][0]['frames'][0]['status'],'REVIEW')
        self.assertRaises(m.StopSource,m.xhs_index,'captcha','长椅')

    def test_wx_only_type8(self):
        feed=json.dumps({'publish_page':json.dumps([POST,dict(POST,item_show_type=0),
             dict(POST,link=NOTE),dict(POST,title='风景')])})
        found=m.wx_feed(feed,'长椅')
        self.assertEqual(len(found),1)
        self.assertEqual(found[0]['images'],[p['cdn_url'] for p in POST['share_imageinfo']])
        self.assertEqual(m.wx_feed(feed,'台阶'),[])
        self.assertIsNone(m.wx_page(json.dumps(dict(POST,item_show_type=0)),WX,'长椅'))
        self.assertIsNone(m.wx_page(json.dumps(POST)*2,WX,'长椅'))

    def test_wx_index_to_group(self):
        page='<h3><a href="'+WX+'">长椅 · 贴图</a></h3>'
        with patch.object(m,'fetch',side_effect=[page,json.dumps(POST),pic(),pic('red')]):
            r=m.collect('wechat','长椅',self.out,9)
        self.assertTrue(r['groups'][0]['complete'])
        self.assertEqual(r['saved'],2)
        self.assertEqual(len(list(self.out.glob('*.jpeg'))),2)

    def test_partial_duplicate_and_stop(self):
        for last,why in [(pic(),'DUPLICATE_IMAGE'),(pic(size=(300,500)),'TOO_SMALL'),
                         (m.StopSource('HTTP_429'),'HTTP_429'),(b'not an image','INVALID_IMAGE')]:
            with tempfile.TemporaryDirectory() as td, patch.object(m,'fetch',side_effect=[json.dumps(POST),pic(),last]) as get:
                r=m.collect('wechat','长椅',Path(td),9,FEED)
                self.assertFalse(r['groups'][0]['complete'])
                self.assertEqual(r['saved'],1)
                self.assertEqual(r['groups'][0]['frames'][1]['status'],why)
                self.assertEqual(get.call_count,3)
                if why=='HTTP_429':
                    self.assertEqual(r['status'],why)
        with patch.object(m,'fetch',side_effect=[json.dumps(POST),pic()]):
            r=m.collect('wechat','长椅',self.out,1,FEED)
        self.assertFalse(r['groups'][0]['complete'])

    def test_no_matches(self):
        with patch.object(m,'fetch',return_value='抱歉，未找到相关搜索结果') as get:
            r=m.collect('wechat','长椅',self.out,9)
            self.assertEqual(r['status'],'NO_VERIFIED_MATCH')
            get.assert_called_once()

    def test_index_challenge_stops_both(self):
        args=['cmd','-q','楼梯拍照','--out',str(self.out/'run')]
        with patch.object(sys,'argv',args),patch.object(m,'fetch',side_effect=m.StopSource('VERIFICATION_REQUIRED')) as get:
            self.assertEqual(m.main(),2)
            get.assert_called_once()
        self.assertEqual(json.loads((self.out/'run/wechat.json').read_text())['status'],'SKIPPED_INDEX_STOP')

    def test_anchor_rank(self):
        row=dict(title='拍照姿势 人像 写真',img=IMG,link=NOTE)
        page='<script id="initData">'+json.dumps({'list':[row,dict(row,title='楼梯坐姿')]})+'</script>'
        self.assertEqual(m.xhs_index(page,'台阶 拍照姿势')[0]['title'],'楼梯坐姿')

    def test_single_post_kept_apart(self):
        with patch.object(m,'fetch',side_effect=[json.dumps(POST),pic(),pic('red')]) as get:
            r=m.collect('wechat',None,self.out,9,post_url=WX)
            self.assertEqual(get.call_args_list[0].args,(WX,))
            self.assertEqual(r['complete_groups'],1)
            self.assertEqual(r['mode'],'known_public_post')
            self.assertIsNone(r['query'])
