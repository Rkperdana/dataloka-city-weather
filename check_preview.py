from datetime import datetime,timedelta,timezone
import forecast_preview as w
def fixture(where,area,now):
 city,village,code=area
 loc={'kotkab': w.CAPITAL_JURISDICTIONS.get(where, city if where=='Jakarta' else where), 'kecamatan':city,'desa':village,'adm4':code}
 slots=[]
 for h in range(0,24,3):
  dt=now.replace(hour=h)
  slots.append(dict(local_datetime=dt.replace(tzinfo=None).isoformat(), utc_datetime=dt.astimezone(timezone.utc).replace(tzinfo=None).isoformat(),analysis_date=(now-timedelta(hours=4)).isoformat(),weather_desc='Berawan',t=25,hu=75,ws=4))
 return {'lokasi':loc,'data':[{'lokasi':loc,'cuaca':[slots]}]}
assert len(w.CITY_AREAS) == 52
assert set(w.city_zone(city) for city in w.CITY_AREAS) == {'WIB', 'WITA', 'WIT'}
for where,areas in w.CITY_AREAS.items():
 assert len(areas) == 5 and len({area[2] for area in areas}) == 5
 now=datetime(2026,12,7,9,tzinfo=w.city_tz(where))
 data=[w.parse(fixture(where,a,now),a,now,where) for a in areas]
 article=w.build(data,now,where)
 assert article['slug'].endswith('2026-12-07') and article['content'] and len(data)==5
 source=fixture(where,areas[0],now);source['lokasi']['adm4']='not-the-region'
 try:w.parse(source,areas[0],now,where)
 except ValueError:pass
 else:raise AssertionError('Location mismatch was accepted')
print('PASS: build for all 52 targets, all 3 time zones, mismatch rejected; offline synthetic fixtures, no WordPress calls.')
