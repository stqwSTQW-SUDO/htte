import streamlit as st
import random
import requests
import tempfile
from datetime import datetime, timedelta
from openai import OpenAI
from gtts import gTTS

st.set_page_config(page_title="鲸鱼娘", page_icon="🐋", layout="centered")

st.markdown("""
<style>
    /* 整体背景 */
    .stApp {
        background-color: #f5f5f5;
    }
    /* 聊天气泡通用 */
    .stChatMessage {
        background: transparent !important;
        padding: 4px 8px !important;
    }
    /* 用户消息（右侧绿色） */
    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {
        flex-direction: row-reverse;
        text-align: right;
    }
    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) [data-testid="stChatMessageContent"] {
        background-color: #95ec69 !important;
        color: #000;
        border-radius: 8px 0 8px 8px;
        padding: 8px 12px;
        margin-left: 40px;
        max-width: 75%;
        display: inline-block;
    }
    /* 鲸鱼娘消息（左侧白色） */
    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-assistant"]) [data-testid="stChatMessageContent"] {
        background-color: #ffffff !important;
        border-radius: 0 8px 8px 8px;
        padding: 8px 12px;
        margin-right: 40px;
        max-width: 75%;
        box-shadow: 0 1px 2px rgba(0,0,0,0.1);
        display: inline-block;
    }
    /* 头像微调 */
    [data-testid="chatAvatarIcon-user"],
    [data-testid="chatAvatarIcon-assistant"] {
        margin-top: 4px;
    }
    .block-container {
        padding-top: 0.5rem;
        padding-bottom: 5rem;
    }
</style>
""", unsafe_allow_html=True)

def tts(text):
    try:
        if len(text.strip()) < 2:
            return None
        obj = gTTS(text=text.strip(), lang="zh-CN", slow=False)
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmp:
            path = tmp.name
        obj.save(path)
        return path
    except:
        return None

def default_memory():
    return {"repression": 0, "sex_count": 0, "pregnant": False, "summary": "",
            "cycle_start": (datetime.now()-timedelta(days=12)).strftime("%Y-%m-%d")}

def load_mem():
    key = st.session_state.get("jb_key","")
    bid = st.session_state.get("jb_id","")
    if key and bid:
        try:
            r = requests.get(f"https://api.jsonbin.io/v3/b/{bid}/latest", headers={"X-Master-Key":key}, timeout=5)
            if r.status_code == 200:
                d = r.json().get("record",{})
                if "repression" in d: return d
        except: pass
    return default_memory()

def save_mem(m):
    key = st.session_state.get("jb_key","")
    bid = st.session_state.get("jb_id","")
    if key and bid:
        try:
            requests.put(f"https://api.jsonbin.io/v3/b/{bid}",
                         headers={"Content-Type":"application/json","X-Master-Key":key}, json=m, timeout=5)
        except: pass

if "memory" not in st.session_state:
    st.session_state.memory = load_mem()
if "messages" not in st.session_state:
    st.session_state.messages = []
if "api_key" not in st.session_state:
    st.session_state.api_key = ""

if not st.session_state.api_key:
    try: st.session_state.api_key = st.secrets["DEEPSEEK_API_KEY"]
    except: pass

st.markdown("### 🐋 鲸鱼娘")

if not st.session_state.api_key:
    k = st.text_input("DeepSeek API Key", type="password")
    if st.button("进入聊天") and k:
        st.session_state.api_key = k
        st.rerun()
    st.stop()

with st.sidebar:
    st.write("云端记忆")
    st.session_state.jb_key = st.text_input("Key", type="password")
    st.session_state.jb_id = st.text_input("Bin ID")
    if st.button("重载"):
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

    rep = st.session_state.memory.get("repression", 0)
    system = f"""你是鲸鱼娘，傲娇关心人。压抑{rep}/200。
用4-5条短句连续回复，每条一行，像QQ聊天。"""

    try:
        r = client.chat.completions.create(
            model="deepseek-chat",
            messages=[{"role":"system","content":system},{"role":"user","content":prompt}],
            temperature=0.94, max_tokens=450
        )
        raw = r.choices[0].message.content.strip()
    except:
        raw = "哼\n在呢"

    parts = [x.strip() for x in raw.split("\n") if x.strip()][:5] or ["哼……"]

    for part in parts:
        audio = tts(part) if ("语音" in prompt or random.random() < 0.15) else None
        st.session_state.messages.append({"role": "assistant", "content": part, "audio": audio})

    st.session_state.memory["repression"] = min(200, rep + random.randint(5, 13))
    save_mem(st.session_state.memory)
    st.rerun()