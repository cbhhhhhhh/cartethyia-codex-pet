"""Read installed SAPI voices and speak with the selected voice and volume."""
import json
import subprocess

from common import DATA

BASE = "[Console]::InputEncoding=[Text.Encoding]::UTF8;[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false);$v=New-Object -ComObject SAPI.SpVoice;"


def powershell(script, stdin=b"", timeout=15):
    return subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", BASE+script],
        input=stdin, capture_output=True, timeout=timeout, check=True, creationflags=subprocess.CREATE_NO_WINDOW).stdout


def voices():
    script = r"""$names=@(foreach ($item in $v.GetVoices()) {
        $lang=($item.GetAttribute('Language') -split ';')[0]
        try { $lang=[Globalization.CultureInfo]::GetCultureInfo([Convert]::ToInt32($lang,16)).Name } catch {}
        @{id=$item.Id;name=$item.GetDescription();lang=$lang}
    });ConvertTo-Json -Compress -InputObject $names"""
    return json.loads(powershell(script).decode("utf-8-sig"))


def speak(text, voice, volume, cancel):
    script = r"""$msg=[Console]::In.ReadToEnd()|ConvertFrom-Json
    foreach ($item in $v.GetVoices()) {
        if (($msg.voice -and $item.Id -eq $msg.voice) -or (!$msg.voice -and $item.GetAttribute('Language') -match '^(804|404|c04|1004)(;|$)')) {
            $v.Voice=$item;break
        }
    }
    $v.Volume=[int]$msg.volume;[void]$v.Speak($msg.text,16)"""
    payload = json.dumps(dict(text=text, voice=voice, volume=round(100*max(0,min(1,volume)))), ensure_ascii=False)
    with subprocess.Popen(["powershell.exe","-NoProfile","-NonInteractive","-Command",BASE+script],
            stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW) as proc:
        proc.stdin.write(payload.encode("utf8"))
        proc.stdin.close()
        for _ in range(900):
            if proc.poll() is not None:
                return
            if cancel.wait(.1):
                break
        proc.terminate()
