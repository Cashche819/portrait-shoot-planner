from pathlib import Path
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'portrait-shoot-planner/scripts'))
import social_search as m

class AccountGuard(unittest.TestCase):
    def test_no_profile_or_session(self):
        for fn,args in [(m.login,(None,['xhs'],1)), (m.run,(None,None,['wechat','xhs'])), (m.launch,(None,'xhs',False)), (m.search,(None,'xhs',{},1,1)), (m.inspect,(None,'xhs',''))]:
            with self.assertRaisesRegex(ValueError,'小红书已停用'):
                fn(*args)
        m.require_wechat('wechat')
