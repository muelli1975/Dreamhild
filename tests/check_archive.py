from zipfile import ZipFile
from pathlib import Path
import hashlib, sys
base=Path('.')
from storage import CAT
catalog={s["path"]:s for specs in CAT.values() for s in specs if s['path'].startswith('models/upscale_models/')}
def sha(f):
 h=hashlib.sha256()
 while b:=f.read(2**20):h.update(b)
 return h.hexdigest()
with ZipFile(sys.argv[1]) as artifact:
    only,=artifact.namelist()
    assert only=='Dreamhild_0.5.31_Windows_x64.zip',only
    with artifact.open(only) as a:
        print(only,sha(a),flush=True)
        a.seek(0)
        with ZipFile(a) as package:
            paths=package.namelist()
            assert package.testzip() is None
            assert len(paths)==len(set(paths))
            assert package.read('Dreamhild/Dreamhild.exe')[:2]==b'MZ'
            assert not [k for k in paths if any(t in k.lower() for t in ('ccsr','semi11','v1.1.safetensors','settings.json','chat.json'))]
            ups=[k for k in paths if '/models/upscale_models/' in k]
            assert len(ups)==len(catalog)==21
            for k in ups:
                spec=catalog[k.removeprefix('Dreamhild/')]
                with package.open(k) as f:assert sha(f)==spec['sha256'].lower(),k
            all_cubes=list((base/'assets/luts').glob('*.cube'))
            assert len(all_cubes)==50
            for src in [base/'README.md',base/'docs/embeddings.md',base/'assets/examples.json',base/'assets/english.json',base/'assets/downloads.json',base/'assets/luts/manifest.json',*all_cubes]:
                data=package.read('Dreamhild/_internal/'+str(src))
                assert data.replace(b'\r\n',b'\n')==src.read_bytes().replace(b'\r\n',b'\n'),src
            print('README + examples + English + downloads + 50 LUTs byte-checked (LF) and 21 upscalers SHA-256 verified.')
            import json
            catalog=json.loads(package.read('Dreamhild/_internal/assets/examples.json'))
            assert sum(map(len,catalog.values()))==63
            examples=catalog['cyberxl']
            assert [x['source'].split('/')[-1] for x in examples]==['126837437','126837451','126837450']
            assert not any('126836873' in e['source'] for l in catalog.values() for e in l)
            print('63 texts, correct CyberRealistic XL prompts and order verified.')

            meta=json.loads(package.read('Dreamhild/_internal/assets/downloads.json'))
            assert meta['illsemi'][0]['path'].endswith('V1.5.safetensors')
            assert meta['runtime_amd'][0]['sha256'].startswith('636f41a1975a')
            print('CyberIllustrious Semi-Realistic 1.5 and AMD runtime manifest verified.')
