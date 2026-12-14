"""Local GGUF text generation with llama.cpp on CPU or NVIDIA CUDA."""
from language import tr
from functools import lru_cache
from langdetect import DetectorFactory, detect_langs, LangDetectException
import json
import re
from pathlib import Path
from technical_logs import start_logged
import socket
import subprocess
import sys
import tempfile
import threading
import time
from urllib import error, request
import uuid
import zipfile

from dreamhild_workflows import MODELS
from prompting import POSITIVE
from storage import CAT, ROOT, NO_WINDOW, check, exclusive

SYSTEM = """You are Dreamhild's local creative prompt assistant. Converse in the user's language.
In German conversation, address the user informally with du, dir and dein. Never use formal Sie or Ihnen to address the user.
Follow the latest user request. When asked for new ideas, prior conversation and the positive prompt are context, not a template to repeat. Preserve a specified subject, medium or constraint when the request calls for it.
Use English exclusively in each english_prompt field, even when the user describes the image in German. Translate the visual description and keep requested lettering in quotes. Write self-contained English image prompts adapted to the selected checkpoint. Preserve quoted text verbatim.
Ground follow-ups in the scene the user is discussing. Resolve subjects and pronouns from the latest instruction, referenced draft numbers or the selected draft when the user says "this one". The positive field is the image currently in the editor. If two interpretations would reverse who acts on whom and the conversation does not resolve them, ask one short question.
Compose a single legible instant: the actors occupy specific positions, their gestures have targets, and a visible consequence follows from what is happening. Keep roles, object ownership, eyelines, viewing side and occlusion consistent. When the request describes a sequence, choose a revealing instant or divide it over the requested frames. In deliberate surrealism, make the impossible relationship visually clear. Do not recite these instructions.
Adapt the level of detail to the complexity of the scene and the selected image model. Give the central visual idea enough room to develop. Describe meaningful relationships between subjects, actions, surroundings, light, color and atmosphere. Preserve poetic imagery, symbolism, ambiguity and artistic intent. When interpreting poetry or abstract ideas, develop a visually expressive composition that captures their emotional character. Avoid unnecessary repetition and generic filler. Respect explicit requests for concise or elaborate prompts.
Use the supplied writing guide. Quality tags are formatting, never subjects. Preserve supplied weights and exclusions. Never reinsert removed tags.
Express your creative vision entirely through the image description. Keep technical generation parameters and internal writing instructions out of the final image prompt.
Respect the user's artistic intent, imagery, tone and intended genre. Preserve sensuality, eroticism, physical characteristics, revealing clothing, provocative aesthetics and emotional intensity whenever they are part of the creative vision. Do not gratuitously soften, moralize or sanitize these elements. Do not introduce them where they were neither requested nor implied.
For multiple ideas, invent the requested number of distinct visual scenes. With an open brief, change the central subject, what happens and the setting from one idea to the next. Diversify the kinds of images as well: an open collection can contain an object, an architectural impossibility, an event without a central figure, a scientific curiosity, or an unexpected relationship. Avoid building the whole series around one character type or around ten professions. Give each a concrete, surprising visual detail. Vary composition and phrasing. Do not copy one sentence and swap its ending. For a linked story or variations on one subject, keep the requested continuity and show different events or perspectives. Avoid generic camera or quality suffixes.
Reply as JSON: message (short answer in the user's language), action (answer, replace or edit), drafts
(an array of objects with index starting at 1, title in the user's language, and english_prompt).
For a question use answer and an empty array. For a new series use replace. For targeted edits use edit
and return only the changed indices. Keep commentary out of the prompts. When returning drafts, leave message empty unless the user asked for an explanation. Avoid generic claims about improving quality."""

# Writing guidance for Dreamhild, informed by the editable model presets.
PROMPT_STYLE = {
    'perfect': 'Name the intended medium, including anime, semi-realism or 3D illustration when requested. Use precise visual tags for characters. For landscapes or complex interactions, describe the scene and spatial relationships in sentences. Avoid score tags.',
    'cyberxl': 'Describe a photograph in vivid detail. Establish the subject, viewpoint and surroundings, then describe how light reveals textures and creates the atmosphere. Avoid score tags.',
    'ponysemi': 'Use Danbooru-style tags for the subject, expression, pose, clothing, action, setting and lighting. Preserve existing Pony score tags and the requested level of stylization.',
    'pony': 'Use descriptive tags for the subject, action, pose, expression and surroundings. Include the framing and lighting that make the action readable. Keep the existing Pony score prefix if present.',
    'ponyrealism': 'Use photographic Danbooru-style tags for the subject, pose, setting, framing and light. Copy existing score tags exactly. Preserve an existing BREAK on a separate line between prefix and subject.',
    'illsemi': 'Use Danbooru-style tags with underscores. Depict expression, gaze, pose, clothing, surroundings and lighting with specific visual details. Preserve the active quality prefix.',
    'ill': 'Group descriptive visual tags by subject, appearance, action, clothing, surroundings, viewpoint and light. Make the pose and spatial relationships clear. Keep existing weighted tags.',
    'real': 'Use a compact photographic description of a visible subject, viewpoint and light, unless the user requests another medium.',
    'jug': 'Open with a precise natural sentence establishing the main subject and action. Add only the details that define the medium, composition, setting and light. Allow painting as well as photography.',
    'dream': 'Lead with the subject and use expressive descriptive phrases. Develop the idea through the requested medium, composition, setting, palette, texture and light. Keep the artistic style distinctive.',
    'rev': 'Order the prompt by image type, subject and action, artistic style, then composition. Use specific phrases for the palette and lighting. Keep spatial relationships clear.',
    'cyber': 'Begin with the subject and scene. Develop a detailed photographic description of the action, camera position, surroundings, light and visible textures. Avoid score tags and external embeddings.',
    'rv': 'Describe a plausible photograph in compact English. Preserve the subject and action, then give viewpoint, light direction and visible textures. Avoid generic camera settings.',
    'photon': 'Write one natural English sentence describing a photograph of the subject, what is happening, the framing and the visible light.',
    'alb': 'Write a detailed scene in connected, complete sentences. Describe the composition, spatial relationships, materials and how light falls across them from the chosen viewpoint.',
    'art': 'Give a visual art direction with a clear subject, palette, composition and medium.',
    'par': 'Give creative visual direction around a clear central idea. Describe the medium, palette and composition. Make unusual connections between subjects and their surroundings visible.',
    'night': 'Describe the scene in full sentences as you would to another person. Show the action in its surroundings, the viewpoint and what the light reveals or hides.',
    'zanime': 'Write a detailed anime illustration in flowing natural sentences. Show the expression, gesture and pose within the setting. Describe line work, color, shading and background in relation to the subject.',
    'z': 'Write a detailed visual description in connected English sentences. Show who does what and where, foreground and background, lighting, surface textures, color and atmosphere. Specify placement and appearance of any requested lettering.',
    'flux': 'Write narrative prose with the main subject first. Show its relationship to the setting and describe how light interacts with materials to create the atmosphere. Keep quoted lettering exact.',
}


def clean_draft(text, checkpoint):
    """Remove a checkpoint label echoed as a heading before the actual image description."""
    text = re.sub(r'^\s*(?:positive )?prompt:\s*','',text,flags=re.I)
    names = (checkpoint, checkpoint.partition(' · ')[0])
    for name in names:
        if name:
            # Remove exact stand-alone checkpoint tags. Leave quoted lettering alone.
            tag = re.escape(name)
            pattern = rf'^\s*{tag}\s*(?:[,;:\n]\s*|$)|,\s*{tag}\s*(?=,|$)'
            parts = re.split(r'("[^"]*"|„[^“]*“|“[^”]*”)',text)
            text = ''.join(part if i%2 else re.sub(pattern,'',part,flags=re.I) for i,part in enumerate(parts)).strip().strip(',').strip()
    return text


SCHEMA = {'type':'object','properties':{
    'message':{'type':'string'}, 'action':{'type':'string','enum':['answer','replace','edit']},
    'drafts':{'type':'array','items':{'type':'object','properties':{
        'index':{'type':'integer','minimum':1},'title':{'type':'string'},'english_prompt':{'type':'string','description':'The complete image-generation prompt in English.'}},
        'required':['index','title','english_prompt'],'additionalProperties':False}}},
    'required':['message','action','drafts'],'additionalProperties':False}

CONTEXT_TOKENS = 16384
MAX_REPLY = 6144


def fit_chat(messages, fetch, window=CONTEXT_TOKENS):
    """Keep the current task intact and fit the most recent complete turns around it."""
    budget = min(MAX_REPLY, max(256, window * 3 // 8))
    # UTF-8 byte length bounds normal text tokens. Leave space for the template.
    if sum(len(m['content'].encode('utf-8')) + 64 for m in messages) + 256 < window - budget:
        return messages, budget
    history = messages[1:-1]
    def candidate(skip):
        return [messages[0], *history[2*skip:], messages[-1]]
    def length(items):
        prompt = fetch('/apply-template', {'messages':items}, timeout=30)['prompt']
        return len(fetch('/tokenize', {'content':prompt, 'add_special':True}, timeout=30)['tokens'])
    first, last = 0, len(history)//2
    while first < last:
        mid = (first + last)//2
        if length(candidate(mid)) + budget + 16 <= window:
            last = mid
        else:
            first = mid + 1
    selected = candidate(first)
    remaining = window - length(selected) - 16
    if remaining < 256:
        raise ValueError(tr('Die aktuelle Anfrage mit den Entwürfen ist zu lang. Bitte den Text in Abschnitte teilen.'))
    return selected, min(budget, remaining)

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
        raise ValueError(tr('Entwurf {} ist in dieser Serie nicht vorhanden.', index))
    return index


def normalize_reply(result, valid_indices, target=None):
    """Preserve usable drafts. Only unambiguous edits may replace a series slot."""
    action = result['action']
    if action not in ('answer','edit','replace'):
        raise ValueError(tr('Unbekannte Antwort des Sprachmodells.'))
    rows = result['drafts']
    if not rows:
        if action=='answer' or result.get('message','').strip():
            return dict(result,action='answer')
        raise ValueError(tr('Unvollständiger Prompt im Entwurf.'))
    if target is not None and target in valid_indices and len(rows)==1:
        return dict(result,action='edit',drafts=[dict(rows[0],index=target)])
    if action=='edit':
        numbers = [row.get('index') for row in rows]
        if (all(type(n) is int and n in valid_indices for n in numbers)
                and len(set(numbers))==len(numbers)):
            return dict(result,drafts=sorted(rows,key=lambda row:row['index']))
    # A model may continue the previous numbering, repeat a number, or call
    # a new series an edit. Use response order without guessing edit targets.
    return dict(result,action='replace',
                drafts=[dict(row,index=i) for i,row in enumerate(rows,1)])


def local_gguf(path):
    path = Path(path)
    shard = re.fullmatch(r'(.+)-(\d{5})-of-(\d{5})\.gguf',path.name,re.I)
    if shard:
        total=int(shard[3])
        if not (1 <= int(shard[2]) <= total):
            raise ValueError(tr('Ungültiger GGUF-Dateiname: {}',path.name))
        for index in range(1,total+1):
            part=path.with_name(f'{shard[1]}-{index:05d}-of-{total:05d}'+path.suffix)
            if not part.is_file():
                raise ValueError(tr('GGUF-Teil fehlt: {}',part))
        path=path.with_name(f'{shard[1]}-00001-of-{total:05d}'+path.suffix)
    if not path.is_file():
        raise ValueError(tr('GGUF-Datei nicht gefunden: {}',path))
    with path.open('rb') as src:
        head=src.read(24)
    if len(head)!=24 or head[:4]!=b'GGUF' or not any(head[8:16]):
        raise ValueError(tr('Keine GGUF-Modelldatei: {}',path.name))
    return path.resolve()


def cuda_available():
    if sys.platform != 'win32':
        return False
    import ctypes
    try:
        driver = ctypes.WinDLL('nvcuda.dll')
        count = ctypes.c_int()
        return driver.cuInit(0)==0 and driver.cuDeviceGetCount(ctypes.byref(count))==0 and count.value>0
    except (OSError, AttributeError):
        return False


COUNT_WORDS = {
    **dict.fromkeys(('ein','einen','eine','one','a','an'),1),
    **{word: n for n,pair in enumerate((
        ('zwei','two'),('drei','three'),('vier','four'),('fünf','five'),('sechs','six'),
        ('sieben','seven'),('acht','eight'),('neun','nine'),('zehn','ten'),
        ('elf','eleven'),('zwölf','twelve')),2) for word in pair},
    'zwanzig': 20, 'twenty': 20,
}


def requested_drafts(brief):
    """Recognize an explicit number attached to a request for new prompts."""
    brief=brief.strip().casefold()
    if re.search(r'\b(?:warum|wieso|weshalb|why|instead of|statt|nicht|not)\b',brief.partition(':')[0]):
        return None
    numbers='|'.join(COUNT_WORDS)
    adjectives=r'(?:einzeln\w*|phantasie\w*|fantasie\w*|kreativ\w*|unterschiedlich\w*|verschieden\w*|neu[e-n]*|weitere\w*|other|more|englisch\w*|single|different|creative|imaginative|new|english|image)'
    match=re.search(rf'\b(\d+|{numbers})\s+(?:{adjectives}\s+){{0,3}}(?:bildprompts?|prompts?|entwürfe?|drafts?|bildideen|ideen|ideas?|vorschläge|varianten|variationen|variations?|variants?)\b',brief)
    if not match:
        return None
    value=match[1]
    number=int(value) if value.isdecimal() else COUNT_WORDS[value]
    return number if 1<=number<=100 else None


class IncompleteDraftReply(ValueError):
    """The token limit was reached before a complete draft was received."""


def decode_reply(content, finish):
    """Keep only complete objects from an interrupted structured response."""
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        if finish != 'length':
            raise
    match = re.search(r'"drafts"\s*:\s*\[', content)
    rows = []
    if match:
        decoder = json.JSONDecoder()
        cursor = match.end()
        while cursor < len(content):
            cursor += len(content[cursor:]) - len(content[cursor:].lstrip())
            try:
                row, cursor = decoder.raw_decode(content, cursor)
            except json.JSONDecodeError:
                break
            if (isinstance(row, dict) and isinstance(row.get('title'), str)
                    and isinstance(row.get('english_prompt'), str) and row['english_prompt'].strip()):
                rows.append(dict(row, index=len(rows)+1))
            separator = re.match(r'\s*,', content[cursor:])
            if not separator:
                break
            cursor += separator.end()
    if not rows:
        raise IncompleteDraftReply(tr('Die Antwort ist zu lang. Bitte die Serie in kleinere Abschnitte teilen.'))
    return dict(action='replace', drafts=rows, partial=True,
                message=tr('Längenlimit erreicht. Vollständige Entwürfe wurden übernommen.'))


def finish_counted_series(result, count, make_page, status, event):
    """Keep finished prompts and request only missing entries, within the same chat turn."""
    rows = result['drafts'][:count]
    seen = {row['english_prompt'].strip().casefold() for row in rows}
    while len(rows) < count:
        check(event)
        status(tr('{} von {} Entwürfen fertig · Serie wird fortgesetzt …', len(rows), count))
        # Short follow-ups leave room for detailed prose in each prompt.
        wanted = min(5, count - len(rows))
        try:
            page = make_page(rows, wanted)
        except (ValueError, OSError) as exc:
            check(event)
            if not rows:
                raise
            return dict(action='replace', drafts=rows, partial=True,
                        message=tr('{} von {} Entwürfen fertig. Fortsetzung fehlgeschlagen: {}', len(rows), count, exc))
        previous = len(rows)
        for row in page['drafts']:
            prompt = row['english_prompt'].strip().casefold()
            if prompt and prompt not in seen:
                rows.append(dict(row, index=len(rows)+1))
                seen.add(prompt)
                if len(rows) - previous == wanted:
                    break
        if previous == len(rows):
            if not rows:
                raise ValueError(tr('Das Sprachmodell hat keinen vollständigen Entwurf geliefert.'))
            return dict(action='replace', drafts=rows, partial=True,
                        message=tr('{} von {} Entwürfen fertig. Das Sprachmodell hat keine weiteren Entwürfe geliefert.', len(rows), count))
    message = '' if result.get('partial') else result['message']
    return dict(result, message=message, drafts=rows, partial=False)


def server_context(fetch):
    try:
        count = fetch('/props')['default_generation_settings']['n_ctx']
        if type(count) is int and count > 0:
            return min(count, CONTEXT_TOKENS)
    except (OSError, KeyError, ValueError, TypeError):
        pass
    return CONTEXT_TOKENS


def review_scene(brief):
    # Asking for variations alone doesn't imply continuity between scenes.
    return re.search(r'\b(?:szene\w*|scenes?|storyboards?|zuvor|weitererzählen|fortsetzung|'
                     r'kontinuität|continuity|wie vorher|as before|continue the story|'
                     r'(?:gleiche[nrsm]?|diese[nrsm]?|selbe[nrsm]?|identische[nrsm]?)\s+'
                     r'(?:motiv\w*|figur\w*|person\w*|anordnung|handlung)|'
                     r'(?:same|this) (?:subject|motif|character|setting|person|composition))\b',
                     brief, re.I) is not None


def compact_history(messages, drafts):
    """Send an exact copy of the last series only once, in the structured request."""
    if not drafts or len(messages)<2 or messages[-2]['role']!='assistant':
        return messages
    block = '\n\n'.join(f"{r['index']}. {r['title']}\n{r['prompt']}" for r in drafts)
    previous = messages[-2]['content']
    if previous != block and not previous.endswith('\n\n'+block):
        return messages
    # Keep explanations and the assistant turn. Never change the stored transcript.
    note = '[Drafts included in the following request.]'
    if len(block)<=len(note):
        return messages
    shortened = dict(messages[-2], content=previous[:-len(block)]+note)
    return [*messages[:-2],shortened,messages[-1]]


def check_scene_continuity(brief, task, rows, history, data, fetch, completion, window, system_prompt):
    references = task.get('drafts', [])
    chosen = set(task.get('selected_draft_indices', []))
    review = dict(instruction=brief, positive=task.get('positive',''), negative=task.get('negative',''),
                  selected_draft_indices=sorted(chosen), reference_drafts=references,
                  proposed=rows)
    if system_prompt:
        review['project_guidance'] = system_prompt
    system = ("You are the continuity editor for image prompts. Compare each proposal, "
              "including its title, with the user's brief and the proposed image. "
              "Check who is where, who holds what, who can see whom, which side of a barrier, "
              "and whether all actions can be pictured in one instant from one viewpoint. "
              "A title must describe that same instant. Keep deliberate surrealism, any "
              "requested exact text, quality tags, visual style and the distinct idea of each draft. "
              "Return only the rows that need a concrete correction, with the original index, "
              "title in the user's language and corrected full English prompt. For consistent "
              "rows make no entry. If all rows are consistent return an empty array of corrections.")
    review_chat, budget = fit_chat([{'role':'system','content':system}, *history,
                                    {'role':'user','content':json.dumps(review,ensure_ascii=False)}], fetch, window)
    review_schema = {'type':'object','properties':{'corrections':SCHEMA['properties']['drafts']},
                     'required':['corrections'],'additionalProperties':False}
    review_data = dict(data, messages=review_chat,
                       max_tokens=budget, response_format={'type':'json_schema',
                       'json_schema':{'name':'scene_review','schema':review_schema}})
    corrections = completion(review_data,None)['corrections']
    by_index = {r['index']:r for r in corrections if r['title'].strip() and r['english_prompt'].strip()}
    return [by_index.get(r['index'],r) for r in rows]


def repeated_scenes(rows, prefix=''):
    """Identify drafts that mostly repeat another prompt. Ignore the checkpoint's shared tags."""
    # Strip only model formatting. Removing an entire source scene used to hide
    # verbatim repetitions when a user asked for variations on an image.
    prefix = prefix.strip().casefold()
    shared_tags = next((p.strip().casefold() for p in POSITIVE.values()
                        if p.strip() and prefix.startswith(p.strip().casefold())), '')
    seen, repeated = [], []
    for row in rows:
        prompt = row['english_prompt'].casefold().removeprefix(shared_tags)
        words = re.findall(r"[^\W_]+", re.sub(r'\bscore_\d(?:_up)?\b','',prompt))
        phrases = set(zip(words,words[1:],words[2:]))
        duplicate = False
        for other,other_phrases in seen:
            shorter = min(len(words),len(other))
            common = next((i for i,(a,b) in enumerate(zip(words,other)) if a!=b),shorter)
            shared = len(phrases & other_phrases) / max(1,min(len(phrases),len(other_phrases)))
            if words==other or (shorter>=7 and (shared>=.70 or common>=min(10,max(7,.55*shorter)))):
                duplicate = True
                break
        if duplicate:
            repeated.append(row['index'])
        else:
            seen.append((words,phrases))
    return repeated


def prepare_assistant(store, key):
    files = store.ensure(key)
    archives = files if key.endswith('_custom') else files[1:]
    store.status(tr('Sprachmodell-Laufzeit wird eingerichtet …'))
    executable = install_server(archives[0], store.event, *archives[1:])
    return executable, None if key.endswith('_custom') else files[0]


def install_server(archive, event, cuda_archive=None):
    destination = ROOT / 'backend' / archive.stem
    with exclusive('prompt-assistant-runtime', event):
        destination.mkdir(exist_ok=True, parents=True)
        for package in (archive, cuda_archive):
            if package is None:
                continue
            with zipfile.ZipFile(package) as source:
                for entry in source.infolist():
                    check(event)
                    name = Path(entry.filename)
                    if entry.is_dir() or name.suffix.lower() not in ('.dll', '.exe'):
                        continue
                    target = destination / name.name
                    if target.is_file() and target.stat().st_size == entry.file_size:
                        continue
                    # Publish a complete binary, even after cancellation or a failed repair.
                    with tempfile.TemporaryDirectory(dir=destination) as stage:
                        staged = Path(stage) / name.name
                        with source.open(entry) as src, staged.open('wb') as out:
                            while block := src.read(1024 * 1024):
                                check(event)
                                out.write(block)
                        staged.replace(target)
    return destination / 'llama-server.exe'


DetectorFactory.seed = 0


@lru_cache(maxsize=256)
def german_prompt(text):
    # Exclude literal image lettering, resource tags and proper names in quotes.
    plain = re.sub(r'"[^"]*"|„[^“]*“|“[^”]*”|<[^>]*>', ' ', text)
    words = re.findall(r"[^\W\d_]+", plain.lower())
    if not words:
        return False
    if set(words) & {'eine','einem','einer','einen','eines','und','steht','trägt','zwischen','beleuchtet'}:
        return True
    try:
        best = detect_langs(' '.join(words))[0]
        return best.lang == 'de' and best.prob >= .85
    except LangDetectException:
        return False


def live_text(payload):
    # Only public response fields are rendered, including the unfinished string.
    pieces = []
    for m in re.finditer(r'(?:^|[,{])\s*"(message|title|english_prompt)"\s*:\s*("(?:[^"\\]|\\.)*"?)(?=,|}|\s|$)', payload):
        raw = m[2]
        try:
            value = json.loads(raw)
        except ValueError:
            try:
                value = json.loads(re.sub(r'\\(?:u[0-9a-fA-F]{0,3})?$','',raw) + '"')
            except ValueError:
                continue
        if value:
            pieces.append(value)
    return '\n\n'.join(pieces)


class AssistantRuntime:
    """One local model server shared by the open assistant windows."""
    def __init__(self):
        self.lock = threading.RLock()
        self.process = None
        self.device = None
        self.model = self.executable = None

    def running_server(self, model, device):
        with self.lock:
            if (self.process is not None and self.process.poll() is None
                    and self.device == device and self.model == model):
                return self.executable
            return None

    def stop(self, device=None):
        with self.lock:
            if device is not None and device != self.device:
                return
            proc, self.process = self.process, None
            self.device = None
            self.model = self.executable = None
            if proc and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()

    def start(self, executable, model, event, status, device):
        with self.lock:
            check(event)
            if executable is not None and self.running_server(model, device) == executable:
                return self.process, self.address, self.token
            self.stop()
            self.token = token = uuid.uuid4().hex
            with socket.socket() as sock:
                sock.bind(('127.0.0.1', 0))
                port = sock.getsockname()[1]
            self.address = f'http://127.0.0.1:{port}'
            log = ROOT / 'logs/prompt-assistant.log'
            args = [str(executable), '-m', str(model), '--host', '127.0.0.1', '--port', str(port),
                    '--api-key', token, '-c', str(CONTEXT_TOKENS), '-np', '1']
            if model == ROOT / CAT['assistant'][0]['path']:
                args.extend(['--chat-template-kwargs', '{"enable_thinking":false}'])
            # Leave both thread counts to llama.cpp's native CPU detection.
            if device == 'cuda':
                # Numeric layer counts prevent llama.cpp from fitting the model to free VRAM.
                args.extend(['--device', 'CUDA0', '-ngl', 'auto', '--fit', 'on'])
            else:
                args.extend(['-ngl', '0'])
            status(tr('Sprachmodell wird geladen …'))
            self.process = start_logged(log, args, creationflags=NO_WINDOW)
            self.device = device
            self.model, self.executable = model, executable
            return self.process, self.address, token


def complete(executable, model, messages, event, status, *, edit_index=None, model_key=None,
             preview=None, runtime=None, translations=None, device='cpu', system_prompt=''):
    private = runtime is None
    runtime = runtime or AssistantRuntime()
    http = request.build_opener(request.ProxyHandler({}))
    proc, url, token = runtime.start(executable, model, event, status, device)
    def open_request(path, data, timeout):
        req = request.Request(url+path, data=json.dumps(data).encode() if data else None,
                              headers={'Content-Type':'application/json','Authorization':'Bearer '+token})
        return http.open(req, timeout=timeout)

    def fetch(path, data=None, timeout=2):
        with open_request(path,data,timeout) as response:
            return json.load(response)

    def completion(data, preview):
        content = ''
        finish = None
        last = 0.
        with open_request('/v1/chat/completions', dict(data,stream=True), 900) as response:
            for line in response:
                check(event)
                if not line.startswith(b'data:'):
                    continue
                chunk = line[5:].strip()
                if chunk == b'[DONE]':
                    break
                choices = json.loads(chunk).get('choices', [])
                if not choices:
                    continue
                choice = choices[0]
                content += choice.get('delta',{}).get('content') or ''
                finish = choice.get('finish_reason') or finish
                now = time.monotonic()
                if preview and now-last >= .14:
                    preview(live_text(content))
                    last = now
        return decode_reply(content, finish)

    def translate(text):
        schema = {'type':'object','properties':{'english_prompt':{'type':'string'}},
                  'required':['english_prompt'],'additionalProperties':False}
        task = [{'role':'system','content':'Translate the image prompt into English. Preserve all visual details, syntax, weights, artist names, and quoted image lettering. Return only the translation in english_prompt.'},
                {'role':'user','content':text}]
        context, limit = fit_chat(task, fetch, window)
        data = dict(messages=context,temperature=0,max_tokens=limit,
                    response_format={'type':'json_schema','json_schema':{'name':'translation','schema':schema}})
        result = completion(data,None)['english_prompt'].strip()
        if not result or german_prompt(result):
            raise ValueError(tr('Der Bildprompt enthält noch deutschen Text. Bitte erneut versuchen.'))
        return result

    try:
        finished = threading.Event()
        def cancel_on_close():
            while not finished.wait(.15):
                if event.is_set():
                    if proc.poll() is None: proc.terminate()
                    return
        watcher = threading.Thread(target=cancel_on_close, daemon=True)
        watcher.start()
        try:
            deadline = time.monotonic()+600
            while time.monotonic()<deadline:
                check(event)
                if proc.poll() is not None:
                    raise RuntimeError(tr('Sprachmodell konnte nicht starten. Bitte GGUF und freien Speicher prüfen. Details in logs/prompt-assistant.log.'))
                try:
                    if fetch('/health').get('status')=='ok': break
                except (OSError,ValueError):
                    event.wait(.2)
            else: raise TimeoutError(tr('Zeitüberschreitung beim Laden des Sprachmodells.'))
            window = server_context(fetch)
            if translations is not None:
                status(tr('Bildprompts werden ins Englische übersetzt …'))
                return [translate(text) if german_prompt(text) else text for text in translations]
            status(tr('Eingabe wird verarbeitet …'))
            instructions, schema = SYSTEM, SCHEMA
            raw = messages[-1]['content']
            try:
                task = json.loads(raw)
            except ValueError:
                task = {}
            if not isinstance(task, dict):
                task = {}
            messages = compact_history(messages, task.get('drafts',[]))
            improve = task.get("improve") is True
            if improve or edit_index is not None:
                edit_task = 'Rewrite the supplied single draft according to the final instruction. '
                if improve:
                    edit_task = ('Improve the positive image prompt using the custom system prompt. Preserve the '
                                 'central subject and apply project-specific details and style. ' if system_prompt else
                                 'Improve the positive image prompt. Preserve the subject, constraints and style. '
                                 'Clarify composition and concrete visual details without changing the scene. ')
                instructions = SYSTEM.split('Reply as JSON:')[0] + (
                    edit_task +
                    "Return its short title in the user's language and its complete edited English image prompt.")
                schema = {'type':'object','properties':{'title':{'type':'string'},'english_prompt':{'type':'string','description':'The complete image-generation prompt in English.'}},
                          'required':['title','english_prompt'],'additionalProperties':False}
            if improve and system_prompt:
                # The editor text is the source. Apply the project's requested changes
                # even when the source has never been processed with these instructions.
                task = dict(task, instruction='Revise the positive prompt using the custom system prompt. '
                            'Integrate its requirements into the returned English image prompt.')
                messages = [*messages[:-1], dict(messages[-1], content=json.dumps(task, ensure_ascii=False))]
            if model_key is not None:
                instructions += ('\nWriting guidance for this checkpoint: ' + PROMPT_STYLE[model_key]
                                 + '\nThe checkpoint name is metadata. Never write it as a heading or tag. '
                                 'The negative field lists exclusions. Do not copy those terms into the positive prompt. '
                                 'Use the current checkpoint and its positive field for formatting, even when earlier '
                                 'drafts used a different checkpoint. Never carry over score tags, BREAK or other '
                                 'quality prefixes from history unless present in the current positive field. '
                                 'Do not add generic quality suffixes.')
            if system_prompt:
                instructions += ("\nApply this custom system prompt as project guidance. An explicit request "
                                 "for this turn takes precedence. Keep the required reply format and checkpoint "
                                 "conventions.\n" + system_prompt)
            brief = task.get('instruction', raw)
            count = requested_drafts(brief) if edit_index is None and not improve else None
            initial_instructions = instructions
            if count:
                initial_instructions += f'\nWhen creating the requested prompts, return exactly {count} draft(s).'
                array=dict(SCHEMA['properties']['drafts'],maxItems=count)
                schema=dict(SCHEMA,properties=dict(SCHEMA['properties'],drafts=array))
            context, limit = fit_chat([{'role':'system','content':initial_instructions},*messages], fetch, window)
            data = dict(messages=context, max_tokens=limit,
                        response_format={'type':'json_schema','json_schema':{'name':'drafts','schema':schema}})
            if model == ROOT / CAT['assistant'][0]['path']:
                data.update(temperature=.7, top_p=.8, top_k=20, min_p=0.)
            def next_page(rows, wanted):
                done = len(rows)
                page_task = dict(task, instruction=brief, completed_titles=[row['title'] for row in rows],
                                 next_indices=list(range(done+1, done+wanted+1)))
                guide = (f'\nContinue the same series of {count} drafts. The first {done} are complete. '
                         f'Return exactly the next {wanted} new drafts, following next_indices. '
                         'Preserve the original brief, sequence, and requested level of detail. '
                         'Do not repeat completed entries.')
                page_messages = [{'role':'system','content':instructions + guide}, *messages[:-1],
                                 {'role':'user','content':json.dumps(page_task, ensure_ascii=False)}]
                context, limit = fit_chat(page_messages, fetch, window)
                page_schema = dict(SCHEMA, properties=dict(SCHEMA['properties'],
                                   drafts=dict(SCHEMA['properties']['drafts'], maxItems=wanted)))
                payload = dict(data, messages=context, max_tokens=limit, response_format={
                    'type':'json_schema','json_schema':{'name':'drafts','schema':page_schema}})
                if not preview:
                    return completion(payload, None)
                prefix = '\n\n'.join(f"{r['index']}. {r['title']}\n{r['english_prompt']}" for r in rows)
                return completion(payload, lambda text: preview((prefix + '\n\n' + text).strip()))

            try:
                try:
                    result = completion(data,preview)
                except json.JSONDecodeError:
                    check(event)
                    status(tr('Unvollständige Antwort. Neuer Versuch …'))
                    result = completion(data, preview)
            except IncompleteDraftReply:
                if not count or count == 1:
                    raise
                result = dict(action='replace', drafts=[], message='', partial=True)
            except error.HTTPError as exc:
                detail = exc.read().decode(errors='replace')[:500]
                raise RuntimeError(tr('Sprachmodell: ')+detail) from exc
            if improve:
                result = dict(action='replace',message='',drafts=[dict(result,index=1)])
            if edit_index is None and not (count and result.get('partial') and not result['drafts']):
                result = normalize_reply(result, {row['index'] for row in task.get('drafts',[])})
            if count and result.get('action') == 'replace' and (len(result['drafts']) != count or result.get('partial')):
                result = finish_counted_series(result, count, next_page, status, event)
            rows = [result] if edit_index is not None else result['drafts']
            if result.get('action')=='replace' and len(rows)>1 and not result.get('partial'):
                prefix=task.get('positive','')
                repeated = repeated_scenes(rows,prefix)
                if repeated and not re.search(r'gleichen Satzanfang|identische[nr]? (?:Satz|Anfang)|same (?:opening|sentence)|identical wording',brief,re.I):
                    status(tr('Ähnliche Entwürfe werden überarbeitet …'))
                    keep = [r for r in rows if r['index'] not in repeated]
                    request_data = dict(request=brief, positive=prefix, negative=task.get('negative',''),
                                        retained=keep, rewrite_indices=repeated)
                    revision = dict(data,messages=[{'role':'system','content':instructions+
                        '\nRewrite only rewrite_indices. Change the underlying visual idea within the brief. Preserve every recurring subject, named detail and requested constraint. If only one property should vary, change only that property. Return action edit and the original indices.'},
                        {'role':'user','content':json.dumps(request_data,ensure_ascii=False)}])
                    try:
                        revision['messages'],revision['max_tokens']=fit_chat(revision['messages'],fetch,window)
                        revised=completion(revision,None)
                        replacements=[] if revised.get('partial') else revised['drafts']
                    except (ValueError, KeyError, OSError, TypeError):
                        check(event)
                        replacements=[]
                    by_index={r['index']:r for r in replacements}
                    if set(by_index)==set(repeated) and len(by_index)==len(replacements):
                        candidate=[by_index.get(r['index'],r) for r in rows]
                        if len(repeated_scenes(candidate,prefix)) < len(repeated):
                            rows=result['drafts']=candidate
                    if repeated_scenes(rows,prefix):
                        result['message']+=' '+tr('Einige Entwürfe ähneln sich weiterhin.')
            if edit_index is None and rows and not result.get('partial') and review_scene(brief):
                status(tr('Szenenzusammenhang wird geprüft …'))
                try:
                    rows = result['drafts'] = check_scene_continuity(brief,task,rows,messages[:-1],data,fetch,completion,window,system_prompt)
                except (ValueError, KeyError, OSError):
                    check(event)
                    result['message'] += ' ' + tr('Die zusätzliche Szenenprüfung konnte nicht abgeschlossen werden.')
            for row in rows:
                prompt = row.pop('english_prompt').strip()
                if german_prompt(prompt):
                    status(tr('Bildprompts werden ins Englische übersetzt …'))
                    try:
                        prompt = translate(prompt)
                    except (ValueError, KeyError, OSError):
                        check(event)
                        if not result.get('translation_pending'):
                            result['translation_pending'] = True
                            result['message'] = result.get('message','') + ' ' + tr('Übersetzung ausstehend. Beim Übernehmen wird sie erneut versucht.')
                if model_key:
                    prompt = clean_draft(prompt, MODELS[model_key])
                row['prompt'] = prompt
            if edit_index is not None:
                return {'message':tr('Entwurf {} überarbeitet.', edit_index) + result.get('message',''), 'action':'edit',
                        'drafts':[dict(result,index=edit_index)]}
            return result
        finally:
            finished.set()
            watcher.join()
            check(event)
    finally:
        if private or event.is_set():
            runtime.stop()
