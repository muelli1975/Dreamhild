"""Check the real local model stream in the compact Windows assistant window."""
from pathlib import Path
import sys
import tkinter as tk
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src/dreamhild'))
from app import App
from assistant_backend import prepare_assistant, draft_announcement
from dreamhild_workflows import MODELS
from storage import Store


def check_translation(root, app):
    from language import tr
    from assistant_backend import german_prompt
    before = app.state()
    source = 'Eine rote Blume, (weiches Licht:1.3), ein Schild mit der Aufschrift "Geschlossen"'
    app.set_prompt_pair(source, 'watermark')
    expected = app.state()
    assistant = app.assistant
    history = list(assistant.messages), list(assistant.drafts), list(assistant.turns)
    app.prompts_menu.invoke(tr('Prompt übersetzen'))
    assert assistant.working and not assistant.winfo_viewable()
    start = monotonic()
    while assistant.working:
        root.after(40, root.quit)
        root.mainloop()
        assert not assistant.winfo_viewable()
        assert monotonic() - start < 360, app.status.get()
    result = app.prompt.get('1.0','end-1c')
    print('Explicit translation:', ascii(result), flush=True)
    assert app.status.get() == tr('Prompt übersetzt.'), app.status.get()
    assert result != source and not german_prompt(result)
    lower = result.casefold()
    assert 'red' in lower and 'flower' in lower and '1.3' in result and 'Geschlossen' in result, result
    assert app.state() == dict(expected, prompt=result)
    assert (assistant.messages, assistant.drafts, assistant.turns) == history
    app.set_prompt_pair(before['prompt'], before['negative'])


def check_stream(root, app, model, *, short_brief=False):
    app.model.set(MODELS[model])
    app.change_model()
    chat = app.assistant
    assert chat.model_key == model
    count = len(chat.messages)
    if short_brief:
        chat.entry.insert('1.0', 'Ein Leuchtturm im Morgennebel')
        chat.send()
    elif model == 'art':
        chat.entry.insert('1.0', 'Wie kann ich eine nächtliche Zugfahrt in einem Gemälde '
                          'darstellen? Sprich mich direkt an und erkläre mir Licht und Komposition in vier Sätzen im Chat.')
        chat.send()
    elif model == 'night':
        app.put_text(app.prompt, 'A night train crosses a lake on a high bridge at dawn. '
                     'The first daylight reflects in the misty water.')
        chat.send(improve=True)
    elif model == 'jug':
        chat.entry.insert('1.0', 'Entwerfe mir bitte eine detaillierte Szene in einem nächtlichen Wald mit einer '
                          'wundervollen Fee, die umgeben von leuchtenden Pilzen und Glühwürmchen ist. '
                          'Alles ist zauberhaft in Komplementärfarben getaucht.')
        chat.send()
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
    if model != 'art':
        items = chat.turns[-1].get('items', [])
        if short_brief and not items:
            # Clarification is a legitimate conversational reply; an empty
            # promise of a draft is not.
            assert '?' in answer['content'] and not draft_announcement(answer['content'])[0], answer
        else:
            # An open image brief may yield any number of useful drafts.
            # The explicit single-draft requests must still return one.
            if not short_brief:
                assert len(items) == 1, (model, items, answer)
            assert items and all(chat.drafts[item[1]][1].strip() for item in items), (model, items, answer)
    if model == 'night':
        assert 'compass' in chat.drafts[chat.latest[0]][1].casefold(), chat.drafts[chat.latest[0]]
    assert chat.chat.yview()[1] == 1 and chat.chat.dlineinfo('end-1c')
    assert changes > 1, changes
    print(MODELS[model], changes, 'live updates,', scrolled, 'after scrolling.', flush=True)
    return scrolled


def main():
    language_model = 'gemma' if '--gemma' in sys.argv else 'qwen'
    with TemporaryDirectory() as temp, patch('app.ROOT', Path(temp)), \
            patch('app_dialogs.ActionDialog', side_effect=AssertionError('Unexpected dialog')):
        root = tk.Tk()
        app = App(root)
        app.assistant_device = 'CPU'
        app.set_assistant_model(language_model)
        prepare_assistant(Store(lambda msg: None, Event()), app.assistant_bundle())
        with patch('prompt_assistant.ROOT', Path(temp)):
            app.get_assistant()
        app.assistant.geometry('480x420')
        root.update()
        try:
            check_translation(root, app)
            app.open_assistant()
            root.update()
            check_stream(root, app, 'qwen2512', short_brief=True)
            if language_model == 'qwen':
                check_stream(root, app, 'jug')
            project = Path(temp) / 'project.txt'
            project.write_text('For image drafts in this project, include a visible brass compass. '
                               'Use the English word compass in each image draft.', encoding='utf-8')
            app.assistant.choose_system_prompt(project, True)
            cases = ('art', 'night') if language_model == 'gemma' else ('art', 'night', 'illsemi')
            assert sum(check_stream(root, app, key) for key in cases) > 0
            if language_model == 'gemma':
                app.assistant.choose_model('qwen')
                prepare_assistant(Store(lambda msg: None, Event()), app.assistant_bundle())
                check_stream(root, app, 'jug')
        finally:
            app.assistant.shutdown()
            app.assistant_runtime.stop()
            root.destroy()


if __name__ == '__main__':
    main()
