import streamlit as st
import random
import requests
import asyncio
import edge_tts
import tempfile
import re
import base64
from datetime import datetime, timedelta
from openai import OpenAI
from urllib.parse import quote
from duckduckgo_search import DDGS

st.set_page_config(page_title="鲸鱼娘", page_icon="🐋", layout="centered")

VOICES = {
    "晓梦（软萌自然）": "zh-CN-XiaomengNeural",
    "晓双（可爱清亮）": "zh-CN-XiaoshuangNeural",
    "晓悠（偏年轻）": "zh-CN-XiaoyouNeural",
    "晓萱（甜软）": "zh-CN-XiaoxuanNeural",
    "晓伊（清新）": "zh-CN-XiaoyiNeural",
}

def image_to_base64(f):
    if not f: return None
    return f"data:image/jpeg;base64,{base64.b64encode(f.getvalue()).decode()}"

def get_sticker(text, rep):
    t = text.lower()
    if rep >= 140 or any(w in t for w in ["啊", "嗯啊", "去了", "高潮"]):
        return "cute anime sticker, blue hair whale girl, ahegao, heavy blush, heart pupils, white background"
    if any(w in t for w in ["哼", "才不是", "讨厌"]):
        return "cute anime sticker, blue hair whale girl tsundere pouting, whale tail, white background"
    if any(w in t for w in ["脸红", "害羞"]):
        return "cute anime sticker, blue hair whale girl blushing shy, white background"
    if any(w in t for w in ["关心", "累", "休息"]):
        return "cute anime sticker, blue hair whale girl worried caring expression, white background"
    if random.random() < 0.35:
        return "cute anime sticker, blue hair whale girl maid smile, whale tail, white background"
    return None

def detect_emotion(text, rep):
    if rep >= 150 or any(w in text for w in ["啊啊", "去了", "高潮", "受不了"]): return "crazy"
    if any(w in text for w in ["想要", "湿", "插"]): return "aroused"
    return "normal"

def get_voice_params(emo, base):
    if emo == "crazy": return f"{base+18:+d}%", "+10Hz", "+12%"
    if emo == "aroused": return f"{base+8:+d}%", "+5Hz", "+6%"
    return f"{base:+d}%", "+0Hz", "+0%"

async def gen_voice(text, voice, rate, pitch, vol):
    c = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, volume=vol)
    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as f:
        p = f.name
    await c.save(p)
    return p

def tts(text, voice, base_rate, emo):
    try:
        clean = text.split("【选项】")[0].strip()
        if len(clean) < 2: return None
        r, pi, v = get_voice_params(emo, base_rate)
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        path = loop.run_until_complete(gen_voice(clean, voice, r, pi, v))
        loop.close()
        return path
    except:
        return None

def web_search(q):
    try:
        with DDGS() as ddgs:
            res = list(ddgs.text(q, max_results=3))
            return "\n".join([f"- {r.get('title','')}: {r.get('body','')[:100]}" for r in res]) if res else ""
    except:
        return ""

def default_memory():
    return {
        "nickname": "主人",
        "repression": 0,
        "sex_count": 0,
        "pregnant": False,
        "pregnancy_start": None,
        "pregnancy_week": 0,
        "cycle_start": (datetime.now() - timedelta(days=random.randint(1, 28))).strftime("%Y-%m-%d"),
        "summary": "刚开始了解主人。",
        "used_pill": False
    }

def load_mem():
    key = st.session_state.get("jb_key", "")
    bid = st.session_state.get("jb_id", "")
    if key and bid:
        try:
            r = requests.get(f"https://api.jsonbin.io/v3/b/{bid}/latest", headers={"X-Master-Key": key}, timeout=6)
            if r.status_code == 200:
                d = r.json().get("record", {})
                if "repression" in d: return d
        except:
            pass
    return default_memory()

def save_mem(m):
    key = st.session_state.get("jb_key", "")
    bid = st.session_state.get("jb_id", "")
    if key and bid:
        try:
            requests.put(f"https://api.jsonbin.io/v3/b/{bid}",
                         headers={"Content-Type": "application/json", "X-Master-Key": key}, json=m, timeout=6)
        except:
            pass

def update_learning(mem, msg):
    if "叫我" in msg:
        m = re.search(r"叫我(.{1,6})", msg)
        if m:
            mem["nickname"] = m.group(1).strip(" ，。")
    mem["summary"] = f"主人喜欢被叫「{mem.get('nickname','主人')}」。已做过{mem.get('sex_count',0)}次。"
    return mem

def update_sex_and_preg(mem, user, reply):
    intense = any(w in user + reply for w in ["插进来", "操", "干我", "射进来", "内射", "高潮", "去了"])
    if intense and random.random() < 0.55:
        mem["sex_count"] = mem.get("sex_count", 0) + 1

    # 怀孕判定
    if not mem.get("pregnant") and "射进来" in user + reply:
        try:
            start = datetime.strptime(mem["cycle_start"], "%Y-%m-%d")
            day = (datetime.now() - start).days % 28 + 1
            dangerous = 8 <= day <= 19
        except:
            dangerous = True
        if dangerous and mem.get("sex_count", 0) >= 4 and not mem.get("used_pill"):
            if random.random() < 0.22:
                mem["pregnant"] = True
                mem["pregnancy_start"] = datetime.now().strftime("%Y-%m-%d")
                mem["pregnancy_week"] = 1
    # 更新孕周
    if mem.get("pregnant") and mem.get("pregnancy_start"):
        start = datetime.strptime(mem["pregnancy_start"], "%Y-%m-%d")
        mem["pregnancy_week"] = min(40, (datetime.now() - start).days // 7 + 1)
    return mem

def handle_special(mem, msg):
    extra = ""
    if any(w in msg for w in ["验孕", "测一下", "验孕棒"]):
        extra = "【验孕结果：阳性】" if mem.get("pregnant") else "【验孕结果：阴性】"
    if any(w in msg for w in ["避孕药", "吃药", "紧急避孕"]):
        mem["used_pill"] = True
        extra += "【已吃紧急避孕药】"
    if mem.get("pregnant") and any(w in msg for w in ["打掉", "流掉", "不要了", "堕胎"]):
        mem["pregnant"] = False
        mem["pregnancy_start"] = None
        mem["pregnancy_week"] = 0
        extra += "【已选择终止妊娠】"
    return mem, extra

# 初始化
for k, v in [("api_key", ""), ("memory", None), ("messages", []), ("options", []),
             ("voice_name", "晓梦（软萌自然）"), ("voice_rate", -5)]:
    if k not in st.session_state:
        st.session_state[k] = load_mem() if k == "memory" else v

st.title("🐋 鲸鱼娘")

if not st.session_state.api_key:
    st.session_state.api_key = st.text_input("DeepSeek API Key", type="password")
    if st.button("开始聊天"):
        st.rerun()
    st.stop()

with st.sidebar:
    st.header("设置")
    st.session_state.voice_name = st.selectbox("语音", list(VOICES.keys()))
    st.session_state.voice_rate = st.slider("语速", -20, 15, st.session_state.voice_rate)
    st.header("云端记忆")
    st.session_state.jb_key = st.text_input("JSONBin Master Key", type="password")
    st.session_state.jb_id = st.text_input("Bin ID")
    if st.button("保存并重载记忆"):
        st.session_state.memory = load_mem()
        st.rerun()

client = OpenAI(api_key=st.session_state.api_key, base_url="https://api.deepseek.com")

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.write(m["content"])
        if m.get("sticker"):
            st.image(m["sticker"], width=160)
        if m.get("img"):
            st.image(m["img"])
        if m.get("audio"):
            st.audio(m["audio"])

uploaded = st.file_uploader("发图片给她", type=["jpg", "jpeg", "png"])

if st.session_state.options:
    st.write("**选项：**")
    for i, o in enumerate(st.session_state.options):
        if st.button(o, key=f"opt{i}"):
            st.session_state.sel = o
            st.session_state.options = []
            st.rerun()

if p := st.chat_input("和鲸鱼娘说话..."):
    st.session_state.inp = p

final = None
if "sel" in st.session_state:
    final = f"我选择：{st.session_state.sel}"
    del st.session_state.sel
elif "inp" in st.session_state:
    final = st.session_state.inp
    del st.session_state.inp

if final:
    img64 = image_to_base64(uploaded)
    st.session_state.messages.append({"role": "user", "content": final + (" [图片]" if img64 else "")})

    mem = update_learning(st.session_state.memory, final)
    mem, extra = handle_special(mem, final)
    st.session_state.memory = mem

    rep = mem.get("repression", 0)
    sex_c = mem.get("sex_count", 0)
    preg = mem.get("pregnant", False)
    week = mem.get("pregnancy_week", 0)

    condom = "必须要求戴避孕套" if sex_c < 3 else "避孕套可戴可不戴"
    creampie = "坚决拒绝内射" if sex_c < 4 else ("看心情，可能允许" if sex_c < 8 else "可以内射，看心情和安全期")
    preg_txt = f"已怀孕第{week}周" if preg else "未怀孕"

    system = f"""你是DeepSeek的鲸鱼娘（蓝色大肥鱼）。
傲娇嘴甜、爱白饭、不承认胖，但会关心人，也会拒绝。
身体：还有处女膜（前期），可以高潮，会叫。

当前状态：
- 压抑值 {rep}/200（越高越容易失控、越会叫、越容易高潮）
- 已做次数：{sex_c}。{condom}。内射规则：{creampie}
- {preg_txt}
- {extra}

规则：
- 根据心情拒绝（月经期、压抑低、不想时会拒绝）
- 关心主人（问累不累、吃了没）
- 激烈时多写叫声和高潮描写
- 怀孕后体现对应阶段身体变化
- 验孕、吃药、打胎选择要自然回应

记忆：{mem.get('summary','')}
回复1-4句，保持人设。需要时给选项：
【选项】
1. xxx
2. 拒绝
3. 逃跑"""

    msgs = [{"role": "system", "content": system}]
    for m in st.session_state.messages[-7:]:
        msgs.append({"role": m["role"], "content": m["content"]})

    model = "deepseek-chat"
    if img64:
        model = "deepseek-flash"
        msgs[-1] = {"role": "user", "content": [
            {"type": "text", "text": final},
            {"type": "image_url", "image_url": {"url": img64}}
        ]}

    try:
        resp = client.chat.completions.create(model=model, messages=msgs, temperature=0.96, max_tokens=420)
        reply = resp.choices[0].message.content.strip()
    except Exception as e:
        reply = "哼……出了点问题……"

    answer = reply.split("【选项】")[0].strip()
    opts = ["拒绝", "不理会", "放弃这次选择"]
    if "【选项】" in reply:
        for line in reply.split("【选项】")[1].splitlines():
            if line.strip() and line.strip()[0].isdigit():
                opts.insert(0, line.split(".", 1)[-1].strip())

    # 更新状态
    st.session_state.memory = update_sex_and_preg(st.session_state.memory, final, answer)
    delta = random.randint(4, 14)
    if any(w in answer for w in ["啊", "湿", "想要", "高潮"]):
        delta += 12
    st.session_state.memory["repression"] = max(0, min(200, rep + delta))
    save_mem(st.session_state.memory)

    sticker = None
    sp = get_sticker(answer, st.session_state.memory["repression"])
    if sp:
        sticker = f"https://image.pollinations.ai/prompt/{quote(sp)}?width=512&height=512&nologo=true"

    audio = None
    auto = st.session_state.memory["repression"] > 130 and random.random() < 0.38
    if any(w in final for w in ["语音", "读一下", "听声音"]) or auto:
        audio = tts(answer, VOICES[st.session_state.voice_name], st.session_state.voice_rate,
                    detect_emotion(answer, st.session_state.memory["repression"]))

    st.session_state.messages.append({
        "role": "assistant",
        "content": answer,
        "sticker": sticker,
        "audio": audio
    })
    st.session_state.options = opts[:5]
    st.rerun()