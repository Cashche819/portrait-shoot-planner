"""Synthetic data only. The release never bundles real session material."""
import sys, unittest, tempfile, copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'portrait-shoot-planner'/'scripts'))
from intake import start
from forecast import bearing,window,VARS
from plan import build,choose,score

def fixture(n=1):
    b=dict(model='一位初学者',place='测试市中心广场',date='2027-02-01',period='09:00–18:00',style='街拍',kit='定焦',scope='outside')
    photo=dict(file='test.png',credit='Test',caption='转身',url='https://example.org/art',rights='licensed',license='CC BY',origin='原作')
    def info(kind):
        return dict(kind=kind,title=kind,items=[['标题','说明']],photos=[photo],links=['https://example.org'])
    d=dict(brief=b,front=['主题','地点','日期','定焦'],selection=b['style'],route=['动线','转场','缓冲'],extra=[photo,photo],sources=[],
        direction='风格',matching='适配',wind='东风',checked_at='日期',channels=dict(xhs='NETWORK_RESTRICTED',wechat='LOGIN_REQUIRED'),
        before=list(map(info,'model style styling weather camera pack'.split())),after=list(map(info,'shots backup wrap'.split())),sites={},loc=[],sections=[])
    for i in range(n):
        k=str(i)
        d['loc'].append(dict(id=k,access='outside',**{f:f for f in 'camera elements approach cue alternative confidence fallback subject wind must distance'.split()}))
        d['sites'][k]={'sites':[photo]}
        rows=[dict(name=str(j),action=str(j),note='执行',reviewed=True,series='组',adapt='适配',scores=[4]*6,refs=[photo]*3) for j in range(4)]
        d['sections'].append(dict(keys=[k],name=k,time=f'{9+i:02}:00–{10+i:02}:00',heading='画面',adapt='方法',rows=rows))
    return copy.deepcopy(d)

def compile_plan(d):return build(d,Path('.'),False)

class Workflow(unittest.TestCase):
    def test_questions(self):
        self.assertEqual(start({})['missing'],['model','place','date','period'])
        self.assertEqual(start(dict(fixture()['brief'],period='17:00–15:00'))['missing'],['period'])
    def test_speech(self):
        for x in ['不知道拍什么风格','不知道','还没想好','你来推荐','待推荐','未选','']:
            self.assertEqual(start(dict(fixture()['brief'],style=x))['status'],'PROPOSE',x)
    def test_profile(self):
        b=fixture()['brief'];p={'kit':'常用'}
        self.assertEqual(start(b,p)['kit'],'定焦')
        del b['kit']
        self.assertEqual(start(b,p)['kit'],'常用')
        self.assertEqual(start(b,{})['kit'],'待确认')
        self.assertEqual(start(b)['status'],'READY')
    def test_routes(self):
        d=fixture(8);pages=compile_plan(d)['pages']
        self.assertEqual(pages[2]['type'],'route')
        for a in pages[1:3]:
            for _,name,i in a['entries']:self.assertEqual(pages[i-1]['title'],name)
        d['before'][0]['items']*=5
        self.assertEqual(compile_plan(d)['pages'][1]['entries'][0][-1],pages[1]['entries'][0][-1]+1)
    def test_missing_modules(self):
        for key in ('before','after'):
            d=fixture();d[key].pop()
            with self.assertRaises(ValueError):compile_plan(d)
    def test_limits(self):
        d=fixture();d['loc'][0]['access']='inside'
        with self.assertRaises(ValueError):compile_plan(d)
        d=fixture(2);d['sections'][1]['time']='09:45–11:00'
        with self.assertRaises(ValueError):compile_plan(d)
    def test_rights(self):
        for patch in [dict(local=True),dict(license='待确认'),dict(url='https://example.org/?token=x')]:
            d=fixture();d['extra'][0].update(patch)
            with self.assertRaises(ValueError):compile_plan(d)
    def test_repeat_and_retry(self):
        d=fixture();s=d['sections'][0];s['rows'][2]['action']='0'
        with self.assertRaisesRegex(ValueError,'补搜'):compile_plan(d)
        s.update(retry=['换词复搜无可用结果'],gap='少一组')
        result=compile_plan(d)['summary']
        self.assertEqual(result['poses'],9)
        self.assertIn('0 少一组',result['warnings'])
    def test_score(self):
        self.assertEqual(score([4]*6),80)
        rows=fixture()['sections'][0]['rows']
        rows[0]['scores']=[5,2,5,5,5,5];rows[1]['scores']=[3]*6;rows[2]['reviewed']=False
        self.assertEqual(len(choose(rows,{})[1]),3)
    def test_proposal(self):
        d=fixture();d['brief']['style']='待定'
        with self.assertRaises(ValueError):compile_plan(d)
        d.update(mode='proposal',loc=[],recommend='第一组',before=[dict(kind='style',title=t,links=['原作'],photos=d['extra'],tip='提示') for t in ('甲','乙')])
        self.assertEqual(compile_plan(d)['summary']['slides'],4)
        d['before'].pop()
        with self.assertRaises(ValueError):compile_plan(d)
    def test_photographer(self):
        d=fixture();d.update(photographer='示例作者',works=['https://example.org'])
        with self.assertRaises(ValueError):compile_plan(d)
        d['style_limit']='仅核实一组'
        self.assertIn('limit',[x.get('kind') for x in compile_plan(d)['pages']])
    def test_forecast(self):
        self.assertEqual([bearing(v) for v in (0,90,180,270,359,None)],['北','东','南','西','北','未知'])
        date='2027-01-01'
        data=dict(hourly=dict(time=[date+'T10:00'],**{k:[90] for k in VARS}),daily=dict(time=[date],sunset=['18:00']),timezone='UTC',hourly_units={})
        self.assertEqual(window(data,date,9,10)['hours'][0]['wind_from'],'东')
        self.assertEqual(window(data,'2028-01-01',9,10)['status'],'PENDING')
        self.assertEqual(window(data,date,9,10)['status'],'PARTIAL')
        self.assertEqual(window(data,date,10,10)['status'],'FORECAST')
        data['hourly'][VARS[0]]=[None]
        self.assertEqual(window(data,date,9,10)['status'],'PARTIAL')
    def test_same_pixels(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            Image.new('RGB',(650,690)).save(Path(tmp)/'test.png')
            with self.assertRaisesRegex(ValueError,'重复摆姿'):build(fixture(),Path(tmp))
if __name__=='__main__':unittest.main()
