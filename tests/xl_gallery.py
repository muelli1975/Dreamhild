"""Build the comparison plates from the actual ComfyUI results."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageStat
import base64,io,json,hashlib,csv,shutil

art=Path("artifacts")
out=Path("gallery")
out.mkdir(exist_ok=True)
subjects=['cinema','museum']
def plate(name,title,labels,patterns,sub):
    width=1120 if len(labels)==2 else 1624
    gap=12
    n=(width-48-gap*(len(labels)-1))//len(labels)
    im=Image.new('RGB',(width, 118+2*n+gap),'#151719')
    draw=ImageDraw.Draw(im)
    def font(sz,b=False):
        fonts=sorted(Path("/usr/share/fonts").rglob("DejaVuSans"+("-Bold" if b else "")+".ttf"))
        return ImageFont.truetype(str(fonts[0]),sz) if fonts else ImageFont.load_default(size=sz)
    draw.text((24,16),title,fill='white',font=font(27,True))
    draw.text((width-24,22),sub,fill='#c9c6bf',anchor='ra',font=font(17))
    for col,(label,pattern) in enumerate(zip(labels,patterns,strict=True)):
        x=24+(n+gap)*col
        draw.text((x,59),label,fill='#f6d290',font=font(20,True))
        for row,subject in enumerate(subjects):
            path=art/(pattern.format(subject)+'.png')
            with Image.open(path) as pic:
                prompt=json.loads(pic.info['prompt'])
                assert prompt['6']['inputs']['seed']==[387,990][row]
                assert ImageStat.Stat(pic.convert('L')).stddev[0]>2
                im.paste(pic.resize((n,n),Image.Resampling.LANCZOS),(x,94+row*(n+gap)))
    im.save(out/f"Dreamhild-{name}.png")
    if name in ('Base','Hires'):
        # Provide a small inline preview to inspect in clients without zip support.
        buf=io.BytesIO()
        im.thumbnail((980,920))
        im.save(buf,format="JPEG",quality=81,optimize=True)
        preview=base64.b64encode(buf.getvalue()).decode()
        print('Preview',name,len(preview))
        for i in range(0,len(preview),5000):
            print(f"PLATE_{name}_{i:06d}={preview[i:i+5000]}")
labels=['DreamShaper XL · Alpha 2','DreamShaper 8','Art Universe 8','DreamShaper XL · Lightning']
base=['base-alpha-{}-plain/base','dream-{}-plain/base','base-art-{}-plain/base','lightning-{}-sde/base']
plate('Base','Grundbilder',labels,base,'Gleicher Prompt und Seed je Motiv')
