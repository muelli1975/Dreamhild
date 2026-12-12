"""Local Qwen text generation using the CPU build of llama.cpp."""
import json
import os
import re
from pathlib import Path
import socket
import subprocess
import tempfile
import threading
import time
from urllib import error, request
import uuid
import zipfile

from storage import ROOT, NO_WINDOW, check, exclusive

SYSTEM = """You are Dreamhild's local creative prompt assistant. Converse in the user's language.
Treat the source poem and the existing prompts as material. Follow the user's explicit instructions.
Write self-contained English image prompts adapted to the selected checkpoint. Preserve quoted text verbatim.
For Pony or Illustrious use concise tags where appropriate. Preserve supplied weights, quality tags and
exclusions. Never reinsert removed tags. For Z-Image or FLUX write natural visual prose. For other models
write compact descriptive prompts. Preserve literary ambiguity, unsettling imagery and the intended genre.
For a series create the requested number of distinct images, with consistent recurring motifs.
Reply as JSON: message (short answer in the user's language), action (answer, replace or edit), drafts
(an array of objects with index starting at 1, title in the user's language, and prompt).
For a question use answer and an empty array. For a new series use replace. For targeted edits use edit
and return only the changed indices. Keep commentary out of the prompts."""

SCHEMA = {'type':'object','properties':{
    'message':{'type':'string'}, 'action':{'type':'string','enum':['answer','replace','edit']},
    'drafts':{'type':'array','items':{'type':'object','properties':{
        'index':{'type':'integer','minimum':1},'title':{'type':'string'},'prompt':{'type':'string'}},
        'required':['index','title','prompt'],'additionalProperties':False}}},
    'required':['message','action','drafts'],'additionalProperties':False}


def revision_target(instruction, drafts):
    """Recognize an explicit single-draft edit. Other requests use the full conversation."""
    match = re.search(r'(?i)\b(?:ändere|ändere bitte|überarbeite|ersetze|rewrite|revise|change)\s+'
                      r'(?:(?:bitte|ausschließlich|nur|only)\s+)*(?:bild|entwurf|prompt|draft|image)\s*#?\s*(\d+)\b',
                      instruction)
    if not match or re.match(r'\s*(?:[,/&+–-]|und|bis|and|to)\s*(?:(?:bild|entwurf|prompt|image)\s+)?\d',
                             instruction[match.end():], flags=re.I):
        return None
    index = int(match[1])
    if not 1 <= index <= len(drafts):
        raise ValueError(f'Entwurf {index} ist in dieser Serie nicht vorhanden.')
    return index


def apply_reply(previous, result):
    action = result['action']
    if action == 'answer':
        return list(previous)
    if action not in ('edit', 'replace'):
        raise ValueError('Unbekannte Antwort des Sprachmodells.')
    drafts = list(previous) if action == 'edit' else []
    rows = sorted(result['drafts'], key=lambda row: row['index'])
    indices = [row['index'] for row in rows]
    if not rows or len(set(indices)) != len(indices):
        raise ValueError('Der Entwurf enthält fehlende oder doppelte Einträge.')
    for row in rows:
        number = row['index']
        item = (row['title'].strip(), row['prompt'].strip())
        if not item[1] or type(number) is not int or number < 1:
            raise ValueError('Unvollständiger Prompt im Entwurf.')
        if action == 'edit' and number <= len(previous):
            drafts[number - 1] = item
        elif action == 'replace' and number == len(drafts) + 1:
            drafts.append(item)
        else:
            raise ValueError('Die Nummerierung des Entwurfs ist ungültig.')
    return drafts


def install_server(archive, event):
    destination = ROOT / 'backend' / archive.stem
    with exclusive('prompt-assistant-runtime', event):
        if not destination.exists():
            destination.parent.mkdir(exist_ok=True, parents=True)
            with tempfile.TemporaryDirectory(dir=destination.parent) as stage:
                payload = Path(stage) / 'payload'
                with zipfile.ZipFile(archive) as source:
                    source.extractall(payload)
                exe, = payload.rglob('llama-server.exe')
                check(event)
                exe.parent.rename(destination)
    return destination / 'llama-server.exe'


def complete(executable, model, messages, event, status, *, edit_index=None):
    http = request.build_opener(request.ProxyHandler({}))
    token = uuid.uuid4().hex
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    url = f'http://127.0.0.1:{port}'
    log = ROOT / 'work/prompt-assistant.log'
    log.parent.mkdir(exist_ok=True, parents=True)
    args = [str(executable), '-m', str(model), '--host', '127.0.0.1', '--port', str(port),
            '--api-key', token, '-ngl', '0', '-c', '16384', '-np', '1', '-t', str(min(8,max(1,(os.cpu_count() or 2)//2))),
            '--jinja', '--chat-template-kwargs', '{"enable_thinking":false}']
    def fetch(path, data=None, timeout=2):
        req = request.Request(url+path, data=json.dumps(data).encode() if data else None,
                              headers={'Content-Type':'application/json','Authorization':'Bearer '+token})
        with http.open(req, timeout=timeout) as response:
            return json.load(response)
    status('Sprachmodell wird geladen …')
    with log.open('ab') as stream, subprocess.Popen(args, stdout=stream, stderr=stream, creationflags=NO_WINDOW) as proc:
        finished = threading.Event()
        def cancel_on_close():
            while not finished.wait(.15):
                if event.is_set():
                    if proc.poll() is None: proc.terminate()
                    return
        watcher = threading.Thread(target=cancel_on_close, daemon=True)
        watcher.start()
        try:
            deadline = time.monotonic()+180
            while time.monotonic()<deadline:
                check(event)
                if proc.poll() is not None:
                    raise RuntimeError('Sprachmodell konnte nicht starten. Details in work/prompt-assistant.log.')
                try:
                    if fetch('/health').get('status')=='ok': break
                except (OSError,ValueError):
                    event.wait(.2)
            else: raise TimeoutError('Zeitüberschreitung beim Laden des Sprachmodells.')
            status('Antwort wird erstellt …')
            instructions, schema = SYSTEM, SCHEMA
            if edit_index is not None:
                instructions = SYSTEM.split('Reply as JSON:')[0] + (
                    'Rewrite the supplied single draft according to the final instruction. '
                    'Return its short German title and its complete edited English image prompt.')
                schema = {'type':'object','properties':{'title':{'type':'string'},'prompt':{'type':'string'}},
                          'required':['title','prompt'],'additionalProperties':False}
            data = dict(messages=[{'role':'system','content':instructions},*messages],temperature=.7,top_p=.8,top_k=20,
                        max_tokens=6144,response_format={'type':'json_schema','json_schema':{'name':'drafts','schema':schema}})
            try:
                reply = fetch('/v1/chat/completions',data,timeout=900)['choices'][0]
            except error.HTTPError as exc:
                detail = exc.read().decode(errors='replace')[:500]
                raise RuntimeError('Sprachmodell: '+detail) from exc
            if reply['finish_reason']=='length':
                raise ValueError('Die Antwort ist zu lang. Bitte die Serie in kleinere Abschnitte teilen.')
            result = json.loads(reply['message']['content'])
            if edit_index is not None:
                return {'message':f'Entwurf {edit_index} überarbeitet.', 'action':'edit',
                        'drafts':[dict(result,index=edit_index)]}
            return result
        finally:
            finished.set()
            watcher.join()
            if proc.poll() is None:
                proc.terminate()
                try: proc.wait(4)
                except subprocess.TimeoutExpired: proc.kill()
            check(event)
