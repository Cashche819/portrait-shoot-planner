"""Regression tests for reference coverage and public source leads."""
import unittest
from test_workflow import fixture,compile_plan
from search360 import parse
from plan import allowed

def example():
    d=fixture()
    d['review_mode']='directing'
    rows=d['sections'][0]['rows']
    source=rows[0]
    d['sections'][0].update(publicPlace='示例广场',targets=[
        dict(name=name,groundIndex=0,status='已核实',feature='宽阔平面',motion='抱膝坐',wanted=['坐姿'],shot='斜俯拍',
             searches=[dict(site='local',query=name+' 坐姿',status='OK')]) for name in ['墙','台阶']])
    rows[:]=[dict(source,name=str(i),action=str(i),view=['正面','斜后','侧面','背面'][i%4],
        element=['墙','台阶'][i//5],position='斜前方',height=['俯拍','平视','仰拍'][i%3],
        composition=['三角形','对角线','留白','引导线'][i%4],how='靠墙或阶边坐下，手轻撑地面',
        refs=[dict(t,move=f'{i}-{j}',framing='全身' if j!=2 else '中景',feet_visible=j!=2,
            angle=['斜前伸腿','屈腿侧撑','横向跨步'][j],posture=['坐姿','蹲跪','行走'][j],
            caption=f'口令{i}-{j}') for j,t in enumerate(source['refs'])]) for i in range(10)]
    return d,rows

class Directing(unittest.TestCase):
    def test_search(self):
        state,items=parse('<h3><a data-mdurl="https://mp.weixin.qq.com/s/id">名字<b>动作</b></a></h3><h3><a href="https://example.org/a">转载</a></h3>')
        self.assertEqual((state,[t['kind'] for t in items]),('LEADS',['wechat_link','web_lead']))
        self.assertEqual(parse('抱歉，未找到相关搜索结果')[0],'NO_RESULTS')
        self.assertEqual(parse('访问验证')[0],'VERIFICATION_REQUIRED')
        self.assertEqual(parse('<html></html>')[0],'PAGE_UNRECOGNIZED')
    def test_counts(self):
        d,rows=example()
        a=compile_plan(d)['summary']['stations'][0]
        self.assertEqual((a['photos'],a['full'],len(a['views'])),(30,20,4))
        rows.pop()
        with self.assertRaises(ValueError):compile_plan(d)
    def test_repeated_and_cropped(self):
        for change in [dict(move='0-1'),dict(feet_visible=False),dict(framing='')]:
            d,rows=example()
            rows[0]['refs'][0].update(change)
            with self.assertRaises(ValueError):compile_plan(d)
    def test_no_angles_or_feet(self):
        for mode in ['views','full']:
            d,rows=example()
            for r in rows:
                if mode=='views':r['view']='侧面'
                else:
                    for t in r['refs']:t['framing']='中景'
            with self.assertRaises(ValueError):compile_plan(d)
    def test_private(self):
        d,rows=example()
        t=rows[0]['refs'][0]
        t.update(rights='reference_only',license='未获分发授权')
        self.assertFalse(allowed(t,False))
        self.assertFalse(allowed(dict(t,local=True),True))
        self.assertFalse(allowed(dict(t,url=''),True))
        self.assertTrue(allowed(t,True))
        d.update(audience='private_study',redistribute=False)
        with self.assertRaises(ValueError):compile_plan(d)
        d['front'][1]='内部阅片'
        compile_plan(d)
        d['redistribute']=True
        with self.assertRaises(ValueError):compile_plan(d)
