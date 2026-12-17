"""Measure public answers and count reasoning characters without recording their text."""
import json
from pathlib import Path
import sys
from threading import Event
from time import monotonic
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import assistant_backend as backend
from storage import Store

mode = sys.argv[1]
event = Event()
runtime = backend.AssistantRuntime()
key = 'assistant_gemma' if mode == 'gemma' else 'assistant'
executable, model = backend.prepare_assistant(Store(lambda _: None, event), key)
briefs = {
    'open': 'Entwirf einen kurzen englischen Bildprompt für eine surreale nächtliche Bibliothek. Ein einziges überraschendes, unmittelbar sichtbares Detail soll die Szene tragen.',
    'relations': 'Ein kurzer englischer Bildprompt: Links im Bild steht eine Uhrmacherin im blauen Mantel. Rechts steht ein Junge in Rot. Sie reicht ihm einen Messingschlüssel. Er sieht auf den Schlüssel, sie schaut ihn an. Hinter ihm hängt ein Schild mit genau der Aufschrift "KINO".'
}
loads = json.loads
request = backend.request.Request
def request_with_seed(url, data=None, **options):
    if url.endswith('/v1/chat/completions'):
        payload = loads(data)
        payload['seed'] = seed
        data = json.dumps(payload).encode()
        record['calls'] += 1
        if not record['start']:
            record['start'] = monotonic()
    return request(url, data=data, **options)

def measure(*args, **kwargs):
    value = loads(*args, **kwargs)
    if isinstance(value, dict) and value.get('choices'):
        choice = value['choices'][0]
        delta = choice.get('delta') or {}
        for field in ('reasoning_content', 'reasoning'):
            record['reason_chars'] += len(delta.get(field) or '')
        if choice.get('finish_reason'):
            record['finish'].append(choice['finish_reason'])
    return value

def preview(text):
    if text and record['visible_seconds'] is None:
        record['visible_seconds'] = round(monotonic() - record['start'], 2)

launch = backend.start_logged
def start_server(log, args, **kwargs):
    if mode == 'on':
        args = list(args)
        idx = args.index('--chat-template-kwargs') + 1
        assert loads(args[idx]) == {'enable_thinking':False}
        args[idx] = '{"enable_thinking":true}'
    return launch(log, args, **kwargs)

try:
    with patch.object(backend,'start_logged', start_server):
        for seed in ([73] if mode == 'gemma' else [73, 271]):
            for name, brief in briefs.items():
                record = dict(calls=0, reason_chars=0, start=None, visible_seconds=None, finish=[])
                task = dict(checkpoint=backend.MODELS['dreamxl'], positive='', negative='',
                            instruction=brief, drafts=[])
                messages = [dict(role='user', content=json.dumps(task, ensure_ascii=False))]
                try:
                    with patch.object(backend.request,'Request',request_with_seed), patch.object(json,'loads',measure):
                        response = backend.complete(executable, model, messages, event, lambda _: None,
                            model_key='dreamxl', runtime=runtime, device='cpu', preview=preview)
                    drafts = response['drafts']
                    record['drafts'] = [r['prompt'] for r in drafts]
                    record['partial'] = bool(response.get('partial'))
                except Exception as exc:
                    record['error'] = type(exc).__name__
                start = record.pop('start')
                record['seconds'] = round(monotonic()-start,2) if start else None
                print('RESULT '+json.dumps(dict(mode=mode, seed=seed, scene=name, **record)),flush=True)
finally:
    runtime.stop()
