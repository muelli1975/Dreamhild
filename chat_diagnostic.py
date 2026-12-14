"""Exercise the packaged Windows chat across new process starts, including an interrupted request."""
import faulthandler
import json
from pathlib import Path
import sys
import time
import tkinter as tk
from threading import Event
from unittest.mock import patch
import traceback

from app import App
from assistant_backend import prepare_assistant
from storage import ROOT, Store

QUESTION = 'Wie wirkt das Licht im geschlossenen Kino? Antworte in zwei Sätzen auf Deutsch.'
DRAFT = 'Beschreibe eine verregnete Straße vor einem Kino als einzelnen Bildprompt.'
INTERRUPTED = 'Erzähle mir etwas über Licht und Schatten.'


def run(model, phase):
    root = tk.Tk()
    errors = []

    def callback_error(exc, value, tb):
        traceback.print_exception(exc, value, tb)
        errors.append(str(value))

    root.report_callback_exception = callback_error
    app = App(root)
    app.assistant_device = 'CPU'
    app.set_assistant_model(model)
    if phase == 'prepare':
        prepare_assistant(Store(lambda msg: None, Event()), app.assistant_bundle())
    app.open_assistant()
    chat = app.assistant
    chat.geometry('480x420')
    root.update()

    def tick():
        root.after(45, root.quit)
        root.mainloop()
        assert not errors, errors

    def send(text, keyboard):
        if not chat.entry.get('1.0', 'end-1c'):
            chat.entry.insert('1.0', text)
        assert chat.entry.get('1.0', 'end-1c') == text
        chat.entry.focus_force()
        tick()
        if keyboard:
            chat.entry.event_generate('<Return>')
        else:
            chat.send_button.invoke()
        assert chat.working, chat.status.get()
        state = json.loads(chat.session_path.read_text(encoding='utf-8'))
        assert state['turns'][-1]['body'] == text and state['entry'] == ''

    def wait_for_reply():
        limit = time.monotonic() + 330
        while chat.working and time.monotonic() < limit:
            tick()
        assert not chat.working and chat.turns[-1]['speaker']=='Prompt-Assistent', chat.status.get()
        assert chat.turns[-1]['body'].strip() and chat.chat.dlineinfo('end-1c')
        assert not errors
        print(len(chat.turns), 'turns,', len(chat.drafts), 'drafts', flush=True)

    def simulate(*args, **kwargs):
        kwargs['preview']('Eine nächtliche Straßenszene')
        return dict(action='replace', message='Ein neuer Entwurf.', drafts=[
            dict(index=1, title='Kino im Regen', prompt='An old cinema at night with rain on the pavement.')])

    if phase == 'cuda-path':
        from storage import NVIDIA
        from threading import get_ident
        app.active_compute = NVIDIA
        app.assistant_device = 'NVIDIA (CUDA)'
        main_id = get_ident()
        def slow_stop():
            assert get_ident() != main_id
            time.sleep(2.5)
        def slow_load(*args, **kwargs):
            assert get_ident() != main_id
            assert kwargs['device'] == 'cuda'
            time.sleep(2.5)
            return simulate(*args, **kwargs)
        with patch('prompt_assistant.complete', slow_load), patch('prompt_assistant.available_path', return_value=True), \
                patch('prompt_assistant.prepare_assistant', return_value=(None,None)), patch.object(app.engine, 'stop', slow_stop):
            for target_size in (0, 40, 160, 350):
                while len(chat.drafts) < target_size:
                    idx = len(chat.drafts)
                    chat.drafts.append((f'Entwurf {idx}', 'A night train in the rain. ' * 14))
                    chat.turns.append(dict(speaker='Prompt-Assistent', body=chat.drafts[-1][1], intro='Test',items=[[1,idx]],series=[idx]))
                chat.redraw_chat()
                tick()
                heartbeats = []
                def beat():
                    heartbeats.append(time.monotonic())
                    timer[0] = root.after(100, beat)
                timer = [None]
                beat()
                start = time.monotonic()
                send(DRAFT, True)
                duration = time.monotonic()-start
                wait_for_reply()
                tick()
                root.after_cancel(timer[0])
                heartbeats.append(time.monotonic())
                gap = max(b-a for a,b in zip(heartbeats,heartbeats[1:]))
                print('METRIC',target_size, 'entry delay', round(duration,3), 'max UI delay', round(gap,3), 'ticks',len(heartbeats))
                assert len(heartbeats) > 15
    elif phase == 'prepare':
        chat.entry.insert('1.0', QUESTION)
        root.after(950, root.quit)
        root.mainloop()
        assert json.loads(chat.session_path.read_text(encoding='utf-8'))['entry'] == QUESTION
    elif phase == 'real':
        assert chat.entry.get('1.0','end-1c') == QUESTION
        send(QUESTION, True)
        wait_for_reply()
        send(DRAFT, False)
        wait_for_reply()
        assert chat.drafts
    elif phase == 'stress':
        assert len(chat.turns)==4 and chat.drafts
        with patch('prompt_assistant.complete', simulate), patch('prompt_assistant.prepare_assistant', return_value=(None,None)):
            for i in range(35):
                send(DRAFT, i%2 == 0)
                wait_for_reply()
                if i%7 == 0:
                    chat.close()
                    tick()
                    app.open_assistant()
                    tick()
            send(INTERRUPTED, True)
            # End the test process before poll() receives the simulated result.
            # The next start must be able to read the just-saved transcript.
            return
    else:
        assert len(chat.turns)==75 and chat.turns[-1]['body']==INTERRUPTED
        with patch('prompt_assistant.complete', simulate), patch('prompt_assistant.prepare_assistant', return_value=(None,None)):
            send(DRAFT, False)
            wait_for_reply()
    app.close()
    assert not errors


if __name__ == '__main__':
    with open(ROOT / 'chat-test.log','a',encoding='utf-8',buffering=1) as log:
        sys.stdout = sys.stderr = log
        faulthandler.enable(log)
        faulthandler.dump_traceback_later(420, file=log, exit=True)
        try:
            print('Start', sys.argv[1:])
            with patch('tkinter.messagebox._show', side_effect=AssertionError('Unexpected dialog')):
                run(*sys.argv[1:])
            print('Passed', sys.argv[1:])
        except BaseException:
            traceback.print_exc()
            sys.exit(1)
        finally:
            faulthandler.cancel_dump_traceback_later()
            faulthandler.disable()
