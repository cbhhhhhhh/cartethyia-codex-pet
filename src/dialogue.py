"""Persona constraints, the shared picture gallery, and explicit references to performed actions."""
from functools import lru_cache
import json
import os
import subprocess
from pathlib import Path
import random
import re

HERE = Path(__file__).resolve().parent
WEATHER = re.compile(r"天气|气象|气温|温度|湿度|降水|体感|摄氏|华氏|[℃℉]|[晴阴雨雪雾霜雷雹]|刮风|凉风|寒风|微风|风向|风速|风和日丽|风很大|多云|闷热|寒潮|酷热|转凉|阳光|日晒|humidity|weather|sunny|rain(?:y|ing)?\b|snow(?:y|ing)?\b|cloudy|forecast|temperature", re.I)
PLACES = ("北京 上海 天津 重庆 成都 杭州 苏州 宁波 广州 深圳 香港 澳门 台北 东京 大阪 京都 上海市 "
          "西安 武汉 南京 青岛 大连 沈阳 西宁 兰州 拉萨 乌鲁木齐 哈尔滨 石家庄 郑州 长沙 南昌 合肥 "
          "太原 济南 海口 福州 厦门 南宁 昆明 贵阳 银川 呼和浩特 长春 桂林 大理 丽江 敦煌 洛阳 "
          "中国 美国 日本 韩国 英国 法国 德国 俄罗斯 澳大利亚 加拿大 伦敦 巴黎 纽约 加州 硅谷 西雅图 "
          "长江 黄河 长城 西湖 泰山 珠峰 印度 意大利 威尼斯 罗马 柏林 莫斯科 新加坡 台湾 四川 云南 "
          "浙江 广东 江苏 山东 海南 新疆 湖北 湖南 陕西 广西 贵州 甘肃 青海 福建 吉林 河南 河北 山西 "
          "黑龙江 安徽 西藏 内蒙古 辽宁 宁夏 江西 索拉里斯 黎那汐塔 今州 拉古那 乘霄山 黑海岸 七丘 "
          "瑝珑 黎那汐塔地区 翡萨烈 维奥里亚 霜落港 狄萨莱 坎特蕾拉故乡 穗波 虹镇 港市归墟 稷廷 "
          "蒙德 璃月 稻妻 枫丹 须弥 Beijing Shanghai Paris Tokyo London Wuhan Rinascita Ragunna Septimont").split()
PLACE = re.compile("|".join(map(re.escape, PLACES)) +
                   r"|[\u3400-\u9fff]{2,8}(?:自治[区州县]|特别行政区|省会|[市县镇]区|市中心|县城|港口|山脉|群岛)|(?:来到|坐标在|位于|去过|来自|身处|走在)[\u3400-\u9fff]{2,8}(?:市|省|县|区|镇|村|城|岛|港|洲|山|河|湖)", re.I)
NEG = r"(?:不要|不许|不得|不准|不能|不可|禁止|切勿|避免|绝不|不再|不提|别|禁谈|禁用|不出现|不包含|never|avoid|do not|don't)"
def forbids(persona, topic):
    return any(re.search(NEG, clause, re.I) and re.search(topic, clause, re.I)
               for clause in re.split(r"[。！？；\n;!]", persona))


@lru_cache(maxsize=1)
def windows_places():
    source = HERE / "place-names-zh.txt"
    if not source.is_file():
        return {}
    groups = {}
    for name in source.read_text(encoding="utf8").splitlines():
        groups.setdefault(len(name), set()).add(name)
    return groups


@lru_cache(maxsize=192)
def local_place_name(sentence):
    if os.name == "nt":
        # Locally compiled jieba ns lexicon, plus proper names in Latin script.
        return bool(re.search(r"\b[A-Z][a-z]{2,}(?:[ -][A-Z][a-z]+)*\b", sentence)) or any(
            sentence[i:i+width] in words for width, words in windows_places().items()
            for i in range(len(sentence)-width+1))
    tagger = HERE.parent / "MacOS/pet-place"
    if tagger.is_file():
        try:
            result = subprocess.run([str(tagger)], input=sentence[:6000], text=True,
                                    capture_output=True, timeout=3)
            return result.stdout.strip() == "1"
        except (OSError, subprocess.TimeoutExpired):
            pass
    return False


def migrate_words(cfg):
    if "avoidWeather" in cfg or "avoidPlaces" in cfg:
        words = [w.strip() for w in re.split(r"[、，,\n]", cfg.get("blockedWords") or "") if w.strip()]
        enabled = [label for key, label in (("avoidPlaces", "地名"), ("avoidWeather", "天气")) if cfg.pop(key, False)]
        cfg["blockedWords"] = "，".join(dict.fromkeys(words + enabled)) or "地名，天气"
    cfg.setdefault("blockedWords", "地名，天气")
    return cfg


class Rules:
    def __init__(self, cfg):
        persona = cfg.get("persona") or ""
        self.weather = bool(cfg.get("avoidWeather") or forbids(persona, r"天气|气象|气温|weather"))
        self.places = bool(cfg.get("avoidPlaces") or forbids(persona, r"地名|城市名|地点|地理位置|现实城市|place names?|locations?"))
        self.extra = [x.strip() for x in re.split(r"[、，,\n]", cfg.get("blockedWords") or "") if x.strip()]
        self.weather |= "天气" in self.extra
        self.places |= "地名" in self.extra
        self.strict = bool(self.weather or self.places or self.extra)

    def allows(self, text):
        return not ((self.weather and WEATHER.search(text)) or
                    (self.places and (PLACE.search(text) or local_place_name(text))) or
                    any(x.casefold() in text.casefold() for x in self.extra))

    def instruction(self):
        parts = []
        if self.weather:
            parts.append("所有回复禁谈天气、气候和温度，即使用户问起也温和换一个话题。")
        if self.places:
            parts.append("不要说出真实或虚构的地名，绕开地点话题。")
        if self.extra:
            parts.append("不用以下词语：" + "、".join(self.extra))
        return "".join(parts)

    def safe_line(self):
        return next((x for x in ("我在。想让我陪你做点什么？", "我听着呢。", "嗯。", "…") if self.allows(x)), "")


def gallery(folder, pack="cartethyia"):
    pictures = {}
    if pack == "cartethyia":
        for item in json.loads((HERE / "web/gallery.json").read_text(encoding="utf8")):
            file = HERE / "web/portraits" / (item["id"] + ".png")
            if file.is_file():
                pictures[item["id"]] = dict(item, file=str(file))
    for path in sorted((folder / "stickers").glob("*")):
        if path.is_file() and not path.is_symlink() and path.suffix.lower() in (".png", ".jpeg", ".jpg"):
            key = "custom-" + path.name
            pictures[key] = dict(id=key, title=path.stem, description=path.stem, mood="custom", file=str(path))
    return pictures


@lru_cache(maxsize=8)
def behavior(pack="cartethyia"):
    if not re.fullmatch(r"[\w-]+", pack):
        return {}
    paths = [Path(os.environ.get("CODEX_HOME",Path.home()/".codex"))/"pets"/pack/"behavior.json",
             HERE/"pets"/pack/"behavior.json"]
    if pack == "cartethyia":
        paths.extend((HERE.parent/"art/pets/cartethyia/behavior.json", HERE.parent/"art/performances/behavior.json"))
    for path in paths:
        if path.is_file() and path.stat().st_size <= 512*1024:
            try:
                return json.loads(path.read_text(encoding="utf8"))
            except (ValueError,OSError):
                pass
    return {}


def eligible_pictures(pictures, rules):
    return [p for p in pictures.values() if rules.allows(p["title"]) and rules.allows(p["description"])]


def whisper_picture(pool, forced, enabled):
    if forced:
        return next((p for p in pool if p["id"] == forced), None)
    return random.choice(pool) if enabled and pool else None


def suggested_pictures(pool, enabled, limit):
    if not enabled:
        return []
    return pool[:limit] if limit > 0 else pool


MEDIA_TAG = re.compile(r"\[(图|动作)[:：]\s*([^\]\n]*)\]")


def visible_text(text):
    # A stream may end anywhere inside a control marker, even just after '['.
    clean = MEDIA_TAG.sub("", text)
    return re.sub(r"\[(?:动(?:作(?:[:：][^\]\n]*)?)?|图(?:[:：][^\]\n]*)?)?$", "",clean).rstrip()


def reply_media(text, pool, names):
    selected_action=""
    def take_action(match):
        nonlocal selected_action
        name=match[1].strip()
        if not selected_action and name in names:
            selected_action=name
        return ""
    body=re.sub(r"\[动作[:：]\s*([^\]\n]+?)\s*\]",take_action,text)
    if body!=text:
        body=re.sub(r"\n{2,}","\n",re.sub(r"[ \t]+$","",body,flags=re.M)).strip()
    match=re.search(r"\[图[:：]\s*([^\]\n]+?)\s*\]\s*$",body)
    if match and body[:match.start()].strip():
        hit=next((p for p in pool if p["title"]==match[1].strip()),None)
        if hit:
            return body[:match.start()].strip(),hit,selected_action
    return body.strip(),None,selected_action


def action_request(text, catalogue, last=""):
    if last in catalogue and re.search(r"再来一次|再[表演播做]一次|再来一遍|刚才那个再|刚刚那个再", text):
        return last
    if text.strip(" 。，！!?？") in catalogue:
        return text.strip(" 。，！!?？")
    if "换个动作" in text:
        pool = [k for k in catalogue if k != last]
        return random.choice(pool) if pool else ""
    aliases = {"行礼": "提裙行骑士礼", "行个礼": "提裙行骑士礼", "鞠躬": "提裙行骑士礼", "写字": "写下旅途一笔",
               "拆礼物": "拆开丝带礼物", "吹笛": "吹响旅人的短笛", "拉小提琴": "拉一段小提琴", "跳支舞": "城堡里的圆舞曲"}
    for term, title in aliases.items():
        if term in text and title in catalogue:
            return title
    if not re.search(r"表演|给我|演示|来个|来一|想看|能不能|跳|请你|再来|做个|做一|换个动作", text):
        return ""
    def score(name):
        if name in text:
            return 100 + len(name)
        return sum(1 for i in range(len(name)-1) if name[i:i+2] in text)
    ranked = sorted(((score(name), name) for name in catalogue), reverse=True)
    return ranked[0][1] if ranked and ranked[0][0] >= 2 else ""

def cue_line(name, rules, pack="cartethyia"):
    entry=behavior(pack).get("cues",{}).get(name,{})
    choices=[x for x in entry.get("lines",[]) if rules.allows(x)]
    return random.choice(choices) if choices else ""


def scene_picture(name, pool, pack="cartethyia"):
    ids=behavior(pack).get("cues",{}).get(name,{}).get("pictures",[])
    choices=[p["id"] for p in pool if p["id"] in ids]
    return random.choice(choices) if choices and random.random()<.5 else ""


def work_caption(stage, task, cfg):
    rules=Rules(cfg)
    if task and rules.allows(task):
        return task[:40] + ("…" if len(task)>40 else "")
    lines=behavior(cfg.get("pack","cartethyia")).get("work",{}).get(stage,{}).get("lines",[])
    choices=[line for line in lines if rules.allows(line)]
    return random.choice(choices) if choices else ""
