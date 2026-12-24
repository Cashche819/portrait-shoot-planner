"""Guest proposals must not silently inherit the photographer's reference pool."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from test_compact import project, pair
from editions import client
from wording import review

def gallery(n=16):
    d=project()
    s=d['share']
    s.pop('source')
    s.pop('reference_request')
    s['direction']='我想拍你回头时，笑意还没散的那一秒。'
    s['warmup']='先一起走一小段，拍了几张我们就一起看。'
    s['photos']=[dict(file=f'own/{i}.jpg',rights='owned',local=True,portfolio_ok=True,
                   share_ok=True,allow_embed=True,caption='树下的光',license='获准展示',credit='摄影师本人',
                   private='不能分享的原始记录',framing=['远景','全景','近景','特写'][i%4]) for i in range(n)]
    if n<7:s['stories']=[]
    if n==6:s['stories']=[dict(title='走到树下',tip='我们在那里坐一会儿。',count=2)]
    return d

class Portfolio(unittest.TestCase):
    def test_independent(self):
        pro,g=pair(gallery())
        self.assertEqual(g['summary']['source'],'portfolio')
        self.assertEqual([len(p['photos'])for p in g['pages']],[2,3,3,2,3,2,1])
        self.assertNotIn('own/',str(pro))
        self.assertNotIn('不能分享的原始记录',str(g))
        self.assertIn('我的往期作品',str(g['pages'][0]))
        self.assertIn('笑意',str(g['pages'][0]))
        self.assertNotIn('广场东门',str(g['pages'][:-1]))
        self.assertIn('广场东门',str(g['pages'][-1]))
    def test_no_automatic_web_or_unapproved_work(self):
        d=project()
        d['share'].pop('source')
        with self.assertRaisesRegex(ValueError,'往期作品'):pair(d)
        d=project()
        d['share'].pop('reference_request')
        with self.assertRaisesRegex(ValueError,'明确指定'):pair(d)
        for bad in (dict(share_ok=False),dict(allow_embed=False),dict(portfolio_ok=False),
                    dict(rights='licensed'),dict(url='https://example.org/x'),dict(file='own/1.jpg')):
            d=gallery()
            d['share']['photos'][0].update(bad)
            with self.assertRaises(ValueError):pair(d)
    def test_short_galleries(self):
        for n in range(1,7):
            g=pair(gallery(n))[1]
            self.assertEqual(sum(len(p['photos'])for p in g['pages']),n)
            self.assertTrue(g['summary']['warnings'])
            self.assertEqual(g['pages'][0]['kind'],'welcome')
        d=gallery(0)
        with self.assertRaisesRegex(ValueError,'往期作品'):pair(d)
    def test_duplicate_pixels(self):
        from PIL import Image
        with TemporaryDirectory() as folder:
            root=Path(folder)
            (root/'own').mkdir()
            for i in range(2):Image.new('RGB',(720,960),'white').save(root/f'own/{i}.jpg')
            with self.assertRaisesRegex(ValueError,'重复'):client(gallery(2),root)
    def test_invitation_not_instructions(self):
        d=gallery()
        d['share']['stories'][0]['tip']='届时请务必配合摄影师，先低头再抬头。'
        pages=pair(d)[1]['pages']
        self.assertTrue(any(x['page']==2 for x in review(pages,{})))
        self.assertFalse(review([pages[0]],{}))
