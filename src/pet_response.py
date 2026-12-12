"""Generate one reply for the configured route; apply the same speech rules on every route."""
import json
import sys
if sys.platform == "darwin":
    import bond
import re
from pathlib import Path
from characters import root as role_root
from dialogue import (HERE, Rules, gallery, action_request, behavior, eligible_pictures,
                      whisper_picture, suggested_pictures, reply_media, visible_text)
from providers import route, api_chat, codex_chat


def actions(pack="cartethyia"):
    resource = role_root(pack) / "repertoire.json"
    return [x["title"] for x in json.loads(resource.read_text(encoding="utf8")) if not x.get("system")] if resource.exists() else []


def answer(base, folder, cfg, history, user, whisper, mode, image, forced, last_action,
           last_picture, cancel, publish, retrieved_weather="", last_kind="", recent_picture=None, audit=None):
    source, model = route(cfg, whisper)
    rules = Rules(cfg)
    available = gallery(folder, cfg.get("pack", "cartethyia"))
    replay_picture = not whisper and last_picture in available and (
        bool(re.search(r"(刚才|上次|之前).{0,5}(那张|配图|图片|表情图)|再看.{0,4}(那张|配图)|同一张", user)) or
        last_kind == "picture" and bool(re.search(r"刚才那个再|再来一次|再来一遍", user)))
    if replay_picture:
        forced = last_picture
    if forced and forced not in available:
        raise ValueError("这张配图已移除")
    pack=cfg.get("pack","cartethyia")
    picks=eligible_pictures(available,rules)
    talking_actions=cfg.get("chatActions",True)
    names=[n for group in behavior(pack).get("categories",[]) for n in group["actions"] if rules.allows(n)] if talking_actions else []
    allowed=suggested_pictures(picks,cfg.get("chatImages",cfg.get("replyArt",True)),int(cfg.get("chatImageLimit",20)))
    selected=whisper_picture(picks,forced,whisper and mode!="dream" and cfg.get("whisperImages",cfg.get("replyArt",True)))
    if not whisper and not replay_picture and talking_actions:
        requested = action_request(user, actions(pack), last_action, pack)
    else:
        requested = ""
    persona = (cfg.get("persona") or "") + "\n" + rules.instruction()
    if sys.platform == "darwin":
        history = bond.recent(history,cfg)
        persona = bond.voice(cfg,rules) + "\n" + persona
    if not whisper:
        if allowed:
            persona += "\n可以在 JSON 的 text 正文末尾另起一行附 [图:名称]，最多一张。没有贴合语境的图就只说话。可选配图：" + "；".join(p["title"]+"（"+p["description"]+"）" for p in allowed)
        if names:
            persona += "\n确实想表演时，可在 text 末尾写 [动作:名称]；否则省略。可选动作：" + "、".join(names)

    memory = []
    if not whisper:
        for item in history[-max(0, int(cfg.get("rounds", 10))):] if cfg.get("rounds", 10) else []:
            if not all(rules.allows(item[k]) for k in ("user", "assistant")):
                continue
            label = available.get(item.get("picture"), {}).get("title", "")
            markers = " ".join("["+kind+":"+x+"]" for kind,x in (("动作",item.get("clip")),("图",label)) if x and rules.allows(x))
            memory.append(dict(user=item["user"], assistant=item["assistant"] + ("（" + markers + "）" if markers else "")))
    prompt = "结合人设说一句二十字以内的日常闲聊。" if whisper else user
    if not whisper and rules.strict and not rules.allows(user):
        prompt = "用户问到了人设要求避开的话题。不要复述原话，请自然地回应并换一个话题。"
    if mode == "dream":
        prompt = "你正在睡觉，嘟囔一句二十个字以内的梦话。半梦半醒，不要清醒地回应别人。"
    if selected and mode != "dream":
        prompt += "\n这句话会配「" + selected["title"] + "」：" + selected["description"] + "。配合画面说一句话，不要解释图片。"
    if whisper and mode!="dream" and cfg.get("_workStage") in ("thinking","working","review","waiting-for-approval"):
        prompt += "\n你在陪主人做事，可以轻声陪伴。不要猜测任务内容或宣告完成。"
    if requested and rules.allows(requested):
        prompt += "\n你正在表演：" + requested
    if cfg.get("localTime"):
        import time
        prompt += "\n本地时间 " + time.strftime("%H:%M")
    if retrieved_weather and not rules.weather and not rules.places:
        prompt += "\n" + retrieved_weather
    def request(instruction, **options):
        callback = (lambda _: None) if rules.strict or whisper else lambda part: publish(visible_text(part))
        messages = [{"role": "system", "content": persona +
                     '\n用简短中文交流。只返回 JSON，字段为 text、emotion（calm/happy/curious/sad/focused）、action（idle/waving/jumping/waiting/review/running/failed）。'}]
        for pair in memory:
            messages.extend([dict(role="user", content=pair["user"][:1200]),
                             dict(role="assistant", content=pair["assistant"][:1200])])
        messages.append(dict(role="user", content=instruction))
        if source == "api":
            return api_chat(cfg, model, messages, cancel, callback, image, **options)
        return codex_chat(base, model, messages, cancel, callback, image, **options)
    def infer(instruction):
        if audit:
            audit("start", source, None)
        observations = []
        options = {"observations": observations} if audit and sys.platform == "darwin" else {}
        try:
            result = request(instruction, **options)
        finally:
            if observations:
                try:
                    from metrics import record_attempts
                    record_attempts(source, model, observations)
                except (OSError, TypeError, AttributeError, ValueError, ImportError):
                    pass
        if audit and result:
            audit("result", source, result.get("usageTokens"))
        return result
    try:
        result = infer(prompt)
    except (RuntimeError, ValueError, OSError):
        if not whisper or cfg.get("chatSource") != source:
            raise
        fallback_source, fallback = route(cfg,False)
        if not (whisper and source == fallback_source and fallback and model != fallback and not cancel.is_set()):
            raise
        model = fallback
        result = infer(prompt)
    if not result or cancel.is_set():
        return None
    calls, reported = 1, [result.get("usageTokens")]
    if not rules.allows(reply_media(result["text"],allowed if not whisper else [],names if not whisper else [])[0]):
        result = infer("请换一句符合人设的简短回应。不要重复违规话题。" + rules.instruction())
        if not result or cancel.is_set():
            return None
        calls += 1
        reported.append(result.get("usageTokens"))
        if not rules.allows(reply_media(result["text"],allowed if not whisper else [],names if not whisper else [])[0]):
            result.update(text=rules.safe_line(), action="idle", emotion="calm")
    text, model_picture, model_action = reply_media(result["text"],allowed if not whisper else [],names if not whisper else [])
    if not text and not (model_action or requested):
        text=rules.safe_line()
        model_picture=None
    picture=selected or model_picture
    if not picture and not whisper and re.search(r"(换一张|(?:发|给|来|看).{0,5}(?:张图|配图|表情包|插画))",user):
        choices=[p for p in picks if p["id"]!=last_picture] or picks
        if choices:
            import random
            picture=random.choice(choices)
    if mode=="dream":
        picture=None
    result.update(text=text,route=source,calls=calls,reported=reported,clip=requested or model_action,
                  picture=picture["id"] if picture else "",art=[picture["file"]] if picture else [])
    return result
