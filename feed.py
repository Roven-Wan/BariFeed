import fnmatch, json, os, plistlib, re, tempfile, urllib.request, zipfile
from pathlib import Path

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def request(url):
    return urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'BariFeed/1'}),timeout=75)

def metadata(f):
    with zipfile.ZipFile(f) as z:
        p, = [i for i in z.infolist() if re.fullmatch(r'Payload/[^/]+\.app/Info\.plist',i.filename)]
        require(p.file_size < 4000000,'Info.plist too large')
        return plistlib.loads(z.read(p))

def select(release,pattern):
    candidates=[a for a in release['assets'] if a['name'].lower().endswith('.ipa') and not (pattern=='iPadn-*-unsigned.ipa' and '-lite-' in a['name']) and fnmatch.fnmatchcase(a['name'],pattern)]
    require(len(candidates)==1,'Specify one IPA in apps.txt. Assets: '+repr([a['name'] for a in release['assets']])[:500])
    return candidates[0]

ICON_PATHS = {
    "mengangs/ipadn": "docs/images/icon.png",
    "LiveContainer/LiveContainer": "Resources/Assets.xcassets/AppIcon.appiconset/AppIcon1024.png",
    "34306/ForceDuoApp": "ForceDuoApp/Sources/Assets.xcassets/AppIcon.appiconset/ForceDuoIcon.png",
    "huami1314/Facet": "Sources/Assets.xcassets/AppIcon.appiconset/AppIcon.png",
    "kolbicz/WQFiles": "icons/AppIcon1024.png",
    "zxfccmm4/CardAtlas": "docs/assets/icon.png"
}

def app(line,previous):
    repo, *opts=line.split()
    repo=repo.removeprefix('https://github.com/').removesuffix('/').removesuffix('/releases')
    require(re.fullmatch(r'[\w-]+/[\w.-]+',repo,re.ASCII) and len(opts)<=2,'Check apps.txt')
    owner,name=repo.split('/')
    icon = ('https://raw.githubusercontent.com/'+repo+'/HEAD/'+ICON_PATHS[repo]
            if repo in ICON_PATHS else 'https://github.com/'+owner+'.png')
    with request('https://api.github.com/repos/'+repo+'/releases/latest') as r:
        release=json.load(r)
    a=select(release,opts[0] if opts else '*')
    url=a['browser_download_url']
    require(url.startswith('https://github.com/'+repo+'/releases/download/'),'Check repository spelling and case')
    old=next((x for x in previous if x['downloadURL'].startswith('https://github.com/'+repo+'/')),None)
    expected=opts[1] if len(opts)==2 else old and old['bundleIdentifier']
    stamp=str(a['id'])+'-'+a['updated_at']
    if old and old.get('_asset')==stamp and old['downloadURL']==url:
        require(not expected or expected==old['bundleIdentifier'],'Bundle ID mismatch')
        return dict(old, iconURL=icon)
    require(0<a['size']<=1073741824,'IPA size outside 1 GiB limit')
    with tempfile.TemporaryFile() as f, request(url) as r:
        while chunk:=r.read(1024*1024):
            require(f.tell()+len(chunk)<=a['size'],'Unexpected size')
            f.write(chunk)
        require(f.tell()==a['size'],'Incomplete IPA')
        p=metadata(f)
    bid=p['CFBundleIdentifier']
    require(bid and (not expected or bid==expected),'Bundle ID changed: '+bid)
    v=dict(version=str(p['CFBundleShortVersionString']),buildVersion=str(p['CFBundleVersion']),
           date=release['published_at'],downloadURL=url,size=a['size'],localizedDescription=release['html_url'])
    if p.get('MinimumOSVersion'):
        v['minOSVersion']=p['MinimumOSVersion']
    return dict(name=p.get('CFBundleDisplayName') or p.get('CFBundleName') or name,
                developerName=owner,bundleIdentifier=bid,iconURL=icon,
                versions=[v],versionDate=v['date'],versionDescription=v['localizedDescription'],_asset=stamp,**v)

def main():
    path=Path('source.json')
    previous=json.loads(path.read_text())['apps'] if path.exists() else []
    lines=[s.strip() for s in Path('apps.txt').read_text().splitlines() if s.strip() and not s.lstrip().startswith('#')]
    require(lines,'Please add repositories to apps.txt')
    apps=[]
    for line in lines:
        print('Checking',line)
        apps.append(app(line,previous))
    require(len({a['bundleIdentifier'] for a in apps})==len(apps),'Duplicate bundle ID')
    repo=os.getenv('GITHUB_REPOSITORY','local/BariFeed')
    source=dict(name='BariFeed',identifier='io.github.'+repo.replace('/','.').lower(),apps=apps,news=[])
    Path('source.tmp').write_text(json.dumps(source,ensure_ascii=False,indent=2)+'\n')
    Path('source.tmp').replace(path)

if __name__=='__main__':
    main()
