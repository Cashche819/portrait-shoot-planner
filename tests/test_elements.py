"""Element-first planning, diversity checks, and matching page counts."""
import copy,unittest
from test_directing import example,compile_plan
from elements import queries

class Elements(unittest.TestCase):
    def test_queries_and_exclusions(self):
        d,rows=example()
        d['brief']['model']='test-private-subject'
        s=d['sections'][0]
        s['targets'].append(dict(name='栈桥',status='排除',fallback='无法核实，改拍步道'))
        words=list(queries(d))
        self.assertEqual(len(words),2)
        self.assertNotIn('test-private-subject',str(words))
        self.assertIn('台阶 抱膝坐 斜俯拍',words[1]['combined'])
        rows[1]['element']='栈桥'
        with self.assertRaisesRegex(ValueError,'未列入'):compile_plan(d)
    def test_invented_element_and_missing_proof(self):
        for patch in [dict(status='未知'),dict(groundIndex=-1),dict(groundIndex=1),dict(feature=''),dict(searches=[]),dict(status='条件可用')]:
            with self.subTest(patch=patch),self.assertRaises(ValueError):
                d,rows=example()
                d['sections'][0]['targets'][0].update(patch)
                compile_plan(d)
    def test_mismatched_site(self):
        d,rows=example()
        rows[0]['groundIndex']=1
        with self.assertRaisesRegex(ValueError,'实景编号'):compile_plan(d)
    def test_wrong_element_action(self):
        d,rows=example()
        d['sections'][0]['targets'][0]['wanted']=['倚撑']
        with self.assertRaisesRegex(ValueError,'墙 未找到目标姿态'):compile_plan(d)
    def test_missing_target(self):
        d,rows=example()
        d['sections'][0]['targets'].append(dict(d['sections'][0]['targets'][0],name='石凳'))
        with self.assertRaisesRegex(ValueError,'石凳 缺同元素'):compile_plan(d)
    def test_missing_types(self):
        for key,val,issue in [('height','平视','缺机位'),('composition','留白','主构图'),('view','斜前','方向不足')]:
            d,rows=example()
            for r in rows:r[key]=val
            with self.subTest(key=key),self.assertRaisesRegex(ValueError,issue):compile_plan(d)
    def test_standing_gallery(self):
        d,rows=example()
        for r in rows:
            for t in r['refs']:t['posture']='站立'
        with self.assertRaisesRegex(ValueError,'静态站姿'):compile_plan(d)
        d.update(draft=True)
        d['front'][0]='草案'
        with self.assertRaisesRegex(ValueError,'补搜'):compile_plan(d)
        d['sections'][0].update(retry=['坐姿 未查到'],gap='只查到站姿')
        p=compile_plan(d)
        self.assertTrue(p['summary']['stations'][0]['short'])
        self.assertEqual(next(x for x in p['pages'] if x['type']=='site')['gap'],'只查到站姿')
    def test_unbalanced(self):
        for mode in ('站立','行走'):
            d,rows=example()
            for r in rows:
                r['refs'][0]['posture']=mode
                r['refs'][2]['posture']=mode
            rows[0]['refs'][0]['posture']='旋转'
            rows[1]['refs'][1]['posture']='探身'
            with self.assertRaisesRegex(ValueError,'支撑变化'):compile_plan(d)
    def test_repeat_combinations(self):
        d,rows=example()
        for i,r in enumerate(rows):
            r.update(height=rows[i%4]['height'],element='台阶' if i%4 else '墙')
        with self.assertRaisesRegex(ValueError,'组合不足'):compile_plan(d)
    def test_page_binding(self):
        d,rows=example()
        d['sections'][0]['targets'][1].update(status='条件可用',fallback='湿滑改站在平台内侧')
        rows[0]['refs'].pop()
        p=compile_plan(d)
        self.assertEqual((p['summary']['poses'],sum(p['summary']['domains'].values())),(29,29))
        poses=[a for a in p['pages'] if a['type']=='pose']
        self.assertEqual(len(poses[0]['photos']),3)
        self.assertEqual(len(poses[1]['photos']),4)
        self.assertTrue(poses[-1]['badge'].startswith('条件备选'))
        self.assertEqual(poses[-1]['photos'][-1],d['sites']['0']['sites'][0])
        self.assertEqual(len(rows[0]['refs']),2)
        self.assertEqual(compile_plan(d),p)
    def test_guide_after_pagination(self):
        d,rows=example()
        for i in range(1,4):
            k=str(i)
            d['sections'].append(dict(copy.deepcopy(d['sections'][0]),keys=[k],name=k,time=f'{10+i}:00–{11+i}:00'))
            d['loc'].append(dict(d['loc'][0],id=k))
            d['sites'][k]=d['sites']['0']
        d['before'][0]['items']*=5
        pages=compile_plan(d)['pages']
        self.assertEqual(pages[2]['type'],'route')
        for t in pages[1:3]:
            for (_,name,j),guide in zip(t['entries'],t['guide']):
                self.assertEqual(pages[j-1]['title'],name)
                self.assertIn(f'台阶 {j+6}',guide)
