"""Check the full field-book threshold independently from per-location coverage."""
import copy, unittest
from test_directing import example, compile_plan
from boards import enforce, batches, preparation
from elements import queries

def complete(n=100):
    d,rows=example()
    d['preparation']={k:['核对路线','复查器材'] for k in ('early','two_days','eve','day')}
    d['before'].insert(0,dict(kind='venue',title='拍摄地点',items=[['入口','测试广场西门']]))
    for i in range(3):
        if i:
            key=str(i)
            s=copy.deepcopy(d['sections'][0])
            s.update(keys=[key],name='站'+key,time=f'{10+i}:00–{11+i}:00')
            d['sections'].append(s)
            d['sites'][key]=copy.deepcopy(d['sites']['0'])
            d['loc'].append(dict(d['loc'][0],id=key))
    for i,s in enumerate(d['sections']):
        rs=s['rows']
        total=33 if i<2 else n-66
        for j in range(10,(total+2)//3):
            r=copy.deepcopy(rs[j-10])
            r.update(name='加拍'+str(j),action=str(j))
            for k,t in enumerate(r['refs']):t['move']=f'{j}-{k}'
            rs.append(r)
        for r in rs[:3*len(rs)-total]:r['refs'].pop()
        for j,r in enumerate(rs):
            r['light']='光从左边来'
            r['name']='动作'+str(j)
            for k,t in enumerate(r['refs']):
                t['file']=f'{i}-{j}-{k}.png'
                t['use']=['editorial','xhs_site','local_client'][k]
                t['proof']='测试 '+t['use']
                if k==1:t['url']='https://www.xiaohongshu.com/explore/test'
    return d

class Book(unittest.TestCase):
    def test_limit(self):
        for n in (99,100,101):
            d=complete(n)
            summary=compile_plan(d)['summary']
            report=summary['book']
            self.assertEqual(report['count'],n)
            self.assertEqual(sum(summary['domains'].values()),n)
            if n<100:
                with self.assertRaisesRegex(ValueError,'还差 1 张'):enforce(d,report)
                d['draft']=True
                d['front'][0]='草案'
                with self.assertRaisesRegex(ValueError,'补搜'):enforce(d,report)
                d['book_retry']=['试搜']
                enforce(d,report)
                self.assertTrue(any(p.get('kind')=='limit' for p in compile_plan(d)['pages']))
            else:
                self.assertTrue(report['ready'])
                enforce(d,report)
    def test_source(self):
        d=complete()
        t=d['sections'][0]['rows'][0]['refs'][1]
        t.update(url='https://xiaohongshu.com.invalid/explore/test')
        with self.assertRaisesRegex(ValueError,'原笔记'):compile_plan(d)
        t.update(url='https://xiaohongshu.com/explore/test',proof='')
        with self.assertRaisesRegex(ValueError,'核对依据'):compile_plan(d)
        for s in d['sections']:
            for r in s['rows']:
                for t in r['refs']:t['use']='pose'
        self.assertEqual(len(compile_plan(d)['summary']['book']['gaps']),3)
    def test_placement(self):
        d=complete()
        plan=compile_plan(d)
        pages=plan['pages']
        self.assertEqual(sum(p['type']=='prep' for p in pages),1)
        for e,g in zip(pages[1]['entries'],pages[1]['guide']):
            self.assertEqual(pages[e[2]-1]['title'],e[1])
            for label in g.split('　'):
                name,page=label.split()
                self.assertTrue(pages[int(page)-1]['title'].startswith(name+'　'))
        boards=[p for p in pages if p['type']=='board']
        self.assertEqual(sum(len(p['photos'])-1 for p in boards),100)
        self.assertTrue(all(3<=len(p['photos'])<=11 for p in boards))
        self.assertFalse(any(p['type']=='pose' for p in pages))
        self.assertIn('测试 editorial',str(boards[0]['notes']))
        self.assertEqual([len(x) for x in batches(d['sections'][0]['rows'][:4])],[2,2])
    def test_privacy(self):
        d=complete()
        s=d['sections'][0]
        q=next(queries(d))
        self.assertTrue(all(q[k] for k in ('editorial','xhs_site','local_client')))
        del s['publicPlace']
        q=next(queries(d))
        self.assertIsNone(q['xhs_site'])
        self.assertIsNone(q['local_client'])
        del d['preparation']['day']
        with self.assertRaisesRegex(ValueError,'拍摄当天'):compile_plan(d)
    def test_skip_non_portraits_and_mirrors(self):
        from PIL import Image,ImageOps
        from plan import visual_key
        img=Image.frombytes('L',(17,16),bytes((i*31)%255 for i in range(17*16)))
        self.assertEqual(visual_key(img),visual_key(ImageOps.mirror(img)))
        self.assertNotEqual(visual_key(img),visual_key(ImageOps.flip(img)))
    def test_reject_lost_proof_or_light(self):
        d=complete()
        del d['sections'][0]['rows'][2]['light']
        with self.assertRaisesRegex(ValueError,'用光'):compile_plan(d)
        d=complete()
        d['sections'][0]['rows'][0]['reject']='不适合'
        res=compile_plan(d)['summary']['book']
        self.assertEqual(res['count'],97)
        self.assertFalse(res['ready'])
