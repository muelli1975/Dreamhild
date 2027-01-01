"""Paired CPU inference, synthetic reference from Windows GUI test 151219242437."""
from pathlib import Path
import sys, json, time, threading, traceback, hashlib
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src/dreamhild'))
import assistant_backend as ab
from storage import Store

history = [
    dict(role='user',content='Wie kann ich eine nächtliche Zugfahrt in einem Gemälde darstellen? Erkläre mir Licht und Komposition in vier Sätzen im Chat.'),
    dict(role='assistant',content='Um eine n\xe4chtliche Zugfahrt in einem Gem\xe4lde darzustellen, nutzen Sie dunkles Blau und violette T\xf6ne f\xfcr den Himmel, w\xe4hrend das Licht der Gl\xfchbirnen warmes Gold auf die Fahreisen wirft. Die Komposition sollte den Horizont schr\xe4g teilen, um die Bewegung zu suggerieren, mit den Fenstern als Rahmen f\xfcr den vorbeiziehenden Wald. Die Passagiere im Vordergrund sind leicht verschwommen, um die Geschwindigkeit zu betonen, w\xe4hrend die Landschaft drau\xdfen klarer und schneller flie\xdfend wirkt. Das Licht aus den Fenstern erzeugt lange Schatten, die sich \xfcber den Bogengleis erstrecken und eine melancholische, aber friedliche Atmosph\xe4re schaffen.'),
    dict(role='user',content='Improve prompt'),
    dict(role='assistant',content="1. D\xe4mmerung auf dem See\nA sleek night train glides silently across a high, steel bridge spanning a vast, misty lake at the exact moment of dawn. The interior lights of the train cast a warm, amber glow that contrasts sharply with the cool, indigo twilight outside, illuminating the sleeping passengers' faces in soft relief. Below, the first streaks of true daylight pierce the fog, reflecting in the dark, rippling water like shattered silver, while the mist clings to the bridge's underside, creating an ethereal atmosphere where the boundary between night and day dissolves. The camera angle is low, looking up from the water's surface, capturing the reflection of the train and the rising sun in the glassy lake, emphasizing the scale of the landscape and the solitude of the journey.")
]
title, prompt = history[-1]['content'][3:].split('\n')
traveler = 'Erstelle einen Bildprompt als neuen Entwurf. Eine Reisende sieht aus dem Zugfenster, unten leuchtet ein See im Morgenlicht.'
poem = 'Schreibe einen Bildprompt zu diesen zwei Versen. Finde ein eigenständiges, poetisches Bild dafür.\nDie Stadt hat ihre Uhren angehalten.\nNur unter meinen Schuhen geht das Meer.'
cases = [
    ('switch1','illsemi',traveler,137,True,''),
    ('poem1','art',poem,251,False,''),
    ('clean','illsemi',traveler,137,False,''),
    ('wide','cyberxl','Erstelle einen Bildprompt für ein filmisches Foto im breiten 16:9-Format. Eine elegante Frau in einem smaragdgrünen Mantel steht bei Regen vor einem geschlossenen Kino. Licht der letzten Vorstellung.',387,False,''),
    ('switch2','illsemi',traveler,419,True,''),
    ('poem2','art',poem,811,False,''),
    ('free','dream','Erfinde einen ungewöhnlichen, phantasievollen Bildprompt zum Thema „Das Museum der verlorenen Geräusche“. Überrasche mich.',990,False,''),
    ('reuse','night','Improve prompt',1075,False,'A lighthouse in a field of salt, a night watchman listening at the door, 8k --ar 16:9 --v 6.0'),
]

def context(key,brief,old,positive):
    task=dict(checkpoint=ab.MODELS[key],positive=positive,negative='',instruction=brief)
    if positive:
        task['improve']=True
    if old:
        task['selected_draft_indices']=[1]
    task['drafts']=[dict(index=1,title=title,prompt=prompt)] if old else []
    return (history if old else []) + [dict(role='user',content=json.dumps(task,ensure_ascii=False))]

def run():
    model,arm=sys.argv[1:3]
    addition='Express your creative vision entirely through the image description. Keep technical generation parameters and internal writing instructions out of the final image prompt.\n'
    assert ab.SYSTEM.count(addition)==1 and arm in ('before','after')
    if arm=='before':
        ab.SYSTEM=ab.SYSTEM.replace(addition,'')
    print(model,arm,hashlib.sha256(ab.SYSTEM.encode()).hexdigest(),flush=True)
    event=threading.Event()
    exe,path=ab.prepare_assistant(Store(lambda _:None,event), 'assistant' if model=='qwen' else 'assistant_gemma')
    print(exe.name, path.name,flush=True)
    runtime=ab.AssistantRuntime()
    real_request=ab.request.Request
    failed=[]
    try:
        for name,key,brief,seed,old,positive in cases:
            inputs=context(key,brief,old,positive)
            entry=dict(model=model,arm=arm,name=name,seed=seed,checkpoint=key,inputs=inputs)
            requests=[]
            def with_seed(url,data=None,**kw):
                if url.endswith('/v1/chat/completions'):
                    payload=json.loads(data)
                    payload['seed']=seed
                    requests.append(payload)
                    data=json.dumps(payload).encode()
                return real_request(url,data=data,**kw)
            t=time.monotonic()
            try:
                with patch.object(ab.request,'Request',with_seed):
                    result=ab.complete(exe,path,inputs,event,lambda _:None,model_key=key,runtime=runtime)
                assert requests and requests[0]['messages'][0]['content'].count(addition)==int(arm=='after')
                entry.update(reply=result,calls=len(requests),seconds=round(time.monotonic()-t,2))
                entry['request']=requests[0]
                print('RESULT '+json.dumps({k:v for k,v in entry.items() if k not in ('inputs','request')}),flush=True)
            except Exception:
                traceback.print_exc()
                failed.append(name)
            with open('comparison.jsonl','a',encoding='utf-8') as f:
                print(json.dumps(entry),file=f)
    finally:
        runtime.stop()
    assert not failed,failed

if __name__=='__main__':
    run()
