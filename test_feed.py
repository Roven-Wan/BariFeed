import io, os, tempfile, json, zipfile, plistlib
from unittest.mock import patch
from pathlib import Path
import feed
b=io.BytesIO()
with zipfile.ZipFile(b,'w') as z:
    z.writestr('Payload/Test.app/Info.plist',plistlib.dumps(dict(CFBundleIdentifier='org.test',CFBundleShortVersionString='2.0',CFBundleVersion='42'),fmt=plistlib.FMT_BINARY))
data=b.getvalue()
a=dict(id=1,name='test.ipa',updated_at='today',size=len(data),browser_download_url='https://github.com/demo/test/releases/download/v2/test.ipa')
r=dict(assets=[a],published_at='2026-01-01T00:00:00Z',html_url='https://github.com/demo/test/releases/tag/v2')
def mock(url):
    return io.BytesIO(json.dumps(r).encode() if 'api.github.com' in url else data)
cwd=os.getcwd()
with tempfile.TemporaryDirectory() as d, patch.object(feed,'request',mock):
    os.chdir(d)
    Path('apps.txt').write_text('demo/test')
    feed.main()
    out=Path('source.json').read_bytes()
    assert json.loads(out)['apps'][0]['versions'][0]['version']=='2.0'
    r['assets'].append(dict(a,name='other.ipa'))
    try: feed.main()
    except ValueError: pass
    else: raise AssertionError()
    assert Path('source.json').read_bytes()==out
    Path('apps.txt').write_text('demo/test test*.ipa org.test')
    feed.main()
    assert Path('source.json').read_bytes()==out
    os.chdir(cwd)
print('OK')
