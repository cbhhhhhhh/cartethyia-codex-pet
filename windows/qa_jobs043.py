"""Exercise the installed Qt transfer controls with signed artifacts and a local transport."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import os
import sys
import threading
import time

install, parts, output = [Path(arg).resolve() for arg in sys.argv[1:4]]
repo = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(install/'windows'), str(install/'src')]
with TemporaryDirectory(prefix='pet-plus-jobs-') as tmp:
    os.environ.update(LOCALAPPDATA=tmp, CODEX_HOME=str(Path(tmp)/'codex'), PET_PLUS_HOME=str(Path(tmp)/'home'))
    from PySide6.QtWidgets import QApplication, QWidget
    import characters as c
    import distribution as dist
    import win_catalog as catalog
    import win_store as store
    from win_jobs import Jobs, Feedback
    app = QApplication([])
    owner = QWidget()
    owner.config = {'pack': 'cartethyia'}
    jobs = Jobs(owner)
    ui = Feedback(jobs)
    ui.resize(620, 120)
    ui.show()
    record = jobs.table['lily']
    item = record['components']['standard']
    data = parts/item['file']
    part = dist.file_for(item)
    seen = []
    attempts = []
    situation = 'normal'

    class Server(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            start = int(self.headers.get('Range', 'bytes=0-')[6:-1])
            seen.append(start)
            size = item['bytes']
            if situation == 'range416' and start:
                self.send_error(416)
                return
            self.send_response(206 if start else 200)
            self.send_header('Content-Length', str(size-start))
            if start:
                offset = start + int(situation == 'bad-range')
                self.send_header('Content-Range', f'bytes {offset}-{size-1}/{size}')
            self.end_headers()
            with data.open('rb') as f:
                f.seek(start)
                try:
                    while chunk := f.read(262144):
                        if situation == 'corrupt' and f.tell() == size:
                            chunk = chunk[:-1] + bytes([chunk[-1] ^ 1])
                        self.wfile.write(chunk)
                        if situation == 'short' and f.tell() >= 1048576:
                            return
                        if f.tell()-start < 4194304:
                            time.sleep(.015)
                except OSError:
                    pass

    http = ThreadingHTTPServer(('127.0.0.1', 0), Server)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    download = dist.download

    def transfer(spec, report, opener=None):
        local = dict(item, url=f'http://127.0.0.1:{http.server_port}/test')
        if opener:  # the downloader's retry on HTTP 416
            assert spec == local
            return download(spec, report, opener)
        assert spec == item
        return download(local, report)

    def pump(until, seconds=50):
        end = time.monotonic()+seconds
        while time.monotonic() < end:
            app.processEvents()
            if until():
                return
            time.sleep(.005)
        raise AssertionError((jobs.message, jobs.status, situation))

    def click(name):
        button = ui.buttons[name]
        assert button.isVisible() and button.isEnabled()
        button.click()

    def stopped():
        return not jobs.running and not jobs.queue

    def checking(url, *args):
        name = url.removeprefix(dist.REMOTE)
        assert name in ('windows-043.json', 'windows-043.json.sig', 'windows.json', 'windows.json.sig')
        attempts.append(name)
        return (repo/'characters'/name).read_bytes()

    try:
        with patch.object(dist, 'fetch', checking), patch.object(dist, 'download', transfer):
            jobs.daily()
            assert stopped() and not attempts
            owner.config['manualOptInForDailyUpdates'] = True
            jobs.daily()
            pump(stopped)
            jobs.daily()
            assert stopped() and len(attempts) == 4
            assert catalog.app()['version'] == '0.4.3' and not catalog.app()['newer']
            assert catalog.catalog() == catalog.bundled()
            owner.config['manualOptInForDailyUpdates'] = False
            jobs.download('lily', 'standard')
            jobs.download('lily', 'standard')
            assert not jobs.queue
            next_job = []
            jobs.submit('检查队列', lambda: True, lambda value: next_job.append(value))
            assert len(jobs.queue) == 1
            pump(lambda: '%' in jobs.status)
            assert ui.meter.isVisible()
            click('pause')
            pump(stopped)
            assert next_job == [True] and jobs.retry
            offset = part.stat().st_size
            assert 0 < offset < item['bytes']
            situation = 'bad-range'
            click('resume')
            pump(stopped)
            assert seen[-1] == offset and jobs.retry and part.stat().st_size == offset
            assert not store.installed('lily')
            situation = 'normal'
            click('resume')
            pump(lambda: '%' in jobs.status)
            click('cancel')
            pump(stopped)
            assert seen[-1] == offset and not part.exists() and not jobs.retry
            situation = 'short'
            jobs.download('lily', 'standard')
            pump(stopped)
            cut = part.stat().st_size
            assert jobs.retry and cut == 1048576
            situation = 'corrupt'
            click('resume')
            pump(stopped)
            assert jobs.retry and seen[-1] == cut and not part.exists() and not store.installed('lily')
            click('discard')
            assert not jobs.retry
            situation = 'short'
            jobs.download('lily', 'standard')
            pump(stopped)
            assert jobs.retry and part.stat().st_size == cut
            situation = 'range416'
            click('resume')
            pump(stopped)
            assert seen[-2:] == [cut, 0] and not jobs.retry and not part.exists(), (seen, jobs.message)
            assert store.installed('lily') == record['version'] and owner.config['pack'] == 'cartethyia'
            store.check_standard(c.latest_root('lily'), record)
            result = dict(transport='loopback, original signed archive and installed Qt queue',
                          dailyOff=True, dailyRequests=len(attempts), signedCatalogs=True,
                          progress=True, serialized=True, duplicateSuppressed=True, pausedBytes=offset,
                          rejectedWrongRange=True, cancelled=True, interruptedBytes=cut, resumed=True,
                          rejectedCorrupt=True, restartedOn416=True, installedWithoutSwitch=True)
            c.put(output, result)
            print(json.dumps(result))
    finally:
        http.shutdown()
        http.server_close()
        ui.hide()
