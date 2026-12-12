"""Prepare Windows tracks from the two immutable 0.4.2 sources. No transcoding."""
from pathlib import Path
import json
import shutil
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import characters as c
import packparts as pp
from film_assets import mp4_info


def by_id(name):
    return {v['id']: v for v in c.read(ROOT / 'characters' / name)['characters']}


def portable(old, base, path, entry, out):
    role, version = entry['id'], entry['version']
    pp.require(c.digest(path) == old['sha256'] and path.stat().st_size == old['bytes'])
    target = out / f'{role}-{version}-windows-2k.petpart'
    clips = {v['film']['id']: v for v in c.read(base/'pet-plus.json')['clips'].values()}
    masters = c.metadata(base)['components']['hd']
    with zipfile.ZipFile(path) as src, zipfile.ZipFile(target, 'w') as z:
        m = json.loads(src.read('manifest.json'))
        pp.require((m['id'], m['version'], m['fps']) == (role, entry['sourceVersion'], 24))
        pp.require(set(m['clips']) == set(clips))
        m.update(version=version, timeline=entry['timeline'], component='portable')
        z.writestr(zipfile.ZipInfo('manifest.json'), json.dumps(m, sort_keys=True, separators=(',', ':')))
        for key, spec in sorted(clips.items()):
            item = m['clips'][key]
            name = f'films/{key}.mp4'
            pp.require(item['file'] == name and item['masterSHA256'] == masters[spec['film']['master']])
            f = base.parent/'check.mp4'
            with src.open(name) as a, f.open('wb') as b:
                shutil.copyfileobj(a, b, 1048576)
            pp.require(c.digest(f) == item['sha256'] and mp4_info(f) == (2048, 4096, spec['frames']))
            with f.open('rb') as a, z.open(zipfile.ZipInfo(name), 'w') as b:
                shutil.copyfileobj(a, b, 1048576)
    return dict(file=target.name, bytes=target.stat().st_size, sha256=c.digest(target), manifest=pp.stamp(m))


def prepare(assets, out):
    out.mkdir(exist_ok=True, parents=True)
    entries = []
    for role, mac in by_id("index-043.json").items():
        old = by_id("index-042.json")[role]
        src = assets / old['url'].split('/')[-1]
        pp.require(c.digest(src) == old['sha256'])
        with tempfile.TemporaryDirectory(dir=out) as d:
            temp = Path(d)
            raw = temp / 'original'
            sums = pp.extract(src, raw)
            pp.require(pp.stamp(sums) == mac['sourceManifest'] and c.validate(raw)['id'] == role)
            version = mac['version']
            meta = pp.split(raw, temp, version, 'windows-standard')
            base = temp / 'standard'
            pp.require(meta['timeline'] == mac['timeline'] and c.validate(base)['version'] == version)
            if role == 'cartethyia':
                c.put(ROOT / 'windows/bundled-042-sha256.json', {role: sums})
            entry = dict(mac, components={})
            old_hd = by_id('windows-film-042.json')[role]
            # Identical transparent MOV masters already have an immutable, published component.
            entry['components']['hd'] = dict(mac['components']['hd'], requires='standard')
            entry['components']['standard'] = pp.archive(base, out/f'{role}-{version}-windows.petpack')
            entry['components']['portable'] = dict(portable(old_hd, base, assets/old_hd['url'].split('/')[-1], entry, out), requires='standard')
            entry['web'] = {'requires':'standard','shared':True,'bytes':0}
            entry['portableSource'] = dict(old_hd, manifest=pp.stamp(json.loads(zipfile.ZipFile(assets/old_hd['url'].split('/')[-1]).read('manifest.json'))))
            for k in ('standard', 'portable'):
                a = entry['components'][k]
                a['url'] = f"https://github.com/{c.REPO}/releases/download/pack-{role}-v{version}/" + a['file']
                (out/(a['file']+'.sha256')).write_bytes(f"{a['sha256']}  {a['file']}\n".encode())
            c.put(out/(role+'.json'), entry)
            entries.append(entry)
            print(role, entry['frames'], entry['components']['standard']['bytes'], flush=True)
    c.put(ROOT/'characters/windows-043.json', dict(schemaVersion=2, platform='windows-x64', minimumPlayer='0.4.3', characters=entries))


if __name__ == '__main__':
    prepare(Path(sys.argv[1]), ROOT/'dist/043-windows')
