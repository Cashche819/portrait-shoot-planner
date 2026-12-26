"""Synthetic client briefs. No real photographs or customer details."""
from pathlib import Path
import unittest
from test_compact import project
from editions import client
from wording import review


def photo(role, i=0):
    item=dict(role=role,file=f'{role}{i}.jpg',local=True,share_ok=True,allow_embed=True,
              license='允许本次展示',rights='owned',caption='示例',credit='创作者',private='不可见')
    if role=='portfolio':item.update(portfolio_ok=True)
    elif role in ('flatlay','garment'):item.update(clothing_only=True)
    else:item.update(subject_ok=True)
    return item


def example(final=False):
    d=project(final)
    d['share']=dict(title='湖边写真',meeting=d['share']['meeting'],place='公园',
        direction='沿湖拍一组散步照',warmup='先拍两张一起看',shoot='我会示范',choice='按你的习惯调整',
        outfit='棉衬衫和直筒裤',wardrobe=dict(environment='石阶适合平底鞋',weather='天凉加外套',
        person='你喜欢骑车，裤脚选收口的',color='红墙前选浅灰'),fitting='试着坐下',styling='低马尾',
        bring='带水',schedule=[['下午','湖边试拍']],confirm='路上联系',backup='大雨改期',consent='公开前先问你',
        photos=[photo('prep'),photo('flatlay'),photo('shoot'),photo('cover')]+[photo('portfolio',i) for i in range(5)])
    return d


def guest(d):
    return client(d,Path('.'),False)


class Guest(unittest.TestCase):
    def test_order_and_isolation(self):
        d=example()
        g=guest(d)
        self.assertEqual([p['kind'] for p in g['pages']],['clientCover','guidance','portfolio','wardrobe','preparation','itinerary'])
        self.assertEqual([[t['file'] for t in p['photos']] for p in g['pages']],
                         [['cover0.jpg'],['shoot0.jpg'],[f'portfolio{i}.jpg' for i in range(5)],['flatlay0.jpg'],['prep0.jpg'],[]])
        self.assertEqual(g['pages'][2]['items'],[])
        self.assertNotIn('不可见',str(g))
        for text in d['share']['wardrobe'].values():self.assertIn(text,str(g['pages'][3]['items']))
        self.assertIn('拟集合',str(g['pages'][-1]))
        self.assertNotIn('拟集合',str(guest(example(True))['pages'][-1]))
        self.assertFalse(g['summary']['warnings'])
    def test_text_only_still_delivers(self):
        d=example()
        d['share']['photos']=[]
        g=guest(d)
        self.assertEqual(g['summary']['slides'],5)
        self.assertEqual(g['summary']['pictures'],0)
        self.assertTrue(g['summary']['warnings'])
        self.assertEqual(g['pages'][2]['kind'],'wardrobe')
        d['share']['photos']=[photo('garment')]
        self.assertEqual(guest(d)['pages'][2]['photos'][0]['file'],'garment0.jpg')
    def test_reject_role_swap_and_missing_clearance(self):
        for idx,patch in [(0,dict(subject_ok=False)),(1,dict(clothing_only=False)),(2,dict(share_ok=False)),
                          (3,dict(file='../photo.jpg')),(4,dict(role='flatlay',clothing_only=True)),
                          (4,dict(portfolio_ok=False)),(4,dict(role='cover',subject_ok=True)),
                          (4,dict(rights='reference_only')),(1,dict(role='garment',url='https://example.org'))]:
            d=example()
            d['share']['photos'][idx].update(patch)
            with self.subTest(patch=patch),self.assertRaises(ValueError):guest(d)
        d=example()
        d['share']['photos'].append(photo('portfolio',5))
        with self.assertRaises(ValueError):guest(d)
    def test_four_factors_and_uncertain_weather(self):
        for k in ('person','environment','weather','color'):
            d=example()
            del d['share']['wardrobe'][k]
            with self.subTest(k=k),self.assertRaisesRegex(ValueError,k):guest(d)
        d=example()
        d['weather_pending']=True
        d['share']['wardrobe']['weather']='明天复核，预计 18℃'
        with self.assertRaises(ValueError):guest(d)
        d['share']['wardrobe']['weather']='拍摄前一天复核，降温加外套'
        guest(d)
        d['share']['wardrobe']['person']='根据体重挑选'
        with self.assertRaises(ValueError):guest(d)
    def test_stage_and_tone(self):
        d=example(True)
        d['share']['schedule'][0][1]='暂定入口'
        with self.assertRaises(ValueError):guest(d)
        d=example()
        d['share']['direction']='只属于你的心动约会'
        self.assertTrue(any(r['page']==1 for r in review(guest(d)['pages'],{})))
