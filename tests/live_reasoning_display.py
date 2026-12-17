from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys
import tkinter as tk
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import App
from assistant_backend import with_reasoning

with TemporaryDirectory() as temp, patch('app.ROOT',Path(temp)), patch('prompt_assistant.ROOT',Path(temp)):
    win = tk.Tk()
    app = App(win)
    app.open_assistant()
    ui = app.assistant
    ui.pending_message = {'content':json.dumps({'instruction':'Test'})}
    sample = 'Testtext.'
    draft = 'A blue train at the station.'
    for lang in ('de','en'):
        app.change_language(lang)
        ui.draw_live(with_reasoning(sample,''))
        assert sample in ui.chat.get('live_start','end-1c')
        ui.draw_live('')
    ui.events.put(('reply',dict(action='replace',reasoning=sample,message='OK',
                                drafts=[dict(index=1,title='Zug',prompt=draft)])))
    win.after(150,win.quit)
    win.mainloop()
    ui.shutdown()
    app.assistant = None
    app.open_assistant()
    ui = app.assistant
    for lang in ('de','en'):
        app.change_language(lang)
        for size in ('480x420','820x680'):
            ui.geometry(size)
            win.update()
            rendered = ui.chat.get('1.0','end-1c')
            assert with_reasoning(sample,'OK') in rendered and draft in rendered
            assert sample in ui.transcript() and sample not in ui.messages[-1]['content']
            assert ui.drafts[0][1] == draft
    ui.shutdown()
    win.destroy()
print('Verified live text, saved transcript, model context and draft in both languages and sizes.')
