"""Test live settings, the weather disclosure boundary and process-to-process persistence."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

parser=argparse.ArgumentParser()
parser.add_argument("install",type=Path)
parser.add_argument("result",type=Path)
parser.add_argument("--phase",choices=("save","read"))
args=parser.parse_args()
install=args.install.resolve()
result=args.result.resolve()
if not args.phase:
    with tempfile.TemporaryDirectory(prefix="petplus-control-") as local:
        env=dict(os.environ,LOCALAPPDATA=local,CODEX_HOME=str(Path(local)/"codex"))
        records=[]
        for mode in ("save","read"):
            run=subprocess.run([install/"runtime/python.exe","-X","utf8","-B",Path(__file__),install,result,"--phase",mode],
                        env=env,creationflags=subprocess.CREATE_NO_WINDOW,capture_output=True,timeout=85)
            if run.returncode:raise RuntimeError(run.stderr.decode("utf8","replace"))
            records.append(json.loads(run.stdout))
        assert records[0]["pid"]!=records[1]["pid"]
        result.write_text(json.dumps(records,indent=2,ensure_ascii=False),encoding="utf8")
        print(json.dumps(records))
    sys.exit()

sys.path[:0]=[str(install/"windows"),str(install/"src")]
from PySide6.QtWidgets import QApplication,QMessageBox
from app import Companion,QLocalServer
import legacy
from weather import Weather
qt=QApplication([]);qt.setQuitOnLastWindowClosed(False)
owner=Companion("knobs",QLocalServer())
owner.tick.stop()
owner.open_settings()
settings=owner.settings
def pump(t):
    end=time.monotonic()+t
    while time.monotonic()<end:
        qt.processEvents();time.sleep(.008)
properties={"size":(88,288,4),"budgetUsd":(0,100000,.1),"gravity":(100,3000,50),"rebound":(.1,.94,.02),
    "friction":(.5,8,.25),"throwForce":(.25,2,.05),"rounds":(0,50,1),"chatImageLimit":(0,100,1),
    "minutes":(5,240,1),"quietStart":(0,23,1),"quietEnd":(0,23,1),"volume":(0,1,.05)}
numbers={"size":172,"budgetUsd":9.1,"gravity":1850,"rebound":.72,"friction":3.25,"throwForce":1.25,
    "rounds":18,"chatImageLimit":37,"minutes":65,"quietStart":20,"quietEnd":9,"volume":.65}
try:
    if args.phase=="save":
        for key,bounds in properties.items():
            field=settings.fields[key]
            assert (field.minimum(),field.maximum(),field.singleStep())==bounds
            field.setValue(numbers[key])
            assert owner.config[key]==numbers[key]
        assert owner.pet.height()==172 and owner.pet.width()==round(172*192/208)
        owner.setting("apiURL","http://127.0.0.1:1/v1")
        owner.setting("apiModel","paper-a");owner.setting("whisperCodexModel","paper-w")
        for key,value in (("chatSource","api"),("whisperSource","codex")):
            field=settings.fields[key];field.setCurrentIndex(field.findData(value))
        owner.setting("persona","甲的两行\n纸船");owner.mapping("thinking","waving")
        owner.select_role("lily");owner.setting("persona","乙的两行\n折纸");owner.mapping("thinking","jumping")
        assert owner.config["gravity"]==1850 and owner.config["rounds"]==10
        settings.fields["rounds"].setValue(7)
        owner.setting("blockedWords","地名，天气")
        calls=[]
        with patch.object(owner.weather,"current",side_effect=lambda city:(calls.append(city),"合成查询结果")[1]):
            owner.setting("weatherEnabled",True);owner.setting("weatherCity","合成城市")
            owner.open_settings(4);pump(.15)
            owner.manual_weather();pump(.12)
            assert not calls
            owner.setting("blockedWords","")
            owner.manual_weather();pump(.2)
            assert calls==["合成城市"]
        cache=Weather()
        sources=[{"results":[{"name":"合成城市","latitude":0,"longitude":0}]},{"current":{"temperature_2m":20,"precipitation":0}}]
        with patch.object(cache,"request",side_effect=sources) as network:
            assert cache.current("合成城市")==cache.current("合成城市") and network.call_count==2
        seen=[]
        owner.config["muted"]=False
        with patch.object(owner.tray,"showMessage",side_effect=lambda *args:seen.append(True)):
            owner.setting("systemNotifications",False);owner.notify("合成通知","","voiceNotice")
            assert not seen
            owner.setting("systemNotifications",True);owner.notify("合成通知","","voiceNotice")
            assert seen==[True]
        owner.setting("voiceChat",True);owner.setting("voiceWhisper",False)
        owner.setting("voiceNotice",True);owner.setting("voiceTodo",False)
        owner.setting("shortcut","K")
        owner.setting("placement","both");owner.setting("hideFullscreen",True)
        assert not settings.fields["muted"].isChecked()
        owner.mute();assert settings.fields["muted"].isChecked()
        print(json.dumps(dict(pid=os.getpid(),live_numeric_controls=len(properties),immediate_height=True,
            weather_only_on_explicit_permitted_request=True,cached_weather=True,system_notification_toggle=True,
            simulated_notice_delivery=True,voice_channels=True,mute_bidirectional=True)))
    else:
        assert owner.config["pack"]=="lily" and owner.config["persona"]=="乙的两行\n折纸"
        assert settings.mapping_fields["thinking"].currentData()=="jumping" and owner.config["rounds"]==7
        assert all(owner.config[key]==numbers[key] for key in numbers if key not in ("rounds","chatImageLimit"))
        owner.select_role("cartethyia")
        assert owner.config["persona"]=="甲的两行\n纸船" and owner.config["rounds"]==18 and owner.config["chatImageLimit"]==37
        assert settings.mapping_fields["thinking"].currentData()=="waving"
        assert owner.config["chatSource"]=="api" and owner.config["whisperSource"]=="codex"
        assert owner.config["shortcut"]=="K" and owner.config["placement"]=="both" and owner.config["hideFullscreen"]
        print(json.dumps(dict(pid=os.getpid(),cold_restart=True,role_preferences_restored=True,profile_preferences_restored=True)))
finally:
    owner.shutdown()
    for widget in qt.topLevelWidgets():widget.hide()
