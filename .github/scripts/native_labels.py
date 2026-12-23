from pathlib import Path
import sys
def update_app(s):
 return (s.replace("value=METHOD_NAMES[self.method.get()]","value=tr(METHOD_NAMES[self.method.get()])")
 .replace("self.method_display.set(METHOD_NAMES[self.method.get()])","self.method_display.set(tr(METHOD_NAMES[self.method.get()]))")
 .replace("menu.add_choice(METHOD_NAMES[method],method","menu.add_choice(tr(METHOD_NAMES[method]),method")
 .replace("        menu = self.method_menu\n        self.method_hints.hide()", "        menu = self.method_menu\n        self.method_display.set(tr(METHOD_NAMES[self.method.get()]))\n        self.method_hints.hide()")
 .replace("label = METHOD_NAMES.get(method, method)", "label = tr(METHOD_NAMES.get(method, method))")
 .replace("tr('{} wird vorbereitet …', METHOD_NAMES[method])", "tr('{} wird vorbereitet …', tr(METHOD_NAMES[method]))"))
def apply(root,v):
 def change(file,a,b):
  path=root/file
  s=path.read_text(encoding='utf-8')
  assert a in s,(file,a)
  path.write_text(s.replace(a,b),encoding='utf-8')
 if v=='1.0':
  p=root/'app.py'
  p.write_text(update_app(p.read_text(encoding='utf-8')),encoding='utf-8')
  change('assets/english.json','  "Upscale": "Upscale",','  "Skalieren": "Resize",')
 else:
  change('app.py',"tr('Nur skalieren')","tr('Skalieren')")
  change('assets/english.json','  "Nur skalieren": "Resize only",\n','')
if __name__=='__main__':
 apply(Path(sys.argv[1]),sys.argv[2])
