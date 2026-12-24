"""Shared shortlist, merged field pages and revision guards. Synthetic data only."""
from pathlib import Path
import unittest
from test_editions import sample, visited, compile_plan
from editions import client

def project(final=False):
    d=visited() if final else sample()
    stations={}
    for s in d['sections']:
        stations[s['keys'][0]]=dict(checks={t['name']:'试拍'+t['name'] for t in s['targets']},
                                     forecast='晴，微风',action='试一下树荫下侧光')
    d['digest']=dict(meeting=d['share']['meeting'],transfer='预留十分钟',weather='晴',fallback='风大到树后',
                     style=[['试拍','坐姿']]*4,check=[['背包','电池']]*6,stations=stations)
    refs=[]
    for i,s in enumerate(d['sections']):
        for r in s['rows']:
            for j,a in enumerate(r['refs']):
                t=dict(a,file=f'pose{len(refs)}.jpg')
                r['refs'][j]=t
                refs.append(dict(t,share_ok=True,caption='参考'))
    d['share'].update(source='references',reference_request='本次另用已授权参考图',photos=refs[:16],stories=[dict(title='树下',tip='看我',count=n)for n in (3,3,2,3)])
    return d

def pair(d):
    pro=compile_plan(d)
    return pro,client(d,Path('.'),False,pro['pages'])

class Compact(unittest.TestCase):
    def test_shortlist_and_digest(self):
        d=project()
        pro,guest=pair(d)
        self.assertEqual([len(p['photos']) for p in guest['pages']],[2,3,3,2,3,2,1])
        self.assertEqual([x['file']for p in guest['pages']for x in p['photos']],
                         [x['file']for x in d['share']['photos']])
        for private in ('proof','reviewed','posture','origin','forecast','试拍墙'):
            self.assertNotIn(private,str(guest))
        self.assertEqual([p['kind']for p in pro['pages'][-4:]],['visit','style','weather','check'])
        self.assertEqual(pro['summary']['appendix_pages'],4)
        self.assertIn('核对路线',str(pro['pages'][-1]['notes']))
        self.assertIn('试拍墙',str(pro['pages'][-4]['items']))
        del d['digest']
        self.assertEqual(pro['pages'][:-4],compile_plan(d)['pages'][:len(pro['pages'])-4])
    def test_guest_opening_and_legacy(self):
        d=project()
        pro,g=pair(d)
        first,last=g['pages'][0],g['pages'][-1]
        self.assertEqual(first['kind'],'welcome')
        self.assertIn('风格参考',str(first))
        self.assertIn(d['share']['warmup'],str(first))
        self.assertNotIn(d['share']['meeting'],str(first))
        self.assertIn(d['share']['route'],str(last))
        del d['share']['source'],d['share']['reference_request']
        old=client(d,Path('.'),False,pro['pages'],readback=True)
        self.assertEqual(old['pages'][0]['kind'],'start')
    def test_refuse_wrong_photo(self):
        for update in [dict(file='test.png'),dict(file='pose1.jpg'),dict(url='https://example.org/other'),
                       dict(share_ok=False),dict(rights='reference_only'),dict(license='不同授权')]:
            d=project()
            d['share']['photos'][0].update(update)
            with self.assertRaises(ValueError):pair(d)
        d=project()
        d['share']['stories'][1]['tip']='内部记录'
        with self.assertRaisesRegex(ValueError,'私人'):pair(d)
    def test_change_and_shortfall(self):
        d=project(True)
        self.assertIn('改走小路',str(pair(d)[0]['pages'][-4]['notes']))
        d['digest']['meeting']='另一入口'
        with self.assertRaisesRegex(ValueError,'集合点'):pair(d)
        d=project()
        d['digest']['stations']['0']['checks'].pop('墙')
        with self.assertRaisesRegex(ValueError,'有效元素'):pair(d)
        d=project()
        d['share']['stories']=d['share']['stories'][:1]
        d['share']['photos']=d['share']['photos'][:8]
        with self.assertRaisesRegex(ValueError,'shortfall'):pair(d)
        d['share']['shortfall']='其他场景补搜后未获许可'
        self.assertTrue(pair(d)[1]['summary']['warnings'])
    def test_more_than_three_stations(self):
        from compact import appendix
        d=project()
        from copy import deepcopy
        s=deepcopy(d['sections'][0])
        s['keys']=['3']
        d['sections'].append(s)
        d['loc'].append(dict(d['loc'][0],id='3'))
        d['digest']['stations']['3']=d['digest']['stations']['0']
        sites=[dict(photos=[{}],title='实景') for _ in range(4)]
        for p in sites:p['photos']=[d['extra'][0]]
        result=appendix(d,sites,[],dict(stations=[dict(points=[])]*4))
        self.assertEqual([p['kind']for p in result],['visit','visit','style','weather','weather','check'])
