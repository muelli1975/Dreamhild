"""Check the real local model stream in the compact Windows assistant window."""
import json
from urllib import request
from pathlib import Path
import sys
import tkinter as tk
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import App
from assistant_backend import prepare_assistant
from dreamhild_workflows import MODELS
from storage import Store


def check_stream(root, app, model):
    app.model.set(MODELS[model])
    app.change_model()
    chat = app.assistant
    assert chat.model_key == model
    count = len(chat.messages)
    if model == 'art':
        chat.entry.insert('1.0', 'Wie kann ich eine nächtliche Zugfahrt in einem Gemälde '
                          'darstellen? Sprich mich direkt an und erkläre mir Licht und Komposition in vier Sätzen im Chat.')
        chat.send()
    elif model == 'night':
        app.put_text(app.prompt, 'A night train crosses a lake on a high bridge at dawn. '
                     'The first daylight reflects in the misty water.')
        chat.send(improve=True)
    else:
        chat.entry.insert('1.0', 'Erstelle einen Bildprompt als neuen Entwurf. Eine Reisende '
                          'sieht aus dem Zugfenster, unten leuchtet ein See im Morgenlicht.')
        chat.send()
    assert chat.working
    last = ''
    changes = scrolled = 0
    start = monotonic()
    while chat.working:
        root.after(40, root.quit)
        root.mainloop()
        if chat.live and chat.live != last:
            last = chat.live
            root.update_idletasks()
            changes += 1
            top, bottom = chat.chat.yview()
            scrolled += int(top > 0)
            # Tk can still be recalculating the scrollbar fraction after wrapping.
            line = chat.chat.dlineinfo('end-1c')
            assert line and line[1] + line[3] <= chat.chat.winfo_height(), (model, top, bottom, line)
        assert monotonic() - start < 360, chat.status.get()
    root.update_idletasks()
    assert len(chat.messages) == count + 2, (model, chat.status.get(), last)
    answer = chat.messages[-1]
    print(ascii(answer['content']), flush=True)
    assert answer['role'] == 'assistant' and answer['content'].strip()
    if model == 'night':
        assert chat.turns[-1].get('items'), chat.status.get()
        assert 'compass' in chat.drafts[chat.latest[0]][1].casefold(), chat.drafts[chat.latest[0]]
    assert chat.chat.yview()[1] == 1 and chat.chat.dlineinfo('end-1c')
    assert changes > 1, changes
    print(MODELS[model], changes, 'live updates,', scrolled, 'after scrolling.', flush=True)
    return scrolled


def check_long_series(root, chat):
    # Reproduce a length stop on a real model without 20 long drafts on a CPU runner.
    http_request = request.Request
    limits = []
    def limit_first_reply(url, data=None, **options):
        if url.endswith('/v1/chat/completions'):
            body = json.loads(data)
            if not limits:
                body['max_tokens'] = 320
            limits.append(body['max_tokens'])
            data = json.dumps(body).encode()
        return http_request(url, data=data, **options)

    chat.entry.insert('1.0','Erstelle 20 Bildprompts zu unterschiedlichen Alltagsgegenständen. '
                            'Pro Motiv einen englischen Satz mit einer konkreten Farbe und einem Material.')
    with patch('assistant_backend.request.Request', side_effect=limit_first_reply):
        chat.send()
        assert chat.working
        start = monotonic()
        while chat.working:
            root.after(100, root.quit)
            root.mainloop()
            assert monotonic() - start < 1000, chat.status.get()
    assert len(limits) >= 2 and limits[0] == 320, limits
    assert len(chat.messages) == 2 and len(chat.active) == 20, (chat.status.get(), len(chat.active))
    assert [i for i, _ in chat.turns[-1]['items']] == list(range(1,21))
    assert len({chat.drafts[i][1].casefold() for i in chat.active}) == 20
    print(f'20 complete prompts in one chat turn, {len(limits)} model calls.', flush=True)


def main():
    language_model = 'gemma' if '--gemma' in sys.argv else 'qwen'
    with TemporaryDirectory() as temp, patch('app.ROOT', Path(temp)), \
            patch('tkinter.messagebox._show', side_effect=AssertionError('Unexpected dialog')):
        root = tk.Tk()
        app = App(root)
        app.assistant_device = 'CPU'
        app.set_assistant_model(language_model)
        prepare_assistant(Store(lambda msg: None, Event()), app.assistant_bundle())
        with patch('prompt_assistant.ROOT', Path(temp)):
            app.open_assistant()
        app.assistant.geometry('480x420')
        root.update()
        try:
            if '--series' in sys.argv:
                check_long_series(root, app.assistant)
                return
            project = Path(temp) / 'project.txt'
            project.write_text('For image drafts in this project, include a visible brass compass. '
                               'Use the English word compass in each image draft.', encoding='utf-8')
            app.assistant.choose_system_prompt(project, True)
            cases = ('art', 'night') if language_model == 'gemma' else ('art', 'night', 'illsemi')
            assert sum(check_stream(root, app, key) for key in cases) > 0
        finally:
            app.assistant.shutdown()
            app.assistant_runtime.stop()
            root.destroy()


if __name__ == '__main__':
    main()
