"""Apply only the three header menus and their smoke check to the verified Unix package."""
import sys
from pathlib import Path

target = Path(sys.argv[1])
installed = target.read_text(encoding="utf-8")
source = Path("app.py").read_text(encoding="utf-8")
def block(s, start, end):
    assert s.count(start) == 1, start
    i = s.index(start)
    return s[i:s.index(end,i)]

for old, start, end in [
    ("        self.profilebox=ttk.Menubutton(header,", "        # RestoRenate header sizing", "        options=dict("),
    ("        self.compute_button=ttk.Menubutton(header,", "        self.compute_button=ttk.Menubutton(header,", "        self.compute_menu="),
    ("        self.language_button = ttk.Menubutton(header,", "        self.language_button = ttk.Menubutton(header,", "        self.controls.append((self.language_button"),
]:
    installed = installed.replace(block(installed,old,end), block(source,start,end), 1)
smoke = "        def smoke():\n"
assert installed.count(smoke) == 1
installed = installed.replace(smoke, block(source,smoke,"            from looks import Look, apply_look"),1)
compile(installed,str(target),"exec")
target.write_text(installed,encoding="utf-8")
