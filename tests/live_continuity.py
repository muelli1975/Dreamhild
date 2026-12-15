"""Count real Dreamhild completions for scenes, variants and an explicit continuation."""
import json
from pathlib import Path
import sys
from threading import Event
from time import monotonic
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import assistant_backend as backend
from storage import Store

model = sys.argv[1]
event = Event()
key = {"qwen": "assistant", "gemma": "assistant_gemma"}[model]
executable, weights = backend.prepare_assistant(Store(lambda _: None, event), key)
print("WEIGHTS", weights.name, flush=True)
runtime = backend.AssistantRuntime()
first = None
failures = []
normal = ("Entwirf eine Szene: Eine Uhrmacherin wartet nachts vor einem geschlossenen Kino. "
          "In der Hand hält sie einen Messingschlüssel. Ein kurzer Bildprompt.")
variants = ("Entwirf drei Varianten derselben Szene: Eine Uhrmacherin im grauen Mantel vor einem Kino. "
            "Zeige dieselbe Person einmal in warmem Laternenlicht, einmal im Blitzlicht eines Gewitters "
            "und einmal im blauen Morgenlicht. Je ein kurzer Bildprompt.")
follow = ("Setze die vorige Szene fort. Die Uhrmacherin schließt die Kinotür mit ihrem "
          "Messingschlüssel auf. Schreibe einen kurzen Bildprompt.")
try:
    for case, brief, count, expected in (
        ("scene", normal, 1, ["drafts"]),
        ("variants", variants, 3, ["drafts"]),
        ("continuation", follow, 1, ["drafts", "scene_review"]),
    ):
        task = dict(checkpoint=backend.MODELS["jug"], positive="", negative="", instruction=brief, drafts=[])
        history = []
        if case == "continuation":
            if not first:
                raise RuntimeError("Missing real first scene for continuation")
            task["drafts"] = first["drafts"]
            task["selected_draft_indices"] = [1]
            history = [dict(role="user", content=normal), dict(role="assistant", content="\n\n".join(
                f"{r['index']}. {r['title']}\n{r['prompt']}" for r in first["drafts"]))]
        messages = [*history, dict(role="user", content=json.dumps(task, ensure_ascii=False))]
        calls, stages = [], []
        real_request = backend.request.Request
        def observed_request(url, data=None, **kwargs):
            if url.endswith("/v1/chat/completions"):
                calls.append(json.loads(data)["response_format"]["json_schema"]["name"])
            return real_request(url, data=data, **kwargs)
        start = monotonic()
        try:
            with patch.object(backend.request, "Request", observed_request):
                reply = backend.complete(executable, weights, messages, event, stages.append,
                                         model_key="jug", runtime=runtime, device="cpu")
            if case == "scene":
                first = reply
            drafts = reply["drafts"]
            ok = (calls == expected and len(drafts) == count and all(d["prompt"].strip() for d in drafts)
                  and not reply.get("partial") and not reply.get("translation_pending")
                  and "nicht abgeschlossen" not in reply["message"])
            print("OBSERVED", json.dumps(dict(model=model, case=case, calls=calls, stages=stages,
                  drafts=drafts, message=reply["message"], seconds=round(monotonic()-start,1), ok=ok)), flush=True)
            if not ok:
                failures.append(case)
        except Exception as exc:
            print("ERROR", case, calls, repr(exc), flush=True)
            failures.append(case)
finally:
    runtime.stop()
if failures:
    raise SystemExit("Failed: " + ", ".join(failures))
