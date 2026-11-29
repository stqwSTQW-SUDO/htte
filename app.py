import streamlit as st
import random
import requests
import tempfile
import asyncio
import edge_tts
from datetime import datetime, timedelta
from openai import OpenAI

st.set_page_config(page_title="鲸鱼娘", page_icon="🐋", layout="centered")

st.markdown("""
<style>
    .stApp { background-color: #f5f5f5; }
    .stChatMessage { background: transparent !important; padding: 4px 8px !important; }
    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) { flex-direction: row-reverse; }
    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) [data-testid="stChatMessageContent"] {
        background-color: #95ec69 !important; border-radius: 8px 0 8px 8px; padding: 8px 12px; max-width: 75%;
    }
    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-assistant"]) [data-testid="stChatMessageContent"] {
        background-color: #ffffff !important; border-radius: 0 8px 8px 8px; padding: 8px 12px; max-width: 75%;
        box-shadow: 0 1px 2px rgba(0,0,0,0.08);
    }
</style>
""", unsafe_allow_html=True)

# 更好听的声音列表
VOICES = {
    "晓梦（推荐，软萌）": "zh-CN-XiaomengNeural",
    "晓双（可爱）": "zh-CN-XiaoshuangNeural",
    "晓伊（清新）": "zh-CN-XiaoyiNeural",
    "晓萱（甜）": "zh-CN-XiaoxuanNeural",
}

def tts(text, voice="zh-CN-XiaomengNeural"):
    try:
        clean = text.strip()
        if len(clean) < 2:
            return None
        communicate = edge_tts.Communicate(clean, voice, rate="-5%")
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmp:
            path = tmp.name
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(communicate.save(path))
        loop.close()
        return path
    except Exception as e:
        st.caption(f"语音暂不可用")
        return None

def default_memory():
    return {"repression": 0, "sex_count": 0, "pregnant": False, "summary": ""}

def load_mem():
    key = st.session_state.get("jb_key", "")
    bid = st.session_state.get("jb_id", "")
    if key and bid:
        try:
            r = requests.get(f"https://api.jsonbin.io/v3/b/{bid}/latest", headers={"X-Master-Key": key}, timeout=5)
            if r.status_code == 200:
                d = r.json().get("record", {})
                if isinstance(d, dict): return d
        except: pass
    return default_memory()

def save_mem(m):
    key = st.session_state.get("jb_key", "")
    bid = st.session_state.get("jb_id", "")
    if key and bid:
        try:
            requests.put(f"https://api.jsonbin.io/v3/b/{bid}",
                         headers={"Content-Type": "application/json", "X-Master-Key": key}, json=m, timeout=5)
        except: pass

if "memory" not in st.session_state:
    st.session_state.memory = load_mem()
if "messages" not in st.session_state:
    st.session_state.messages = []
if "api_key" not in st.session_state:
    st.session_state.api_key = ""
if "voice" not in st.session_state:
    st.session_state.voice = "晓梦（推荐，软萌）"

if not st.session_state.api_key:
    try: st.session_state.api_key = st.secrets["DEEPSEEK_API_KEY"]
    except: pass

st.markdown("### 🐋 鲸鱼娘")

if not st.session_state.api_key:
    k = st.text_input("API Key", type="password")
    if st.button("开始") and k:
        st.session_state.api_key = k
        st.rerun()
    st.stop()

with st.sidebar:
    st.session_state.voice = st.selectbox("声音", list(VOICES.keys()))
    st.session_state.jb_key = st.text_input("JSONBin Key", type="password")
    st.session_state.jb_id = st.text_input("Bin ID")
    if st.button("重载记忆"):
        st.session_state.memory = load_mem()
        st.rerun()

client = OpenAI(api_key=st.session_state.api_key, base_url="https://api.deepseek.com")

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.write(m["content"])
        if m.get("audio"):
            st.audio(m["audio"])

if prompt := st.chat_input("说点什么..."):
    st.session_state.messages.append({"role": "user", "content": prompt})

    system = "你是鲸鱼娘，傲娇关心人。用4-5条短句回复，每条一行。"
    try:
        r = client.chat.completions.create(
            model="deepseek-chat",
            messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            temperature=0.95, max_tokens=400
        )
        raw = r.choices[0].message.content.strip()
    except:
        raw = "哼……\n在呢"

    parts = [x.strip() for x in raw.split("\n") if x.strip()][:5] or ["哼"]

    voice_id = VOICES[st.session_state.voice]
    for part in parts:
        audio = None
        if any(w in prompt for w in ["语音", "读一下", "听声音", "发语音"]):
            audio = tts(part, voice_id)
        st.session_state.messages.append({"role": "assistant", "content": part, "audio": audio})

    st.session_state.memory["repression"] = min(200, st.session_state.memory.get("repression", 0) + 8)
    save_mem(st.session_state.memory)
    st.rerun()