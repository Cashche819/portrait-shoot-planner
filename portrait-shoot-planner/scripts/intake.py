"""Check a local shoot brief for missing fields. No network access or personal data output."""
import argparse
import json
import re
from datetime import date
from pathlib import Path

QUESTIONS = {
    "model": "这次拍几位？请简单介绍拍摄对象和已知的偏好或限制。",
    "place": "在哪座城市、哪个具体场地拍？也可以给可定位的地图点。",
    "date": "当地拍摄日期是哪一天？",
    "period": "计划在什么时段拍？例如下午，或 15:00–17:00。",
    "conflicts": "哪些关键信息互相矛盾？请按原始材料逐项向摄影师核对。"
}
UNSET = {"", "?", "？", "-", "无", "未填", "未知", "待定", "不确定", "待确认", "暂无", "未提供",
         "不清楚", "unknown", "none", "null", "n/a", "tbd", "待补充"}
CLOCK = re.compile(r"(?<!\d)(?:[01]?\d|2[0-3])[:：][0-5]\d(?!\d)")
PERIOD = re.compile(r"清晨|早晨|早上|上午|中午|午后|下午|傍晚|黄昏|晚上|夜间|夜晚|凌晨|全天|日出|日落|蓝调时刻|黄金时刻|(?<!\d)(?:[01]?\d|2[0-3])点")

def inspect_brief(data):
    if not isinstance(data, dict):
        raise ValueError("简报必须是 JSON 对象")
    def field(k):
        v = data.get(k)
        return v.strip() if isinstance(v, str) and v.strip().casefold() not in UNSET else ""
    missing = []
    if not field("model") or field("model") in ("模特","人物","某人"):
        missing.append("model")
    if not field("place") or field("place") in ("公园","海边","室外","室内","户外","市区","影棚"):
        missing.append("place")
    try:
        d = date.fromisoformat(field("date"))
        if d.isoformat()!=field("date"):
            missing.append("date")
    except ValueError:
        missing.append("date")
    t = field("period")
    clocks = re.findall(r"\d+[:：]\d+", t)
    if not (CLOCK.search(t) or PERIOD.search(t)) or any(not CLOCK.fullmatch(c) for c in clocks):
        missing.append("period")
    if len(clocks)==2 and "period" not in missing:
        minutes=[int(c.replace("：",":").split(":")[0])*60+int(c[-2:]) for c in clocks]
        if minutes[0]>=minutes[1]:missing.append("period")
    if data.get("conflicts"):
        missing.append("conflicts")
    return {"status":"ASK" if missing else "FIELDS_PRESENT",
            "missing":missing, "questions":[QUESTIONS[k] for k in missing]}

def start(data, profile=None):
    state=inspect_brief(data)
    if state["missing"]:
        if len(state["missing"])==4 and not data:
            state["questions"].append("可选提供风格、服装与换装限制、器材、室内外要求、3–5 张满意旧照和喜欢的原因。")
        return state
    style=data.get("style")
    if not isinstance(style,str):style=""
    pending=re.search(r'不知道|没(有)?(想好|确定|定|主意)|待(定|推荐|选)|未(定|选|确定)|不确定|拿不准|请推荐|你(来)?推荐|帮我选|不清楚|随便|都可以|还在考虑',style)
    state["status"]="READY" if style.strip().casefold() not in UNSET and not pending else "PROPOSE"
    state["kit"]=data.get("kit") or (profile or {}).get("kit") or "待确认"
    profile=profile or {}
    player=data.get("music_player",profile.get("music_player",profile.get("default_music_player")))
    if player:
        state["music_player"]=player
        if state["status"]=="READY":
            from music_library import music_profile, status
            effective=music_profile(profile,player)
            if effective.get("music_library"):
                state["music_sync"]=status(effective)
    return state

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source",type=Path,nargs="?",help="本地简报 JSON，不传则列出首轮问题")
    args=cli.parse_args()
    try:
        from plan import config
        result=start(json.loads(args.source.read_text(encoding="utf8")) if args.source else {},config())
    except (ValueError, OSError) as err:
        cli.error(str(err))
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 2 if result["missing"] else 0

if __name__=="__main__":
    raise SystemExit(main())
