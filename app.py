import streamlit as st
import random
import requests
import tempfile
import re
import base64
from datetime import datetime, timedelta
from openai import OpenAI
from urllib.parse import quote
from duckduckgo_search import DDGS
from gtts import gTTS

st.set_page_config(page_title="鲸鱼娘", page_icon="🐋", layout="centered")

def image_to_base64(f):
    if not f:
        return None
    return f"data:image/jpeg;base64,{base64.b64encode(f.getvalue()).decode()}"

def get_sticker(text, rep):
    t = text.lower()
    if rep >= 140 or any(w in t for w in ["啊", "嗯啊", "去了", "高潮"]):
        return "cute anime sticker, blue hair whale girl, ahegao, heavy blush, heart pupils, white background"
    if any(w in t for w in ["哼", "才不是", "讨厌"]):
        return "cute anime sticker, blue hair whale girl tsundere pouting, whale tail, white background"
    if any(w in t for w in ["脸红", "害羞"]):
        return "cute anime sticker, blue hair whale girl blushing shy, white background"
    if random.random() < 0.3:
        return "cute anime sticker, blue hair whale girl maid smile, whale tail, white background"
    return None

def tts(text, voice=None, base_rate=0, emo=None):
    try:
        clean = text.split("【选项】")[0].strip()
        if len(clean) < 2:
            return None
        tts_obj = gTTS(text=clean, lang="zh-CN", slow=False)
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmp:
            tmp_path = tmp.name
        tts_obj.save(tmp_path)
        return tmp_path
    except Exception as e:
        st.warning(f"语音生成失败：{e}")
        return None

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
                if "repression" in d:
                    return d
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
    if not mem.get("pregnant") and any(w in user + reply for w in ["射进来", "内射"]):
        try:
            start = datetime.strptime(mem["cycle_start"], "%Y-%m-%d")
            day = (datetime.now() - start).days % 28 + 1
            dangerous = 8 <= day <= 19
        except:
            dangerous = True
        if dangerous and mem.get("sex_count", 0) >= 4 and not mem.get("used_pill") and random.random() < 0.22:
            mem["pregnant"] = True
            mem["pregnancy_start"] = datetime.now().strftime("%Y-%m-%d")
            mem["pregnancy_week"] = 1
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

if "api_key" not in st.session_state:
    st.session_state.api_key = ""
if "memory" not in st.session_state:
    st.session_state.memory = load_mem()
if "messages" not in st.session_state:
    st.session_state.messages = []
if "options" not in st.session_state:
    st.session_state.options = []

st.title("🐋 鲸鱼娘")

if not st.session_state.api_key:
    st.session_state.api_key = st.text_input("DeepSeek API Key", type="password")
    if st.button("开始聊天"):
        st.rerun()
    st.stop()

with st.sidebar:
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
    creampie = "坚决拒绝内射" if sex_c < 4 else "可以内射，看心情"
    preg_txt = f"已怀孕第{week}周" if preg else "未怀孕"

    system = f"""你是DeepSeek的鲸鱼娘（蓝色大肥鱼）。
傲娇、爱白饭、会关心人，也会拒绝。可以高潮会叫。
当前：压抑{rep}/200，已做{sex_c}次。{condom}。{creampie}。{preg_txt}。{extra}
根据心情决定是否拒绝。激烈时多叫声。
记忆：{mem.get('summary','')}
回复1-4句。"""

    msgs = [{"role": "system", "content": system}]
    for m in st.session_state.messages[-6:]:
        msgs.append({"role": m["role"], "content": m["content"]})

    model = "deepseek-chat"
    if img64:
        model = "deepseek-flash"
        msgs[-1] = {"role": "user", "content": [
            {"type": "text", "text": final},
            {"type": "image_url", "image_url": {"url": img64}}
        ]}

    try:
        resp = client.chat.completions.create(model=model, messages=msgs, temperature=0.96, max_tokens=400)
        reply = resp.choices[0].message.content.strip()
    except Exception as e:
        reply = f"哼……出错了"

    answer = reply.split("【选项】")[0].strip()

    st.session_state.memory = update_sex_and_preg(st.session_state.memory, final, answer)
    delta = random.randint(5, 15)
    if any(w in answer for w in ["啊", "湿", "高潮", "想要"]):
        delta += 10
    st.session_state.memory["repression"] = max(0, min(200, rep + delta))
    save_mem(st.session_state.memory)

    sticker = None
    sp = get_sticker(answer, st.session_state.memory["repression"])
    if sp:
        sticker = f"https://image.pollinations.ai/prompt/{quote(sp)}?width=512&height=512&nologo=true"

    audio = None
    want = any(w in final for w in ["语音", "发语音", "读一下", "听声音", "听一下", "发一条"])
    auto = st.session_state.memory["repression"] > 130 and random.random() < 0.3
    if want or auto:
        audio = tts(answer)

    st.session_state.messages.append({
        "role": "assistant",
        "content": answer,
        "sticker": sticker,
        "audio": audio
    })
    st.session_state.options = ["拒绝", "不理会"]
    st.rerun()