"""Observe the unmodified download verdict from an official Windows Firefox."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from selenium import webdriver
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.service import Service

build = sys.argv[1]
run, artifact, expected = {
    '144': ('49605004539', '16909519458', '35557bb0173fcce815ec2a927731fd8f6005b1552d109c5204e68411dbced67b'),
    '145': ('49622366389', '16919226205', 'df0efaebf4ba5f46892cc5e12026bd0a7594874d4455faf3de1a4cce6ad00e6b'),
}[build]
github = 'https://github.com/muelli1975/Dreamhild/actions/runs/' + run
folder = Path(os.environ['RUNNER_TEMP']) / 'browser-downloads'
folder.mkdir(exist_ok=True)
report = {'build': build}
out = Path('result')
out.mkdir(exist_ok=True)

class KeepRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

def signed_link():
    req = Request(f'https://api.github.com/repos/muelli1975/Dreamhild/actions/artifacts/{artifact}/zip',
                  headers={'Authorization': 'Bearer ' + os.environ['GH_TOKEN'], 'User-Agent': 'Dreamhild-check'})
    try:
        build_opener(KeepRedirect()).open(req, timeout=30).close()
    except HTTPError as exc:
        if exc.code == 302:
            url = exc.headers['Location']
            assert urlsplit(url).scheme == 'https'
            return url
        raise RuntimeError(f'Artifact access returned HTTP {exc.code}') from None
    raise RuntimeError('Expected GitHub delivery redirect')

opts = Options()
opts.binary_location = str(Path(os.environ['RUNNER_TEMP']) / 'mozilla' / 'firefox.exe')
opts.page_load_strategy = 'eager'
# Keep stock security settings, including local and remote download protection.
opts.set_preference('remote.prefs.recommended', False)
opts.set_preference('browser.download.folderList', 2)
opts.set_preference('browser.download.dir', str(folder))
opts.set_preference('browser.download.useDownloadDir', True)
log = Path(os.environ['RUNNER_TEMP']) / 'rep-private'
service_env = {k:v for k,v in os.environ.items() if k != 'GH_TOKEN'}
service_env.update(MOZ_REMOTE_ALLOW_SYSTEM_ACCESS='1', MOZ_LOG='ApplicationReputation:5,sync', MOZ_LOG_FILE=str(log))
service = Service(service_args=['--allow-system-access'], executable_path=shutil.which('geckodriver'), log_output=subprocess.DEVNULL, env=service_env)
driver = webdriver.Firefox(options=opts, service=service)
driver.set_page_load_timeout(55)
driver.set_script_timeout(20)

def downloads():
    with driver.context('chrome'):
        return driver.execute_async_script("""
          const done = arguments[arguments.length - 1];
          (async () => {
            const {Downloads} = ChromeUtils.importESModule("resource://gre/modules/Downloads.sys.mjs");
            const list = await Downloads.getList(Downloads.PUBLIC);
            return (await list.getAll()).map(d => {
              let hash = null;
              try { hash = d.saver.getSha256HashHex(); } catch (_) {}
              return {name: PathUtils.filename(d.target.path), stopped:d.stopped, succeeded:d.succeeded,
                      received:d.currentBytes, total:d.totalBytes, hash,
                      blocked:!!d.error?.becauseBlockedByReputationCheck,
                      verdict:d.error?.reputationCheckVerdict || null,
                      error:!!d.error, host:new URL(d.source.url).hostname};
            });
          })().then(done, e=>done({fault:e.name}));
        """)

def click_link(href):
    driver.get(github)
    element = driver.execute_script("""
       const a=document.createElement('a'); a.href=arguments[0]; a.textContent='Download build';
       Object.assign(a.style,{position:'fixed',top:'15px',left:'15px',zIndex:'2147483647',background:'white'});
       document.body.appendChild(a); return a;
    """,href)
    try: element.click()
    except TimeoutException: pass

try:
    with driver.context('chrome'):
        report.update(driver.execute_script("""
          const p=Services.prefs;
          const keys=['browser.safebrowsing.malware.enabled','browser.safebrowsing.downloads.enabled',
                      'browser.safebrowsing.downloads.remote.enabled','browser.safebrowsing.downloads.remote.block_dangerous'];
          return {version:Services.appinfo.version, locale:Services.locale.appLocaleAsBCP47,
                  protection:Object.fromEntries(keys.map(k=>[k,p.getBoolPref(k,false)]))};
        """))
    print('Browser', json.dumps(report),flush=True)
    assert all(report['protection'].values()), 'Download protection is not active'
    click_link(github + '/artifacts/' + artifact)
    time.sleep(8)
    entries = downloads()
    assert isinstance(entries,list), entries
    report['route'] = 'GitHub web link'
    if not entries:
        report['route'] = 'GitHub run page to time-limited artifact delivery URL via Actions API'
        url = signed_link()
        try:
            click_link(url)
        except WebDriverException as exc:
            raise RuntimeError('Browser navigation failed: '+type(exc).__name__) from None
        del url
    deadline=time.monotonic()+540
    while time.monotonic()<deadline:
        entries=downloads()
        assert isinstance(entries,list),entries
        if entries and entries[-1]['stopped']:
            result=entries[-1]
            break
        time.sleep(3)
    else:
        raise RuntimeError('Firefox did not finish the download within the time limit')
    report['download']=result
    if result['succeeded']:
        with (folder/result['name']).open('rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
    else:
        digest=result['hash']
    report['verified_artifact'] = isinstance(digest,str) and digest.lower()==expected
    print('Firefox download result',json.dumps(report,ensure_ascii=True),flush=True)
    assert result['succeeded'] or result['blocked'], 'Download ended without a usable reputation result'
    if result['succeeded']: assert report['verified_artifact'], 'Unexpected artifact digest'
finally:
    driver.quit()
    markers=['Sending remote query for application reputation','Failed sending remote query',
             'Remote lookup timed out','Remote lookups are disabled','Not eligible for remote lookups',
             'Application Reputation check passed','blocking bad binary','Invalid protocol buffer response']
    evidence={}
    for file in log.parent.glob(log.name+'*'):
        if not file.is_file(): continue
        data=file.read_bytes().decode('utf-8','replace')
        for m in markers:
            evidence[m]=evidence.get(m,0)+data.count(m)
        for verdict in re.findall(r'Application Reputation verdict is (\d+)',data):
            key='Final verdict '+verdict
            evidence[key]=evidence.get(key,0)+1
        file.unlink(missing_ok=True)
    report['browser_log_counts']={k:v for k,v in evidence.items() if v}
    print('Diagnostic counts',report['browser_log_counts'],flush=True)
    (out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
