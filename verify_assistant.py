import storage, sys, threading, time, subprocess
from assistant_backend import complete, prepare_assistant

key = sys.argv[1]
event = threading.Event()
def report(message,*args):
    if '%' not in message and ' MB' not in message:
        print(message)
store = storage.Store(report,event)
for attempt in range(3):
    try:
        assistant, model = prepare_assistant(store,key)
        break
    except OSError:
        if attempt == 2:
            raise
        time.sleep(5)
subprocess.run([str(assistant), '--version'],check=True,timeout=30)
if model:
    streamed = []
    start=time.monotonic()
    try:
        reply = complete(assistant, model, [{'role':'user','content':
            'Ändere Entwurf 7: "Ein Wald bei Mondschein." Ergänze einen roten Regenschirm. Der Bildprompt soll Englisch sein.'}], event, report, edit_index=7, model_key='z', preview=streamed.append)
        print(reply)
        assert any(streamed)
        draft, = reply['drafts']
        assert draft['index'] == 7 and 'umbrella' in draft['prompt'].lower(), reply
        print('Successful CPU edit', key, time.monotonic()-start)
    finally:
        log=storage.ROOT/'logs/prompt-assistant.log'
        if log.exists():
            print(log.read_text(encoding='utf-8',errors='replace')[-1600:])
