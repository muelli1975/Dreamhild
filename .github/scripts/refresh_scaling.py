import hashlib,json,os,subprocess,sys
from pathlib import Path
v=sys.argv[1]
repo=os.environ['GITHUB_REPOSITORY']
tag='v'+v
endpoint='repos/'+repo+'/releases'
def get(url):
    return json.loads(subprocess.check_output(['gh','api',url]))
def snapshot():
    return get(endpoint+'/tags/'+tag)
def digests(r):
    return {s['name']:s['digest'].split(':')[1] for s in r['assets']}
def check(r):
    assert not r['draft'] and not r['prerelease'] and not r['immutable']
    assert get(endpoint+'/latest')['tag_name']=='v1.1'
r=snapshot()
check(r)
original=digests(r)
approved=json.loads((Path(__file__).with_name('approved-assets.json')).read_text())[v]
assert original==approved
folder=Path('packages')
with_files={p.name:hashlib.file_digest(p.open('rb'),'sha256').hexdigest() for p in folder.iterdir() if p.is_file()}
assert set(with_files)==set(original)-{'SHA256SUMS.txt'}
body=r['body']
for name,new in with_files.items():
    assert body.count(original[name])==1
    body=body.replace(original[name],new)
marker='Paket-Quellstand / Package source: https://github.com/'+repo+'/commit/'
assert body.count(marker)==1
body=body.split(marker)[0]+marker+os.environ['GITHUB_SHA']+'\n'
if v=='1.1':
    for before,after in [('für alle Modellfamilien wählbar','für SD 1.5, SDXL, Illustrious und Pony wählbar'),
                         ('for every model family','for SD 1.5, SDXL, Illustrious and Pony'),
                         ('„Nur skalieren“','„Skalieren“')]:
        assert before in body
        body=body.replace(before,after)
subprocess.run([sys.executable,str(Path(__file__).with_name('refresh_assets.py')),v,str(folder)],check=True)
after=snapshot()
assert after['id']==r['id'] and after['body']==r['body']
with_files['SHA256SUMS.txt']=hashlib.sha256((folder/'SHA256SUMS.txt').read_bytes()).hexdigest()
assert digests(after)==with_files
subprocess.run(['gh','api','--method','PATCH',endpoint+'/'+str(r['id']),'--input','-','--silent'],
               input=json.dumps({'body':body}).encode(),check=True)
final=snapshot()
check(final)
assert final['body'].replace('\r\n','\n').strip()==body.strip()
assert digests(final)==with_files
print('Verified',tag,final['html_url'],with_files)
