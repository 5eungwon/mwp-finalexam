"""Verify deployed endpoints against the real automatically posted event."""
import json
from datetime import datetime
from pathlib import Path
import requests

ROOT=Path(__file__).resolve().parents[1]
origin='https://asdfgh0986.pythonanywhere.com'
token=(ROOT/'.build/private/token').read_text().strip()
s=requests.Session();s.headers['Authorization']='Token '+token
checks=[]
def check(name,condition,**evidence):
    if not condition:raise AssertionError(name)
    checks.append({'name':name,'passed':True,**evidence})
anon=requests.get(origin+'/api/events/',timeout=30);check('anonymous access',anon.status_code==401,status=anon.status_code)
identity=s.get(origin+'/api/me/',timeout=30);check('identity',identity.status_code==200 and identity.json()['username']=='petlog5579')
listing=s.get(origin+'/api/events/?zone_id=rest',timeout=30).json();event=listing['results'][0];before_count=listing['count'];check('automatically posted video event',event['title']=='5579 dog / rest',id=event['id'],client_event_id=event['client_event_id'])
photo=s.get(origin+event['image_url'],headers={'Accept':'image/*'},timeout=30);check('private image',photo.status_code==200 and photo.headers['Content-Type']=='image/jpeg',bytes=len(photo.content),cache=photo.headers.get('Cache-Control'))
day=event['captured_at'][:10]
f=s.get(origin+'/api/events/',params={'date':day,'class_name':'dog','review_status':event['review_status']},timeout=30).json();check('combined filters',any(x['id']==event['id'] for x in f['results']))
empty=s.get(origin+'/api/events/?class_name=cat',timeout=30).json();check('empty filter',empty['count']==0)
bad=s.get(origin+'/api/events/?date=bad',timeout=30);check('invalid filter',bad.status_code==400,status=bad.status_code)
changed=s.patch(origin+f'/api/events/{event["id"]}/',json={'review_status':'reviewed'},timeout=30);check('review persisted',changed.status_code==200 and changed.json()['review_status']=='reviewed')
invalid=s.patch(origin+f'/api/events/{event["id"]}/',json={'title':'tamper'},timeout=30);check('unsafe fields rejected',invalid.status_code==400,status=invalid.status_code)
metadata={key:event[key] for key in ['client_event_id','title','captured_at','class_name','confidence','zone_id']}
replay=s.post(origin+'/api/events/',data=metadata,files={'image':('capture.jpg',photo.content,'image/jpeg')},timeout=30);check('idempotent real replay',replay.status_code==200 and replay.json()['id']==event['id'],status=replay.status_code)
final=s.get(origin+'/api/events/?zone_id=rest',timeout=30).json();check('no additional row after replay',final['count']==before_count,count_before=before_count,count_after=final['count'])
missing=s.get(origin+'/api/events/99999999/image/',headers={'Accept':'image/*'},timeout=30);check('missing image',missing.status_code==404,status=missing.status_code)
report={'checked_at':datetime.now().astimezone().isoformat(),'server':origin,'checks':checks,'total':len(checks)}
(ROOT/'docs/verification/cloud-integration.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False,indent=2))
