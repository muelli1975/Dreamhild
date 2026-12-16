"""Start each test in a new interpreter, just like restarting the portable app."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import subprocess
import sys
import tkinter as tk

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import App, MODELS, PROCEDURES, UPSCALERS
from dreamhild_workflows import LATENT
from preset_files import CPU_PRESETS, copy_bundled_presets
from prompting import START_PROMPT
from storage import CPU, NVIDIA, AMD, COMPUTE_DEVICES, RUNTIMES

positive='  score_9, (a lighthouse:0.9)\nBREAK\n  '
negative='  (blur:1.2), another line\n'*60
sequence=(NVIDIA, CPU, AMD, CPU, NVIDIA)


def review(folder,index):
    current=sequence[index]
    if index == 0:
        copy_bundled_presets(Path(__file__).resolve().parents[1] / 'presets', folder / 'presets')
    with patch('app.ROOT',folder), patch('prompt_assistant.ROOT',folder):
        win=tk.Tk()
        app=App(win)
        win.geometry('760x510')
        win.update()
        assert current==app.active_compute==app.engine.compute==app.compute.get()
        assert app.runtime_key==RUNTIMES[current]
        if index==0:
            assert app.state() == dict(app.model_defaults(), model=MODELS['jug'], size='1216 × 832',
                                       method=PROCEDURES[0], height='2160 px Höhe', seed='', prompt=START_PROMPT, negative='')
            assert app.state() == app.presets['Standard']
            menu, choice = app.profile_menu.choices['Standard']
            menu.invoke(choice)
            win.update()
            assert app.profile.get() == 'Standard' and app.state() == app.presets['Standard']
            assert app.output_height() == 0
            app.method.set(LATENT)
            assert app.output_height() == 2160 and app.upbox.instate(['!disabled'])
            app.put_text(app.prompt,positive)
            app.put_text(app.negative,negative)
            app.method.set(PROCEDURES[1])
            app.up.set(UPSCALERS['remacri'])
            app.final_up.set(UPSCALERS['vosr'])
            app.height.set('1080 px Höhe')
        elif index==1:
            assert app.method.get()==PROCEDURES[0]
            app.height.set('2160 px Höhe')
            app.up.set(UPSCALERS['ultra'])
            previous = app.state()
            for name, output_height in zip(CPU_PRESETS, (0, 2160)):
                menu, choice = app.profile_menu.choices[name]
                menu.invoke(choice)
                win.update()
                assert app.profile.get() == name
                assert app.state() == app.presets[name]
                assert app.output_height() == output_height
                assert app.active_compute == app.engine.compute == CPU
            app.restore(previous)
            win.update()
        elif current==CPU:
            assert app.method.get()==PROCEDURES[0] and app.up.get()==UPSCALERS['ultra']
        else:
            assert app.method.get()==PROCEDURES[1] and app.up.get()==UPSCALERS['remacri']
            assert app.final_up.get()==UPSCALERS['vosr'] and app.height.get()=='1080 px Höhe'
        for lang in ('de','en'):
            app.change_language(lang)
            win.update()
            assert app.language_button.winfo_rootx()+app.language_button.winfo_width()<=win.winfo_rootx()+win.winfo_width()
            assert app.compute_button.winfo_x()<app.profilebox.winfo_x()
            assert '↻' not in app.compute_button.cget('text')
            assert ('experimentell' if lang=='de' else 'experimental') in app.compute_menu.entrycget(1,'label')
        assert app.state()['prompt']==positive and app.state()['negative']==negative
        key='flux' if index==0 else 'illsemi'
        menu,i=app.model_menu.choices[MODELS[key]]
        menu.invoke(i)
        win.update()
        assert app.state()['prompt']==positive and app.state()['negative']==negative
        if index==1:
            app.glasses_check.toggle()
            assert app.glasses.get()
            with patch('app.simpledialog.askstring',return_value='3D'):
                app.save_profile()
                app.save_profile(prompt_only=True)
            assert app.presets['3D']['glasses'] is True
            assert 'glasses' not in app.prompt_presets['3D']
        elif index==2:
            assert app.glasses.get() and app.presets['3D']['glasses'] is True
            current_settings=app.state()
            app.glasses_check.toggle()
            app.apply_prompt_pair(app.prompt_presets['3D'])
            assert not app.glasses.get()
            app.profile.set('3D')
            app.apply_profile()
            assert app.glasses.get()
            app.restore(current_settings)
        if index+1<len(sequence):
            with patch('app.messagebox.showinfo') as info:
                app.compute_menu.invoke(tuple(COMPUTE_DEVICES).index(sequence[index+1]))
                info.assert_called_once()
            assert '↻' in app.compute_button.cget('text')
            assert app.active_compute==app.engine.compute==current
        assert app.persist()
        app.close()


if __name__=='__main__':
    if len(sys.argv)>1:
        review(Path(sys.argv[1]),int(sys.argv[2]))
    else:
        with TemporaryDirectory() as tmp:
            for index in range(len(sequence)):
                subprocess.run([sys.executable,__file__,tmp,str(index)],check=True,timeout=40)
        print('Five device starts with shared prompts and separate output settings passed.')
