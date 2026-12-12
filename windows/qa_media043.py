"""Check the installed 2K player and original master. Run with the system Python and psutil."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

install, parts, output = [Path(arg).resolve() for arg in sys.argv[1:4]]

if len(sys.argv) == 4:
    import psutil
    with tempfile.TemporaryDirectory() as tmp:
        signal = Path(tmp)/'state.txt'
        proc = subprocess.Popen([install/'runtime/python.exe','-B','-X','utf8',Path(__file__),install,parts,output,signal])
        job = psutil.Process(proc.pid)
        records = {}
        while proc.poll() is None:
            try:
                mode = signal.read_text() if signal.exists() else ''
                if mode in ('standard', 'portable'):
                    rec = records.setdefault(mode, [])
                    mem = decoder = 0
                    cpus = {}
                    for p in [job, *job.children()]:
                        try:
                            if p.name().lower()=='filmdecode.exe':
                                decoder += p.memory_info().rss
                            else:
                                mem += p.memory_info().rss
                            ct = p.cpu_times()
                            cpus[(p.pid,p.create_time())] = ct.user+ct.system
                        except psutil.Error:
                            pass
                    rec.append((time.monotonic(),cpus,mem/1048576,decoder/1048576))
            except (OSError,psutil.Error):
                pass
            time.sleep(.1)
        assert proc.returncode == 0
        doc = json.loads(output.read_bytes())
        doc['playbackSamples'] = {}
        for k in ('standard','portable'):
            a = records[k]
            duration = a[-1][0]-a[0][0]
            assert duration>4 and max(x[3] for x in a)>0
            cpu = sum(t-b[1].get(pid,0) for b,n in zip(a,a[1:]) for pid,t in n[1].items())
            doc['playbackSamples'][k] = {
                'seconds':round(duration,2),'samples':len(a),'sampledTreeCPUPercentOneCore':round(cpu/duration*100,2),
                'peakResidentMiB':round(max(x[2] for x in a),2),'peakDecoderMiB':round(max(x[3] for x in a),2),
                'peakCombinedMiB':round(max(x[2]+x[3] for x in a),2)}
        output.write_text(json.dumps(doc,indent=2),encoding='utf8')
        print(json.dumps(doc))
    sys.exit()

signal = Path(sys.argv[4])
with tempfile.TemporaryDirectory(prefix='pet-plus-media-') as tmp:
    home = Path(tmp)/'home'
    home.mkdir()
    os.environ.update(LOCALAPPDATA=tmp,CODEX_HOME=str(Path(tmp)/'codex'),PET_PLUS_HOME=str(home))
    sys.path[:0] = [str(install/'windows'),str(install/'src')]
    from app import QApplication, Companion, QLocalServer
    from movie_library import Preview
    from PySide6.QtWidgets import QFileDialog,QDialog,QMenu
    import characters as c
    import win_store,win_catalog
    rec = win_catalog.bundled()['cartethyia']
    for kind in ['portable','hd']:
        assert win_store.import_file(parts/rec['components'][kind]['file'])=='cartethyia'
    qt = QApplication([])
    qt.setQuitOnLastWindowClosed(False)
    o = Companion('media-043',QLocalServer())
    o.config.update(randomActions=False,whispers=False,chat=False,notifications=False,placement='desktop',hideFullscreen=False)
    o.apply_placement()
    o.pet.show()

    def until(test,seconds=15):
        end = time.monotonic()+seconds
        while time.monotonic()<end:
            qt.processEvents()
            if test():
                return
            time.sleep(.004)
        raise AssertionError(o.jobs.message)

    def delay(seconds):
        at = time.monotonic()
        until(lambda: time.monotonic()-at>seconds)

    try:
        o.open_library()
        lib = o.library
        key = o.pet.film.ids['violin']
        lib.actions.setCurrentText(key)
        assert lib.hd.isVisible() and lib.export.isEnabled()
        prior = o.pet.film.timeline.wanted
        lib.open_hd()
        dialog = next(w for w in lib.findChildren(QDialog) if w.windowTitle().startswith('便携 2K'))
        preview = dialog.findChild(Preview)
        until(lambda:preview.player and preview.player.timeline.shown and preview.player.timeline.shown.frame>=3)
        assert o.pet.film.timeline.wanted==prior and preview.player.high
        previewPath = Path(preview.player.decks[key].child.args[1])
        assert previewPath.is_relative_to(home/'film-2k')
        dialog.close()
        target = Path(tmp)/'test.mov'
        with patch.object(QFileDialog, 'getSaveFileName', return_value=(str(target),'')):
            lib.save_master()
        until(lambda:not o.jobs.running)
        master = lib.spec['film']['master']
        assert c.digest(target)==c.metadata(lib.base)['components']['hd'][master]
        lib.hide()
        for k in ['standard','portable']:
            o.setting('fullResolution',k=='portable')
            delay(.8)
            o.perform(key,False)
            until(lambda:key in o.pet.film.decks and o.pet.film.timeline.shown and o.pet.film.timeline.shown.request.key==key)
            path = Path(o.pet.film.decks[key].child.args[1])
            assert (path==previewPath)==(k=='portable')
            signal.write_text(k)
            delay(5.5)
            signal.write_text('')
        o.setting('fullResolution',False)
        assert not o.pet.film.high
        names=[n for n,v in o.pet.clips.items() if not v.get('system')][:4]
        for n in names:
            o.perform(n,False)
        menu=QMenu()
        o.fill_menu(menu)
        top = menu.actions()
        entries=next(i.menu() for i in top if i.text()=='点播动作')
        actions = entries.actions()
        recent=next(i.menu() for i in actions if i.text()=='最近点播')
        assert [i.text() for i in recent.actions()]==list(reversed(names[-3:]))
        c.put(output,dict(independent2KPreview=True,desktop2K=True,returnToStandard=True,
                          movSHA256=c.digest(target),exportMatchesSource=True,recentThree=True))
    finally:
        o.shutdown()
