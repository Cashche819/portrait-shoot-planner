"""Validate optional preparation fields and return text for PPT. No file export."""
from html import escape
import json
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
STYLE = (("outfit","服装与鞋"),("makeup","妆面"),("hair","发型"),("props","配饰与道具"))
STATUS = {"confirmed":"已确定","suggested":"建议","pending":"待确认","skip":"不需要"}
KIND = {"brief":"本人或简报","photo":"照片所见","trial":"试拍假设"}
SCOPE = {"outside":"仅室外","inside":"仅室内","both":"室内及室外","unknown":"场地待定"}

def val(d, key):
    x = d.get(key) if isinstance(d, dict) else None
    if not isinstance(x, str) or not x.strip():
        raise ValueError(f"缺少有效文字 {key}")
    return escape(x.strip(), quote=True)

def pick(d, key, choices):
    if d.get(key) not in choices:
        raise ValueError(f"{key} 应从 {', '.join(choices)} 中选择")
    return choices[d[key]]

def rows(d, key, required=False):
    value = d.get(key, [])
    if not isinstance(value, list) or not all(isinstance(r,dict) for r in value) or (required and not value):
        raise ValueError(f"请检查列表 {key}")
    return value

def shared(data):
    d=data['share']
    lines=[val(d,k) for k in ('title','place','when','direction','backup')]
    lines.append(pick(d,'scope',SCOPE))
    for k,title in STYLE:
        detail=d['styling'][k]
        lines.append(' · '.join([title,pick(detail,'status',STATUS),val(detail,'plan')]))
    lines.extend(val(row,'task') for row in rows(d,'packing',True))
    return '\n'.join(lines)

def insert(plan):
    return shared(plan['preparation']) if 'preparation' in plan else ''

def departure(data):
    """Keep equipment and forecast notes on the photographer's sheet only."""
    private = data["private"]
    profile = ASSETS / "personal.json"
    if "gear" in private:
        gear = private["gear"]
    elif profile.is_file():
        gear = json.loads(profile.read_text(encoding="utf8")).get("gear", {})
    else:
        gear = {}
    if not isinstance(gear,dict):
        raise ValueError("gear 应为对象")
    mode = gear.get("mode","unknown")
    if mode not in ("camera","phone","unknown"):
        raise ValueError("请检查 gear.mode")
    tasks = []
    if mode == "camera":
        tasks.append("机身入包"+(" · "+val(gear,"body") if "body" in gear else ""))
        lenses = rows(gear,"lenses")
        if lenses:
            tasks.extend("镜头入包或已装机 · "+val(lens,"name") for lens in lenses)
        else:
            tasks.append("确认所需镜头已装机或入包")
        tasks.extend(["主电池已充电并装机","备用电池已充电入包或已安排补电",
                      "存储卡已插入，确认可用空间","备卡已入包或已确认存储余量"])
    elif mode == "phone":
        tasks.extend(["拍摄手机已充电，镜头干净","确认可用存储空间","备好充电线和补电设备"])
    else:
        tasks.extend(["确认拍摄设备已带齐，相机拍摄时核对机身与镜头",
                      "确认主电源和备用供电","检查存储空间，使用存储卡时确认已插卡"])
    tasks.extend([val(x,"task") for x in rows(gear,"extra")])
    tasks.extend(["开机试拍一张，回放确认已保存","离线打开现场方案和摆姿参考"])
    if data["share"]["scope"] != "inside":
        tasks.append("出发前复查逐时风向、阵风和降雨，确认背风备选")
    return '\n'.join(tasks)

def wind_notes(d):
    forecast = rows(d,"wind")
    if not forecast:
        return ""
    notes = []
    for row in forecast:
        if row.get("status") == "pending":
            content = "风向、风速与阵风待核实 · "+val(row,"review")
        elif row.get("status") == "forecast":
            content = " · ".join(val(row,x) for x in ("from","speed","gust","source","checked"))
        else:
            raise ValueError("请注明风况是 pending 还是 forecast")
        notes.append(' '.join([val(row,'window'),content,val(row,'adjust')]))
    return '来风与站位\n'+'\n'.join(notes)

def render(data,role):
    safe=shared(data)
    if role=='model': return safe
    if role!='photographer': raise ValueError('未知阅读角色')
    d=data['private']
    lines=[safe,wind_notes(d),departure(data)]
    for row in rows(d,'observations',True):
        lines.append(pick(row,'basis',KIND))
        lines.extend(val(row,k) for k in ('evidence','decision','check'))
    for row in rows(d,'scenes',True):
        pick(row,'space',{'inside':'室内','outside':'室外'})
        scope=data['share']['scope']
        if scope in ('outside','inside') and scope!=row['space']:raise ValueError('场景范围不符')
        lines.extend(val(row,k) for k in ('spot','shot','cue','fallback'))
    lines.extend(val(row,'task') for row in rows(d,'packing'))
    return '\n'.join(lines)
