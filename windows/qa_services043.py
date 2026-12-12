"""Exercise all three management tabs of the installed GUI in a disposable profile."""
import json
import os
from pathlib import Path
import sys
import tempfile
import time
from unittest.mock import patch

install, out = [Path(p).resolve() for p in sys.argv[1:3]]
repo = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(install/'windows'), str(install/'src')]
with tempfile.TemporaryDirectory(prefix='qa-services-') as tmp:
    local = Path(tmp)
    home = local/'CartethyiaPet'
    os.environ.update(LOCALAPPDATA=tmp, CODEX_HOME=str(local/'codex'), PET_PLUS_HOME=str(home))
    from app import QApplication, Companion, QLocalServer
    from PySide6.QtWidgets import QFileDialog, QMessageBox
    import characters as c
    import distribution
    import vault
    import reminders
    qt = QApplication([])
    qt.setQuitOnLastWindowClosed(False)
    gui = Companion('qa-services',QLocalServer())
    gui.config.update(chat=False,whispers=False,persona='UNPUBLISHED_PERSONA',apiKeyEnv='TEST_KEY_MUST_NOT_APPEAR')
    gui.open_settings()
    pane = gui.settings.services
    gui.settings.tabs.setCurrentIndex(7)
    assert pane.isVisible()

    def wait(condition=lambda:not gui.jobs.running and not gui.jobs.queue):
        deadline = time.monotonic()+20
        while time.monotonic()<deadline:
            qt.processEvents()
            if condition():
                return
            time.sleep(.01)
        raise AssertionError(gui.jobs.message)

    try:
        pane.tabs.setCurrentIndex(0)
        wait()
        cache = distribution.cache_dir()
        cache.mkdir(exist_ok=True,parents=True)
        sentinel = cache/'owned-by-user.txt'
        sentinel.write_bytes(b'keep')
        fragment = cache/('e'*64+'.part')
        fragment.write_bytes(b'x'*1048576)
        with patch.object(QMessageBox, 'question', return_value=QMessageBox.No) as box:
            pane.clean()
            assert fragment.is_file() and '1.0 MiB' in box.call_args.args[1]
        with patch.object(QMessageBox, 'question', return_value=QMessageBox.Yes):
            pane.clean()
            wait()
            assert not fragment.exists() and sentinel.read_bytes()==b'keep'
        pane.tabs.setCurrentIndex(1)
        wait()
        sample = local/'mac.petbackup'
        original = (repo/'docs/qa/0.4.3/parity.petbackup').read_bytes()
        sample.write_bytes(original)
        with patch.object(QFileDialog, 'getOpenFileName', return_value=(str(sample),'')):
            pane.inspect()
            wait()
            assert not pane.preview.isHidden() and not pane.tasks.isChecked()
            assert 'phrolova' in pane.summary.text() and 'cartethyia' in pane.summary.text()
            for invalid in ['qa-services','../bad','con','', 'two names']:
                pane.target.setText(invalid)
                assert not pane.restore.isEnabled(),invalid
            pane.target.setText('new-profile')
            assert pane.restore.isEnabled()
            sample.write_bytes(original+b'changed')
            pane.restore.click()
            wait()
            assert '已变化' in gui.jobs.message and not vault.profile('new-profile').exists()
            sample.write_bytes(original)
            for name in ['new-profile','second-profile']:
                pane.inspect()
                wait()
                pane.target.setText(name)
                assert not pane.tasks.isChecked()
                pane.tasks.setChecked(True)
                pane.restore.click()
                wait()
                assert not pane.opened.isHidden() and pane.restored==name
                cfg = c.read(vault.profile(name)/'config.json')
                assert cfg['pendingPackRestore']=='phrolova' and cfg['pack']=='cartethyia'
                assert cfg['pendingProviderChoice'] and cfg['chatSource']==cfg['whisperSource']=='off'
                assert cfg['rounds']==6 and cfg['rolePreferences']['phrolova']['rounds']==7
        with reminders.db(home) as db:
            assert db.execute('SELECT COUNT(*) FROM reminder').fetchone()[0]==1
        assert not reminders.pending(home)
        pane.profile.setCurrentText('new-profile')
        idx = pane.role.findData('cartethyia')
        assert idx>=0
        pane.role.setCurrentIndex(idx)
        pane.flags['tasks'].setChecked(False)
        pane.flags['images'].setChecked(False)
        saved = local/'selected.petbackup'
        with patch.object(QFileDialog,'getSaveFileName',return_value=(str(saved),'')):
            pane.export.click()
            wait()
        data,images=vault.inspect(saved)
        summary=vault.summary(data)
        assert not images and not summary['tasks'] and list(summary['roles'])==['cartethyia']
        pane.tabs.setCurrentIndex(2)
        wait()
        assert '尚未验证' in pane.report['审批事件'] and '未启用' in pane.report['聊天模型']
        assert '正常' in pane.report['角色资源']
        report = local/'report.json'
        with patch.object(QFileDialog,'getSaveFileName',return_value=(str(report),'')):
            pane.save_report()
        assert set(c.read(report))=={'version','rows'}
        assert not any(x in report.read_text('utf8') for x in (tmp,'UNPUBLISHED_PERSONA','TEST_KEY_MUST_NOT_APPEAR','qa-services'))
        result=dict(cacheSizeAndConsent=True,foreignFileKept=True,preview=True,
                    reservedAndConflictingNamesRejected=True,changedAfterPreviewRejected=True,
                    tasksOptIn=True,mergeDeduplicated=True,credentialConfirmation=True,
                    singleRoleExport=True,uncheckedAttachmentsAndTasksExcluded=True,
                    noApprovalFalsePositive=True,redactedDiagnosticExport=True)
        c.put(out,result)
        print(json.dumps(result))
    finally:
        gui.shutdown()
