"""Fetch an hourly Open-Meteo snapshot for public location coordinates only."""
import argparse,json,datetime as dt,math,subprocess
from urllib.parse import urlencode
from urllib.request import urlopen
from urllib.error import URLError
VARS=['temperature_2m','precipitation_probability','cloud_cover','wind_speed_10m','wind_direction_10m','wind_gusts_10m']
def bearing(deg):
    if deg is None:return '未知'
    return '北 北偏东 东北 东偏北 东 东偏南 东南 南偏东 南 南偏西 西南 西偏南 西 西偏北 西北 北偏西'.split()[math.floor((deg+11.25)/22.5)%16]
def window(data,date,begin,end):
    h=data['hourly'];daily=data['daily']
    if date not in daily['time']:return dict(status='PENDING',reason='预报暂未覆盖目标日期，临近再查')
    result=[]
    for i,time in enumerate(h['time']):
        if time[:10]==date and begin<=int(time[11:13])<=end:
            entry={k:h[k][i] for k in VARS}
            result.append(dict(entry,time=time,wind_from=bearing(entry['wind_direction_10m'])))
    if not result:return dict(status='PENDING',reason='无逐时数据')
    return dict(status='PARTIAL' if len(result)!=end-begin+1 or any(None in row.values() for row in result) else 'FORECAST',
                timezone=data['timezone'],sunset=daily['sunset'][daily['time'].index(date)],
                units=data['hourly_units'],hours=result)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('latitude',type=float);p.add_argument('longitude',type=float)
    p.add_argument('date',type=dt.date.fromisoformat)
    p.add_argument('begin',type=int);p.add_argument('end',type=int)
    p.add_argument('--zone',default='auto')
    a=p.parse_args()
    if not (-90<=a.latitude<=90 and -180<=a.longitude<=180 and 0<=a.begin<=a.end<=23):p.error('坐标或时段无效')
    url='https://api.open-meteo.com/v1/forecast?'+urlencode(dict(latitude=a.latitude,longitude=a.longitude,hourly=','.join(VARS),daily='sunset',timezone=a.zone,forecast_days=7,wind_speed_unit='ms'),safe=',')
    try:
        try:
            with urlopen(url,timeout=15) as resp:data=json.load(resp)
        except URLError:
            data=json.loads(subprocess.check_output(['curl','--fail','--silent','--max-time','18',url]))
        snapshot=window(data,str(a.date),a.begin,a.end)
    except (ValueError,OSError,KeyError,IndexError,subprocess.CalledProcessError):
        snapshot=dict(status='PENDING',reason='无法获得可用预报，核对当地气象部门')
    snapshot.update(source=url,checked_at=dt.datetime.now().astimezone().isoformat(timespec='minutes'))
    print(json.dumps(snapshot,ensure_ascii=False,indent=2))
    return 0 if snapshot['status']=='FORECAST' else 2
if __name__=='__main__':raise SystemExit(main())
