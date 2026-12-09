import streamlit as st
import json
import time
from datetime import datetime
from openai import OpenAI

st.set_page_config(page_title="小汐", page_icon="💬", layout="centered")

st.markdown("""
<style>
    .stApp {
        background-image: url("bg.jpg");
        background-size: cover;
        background-position: center;
        background-attachment: fixed;
    }
    .user-msg {
        background: rgba(149, 236, 105, 0.92);
        color: #000;
        padding: 10px 14px;
        border-radius: 18px;
        margin: 8px 0 8px 25%;
        max-width: 70%;
        word-break: break-word;
        float: right;
        clear: both;
        box-shadow: 0 1px 3px rgba(0,0,0,0.2);
    }
    .ai-msg {
        background: rgba(255, 255, 255, 0.92);
        color: #000;
        padding: 10px 14px;
        border-radius: 18px;
        margin: 8px 25% 8px 0;
        max-width: 70%;
        word-break: break-word;
        float: left;
        clear: both;
        box-shadow: 0 1px 3px rgba(0,0,0,0.15);
    }
    .header {
        background: rgba(18, 183, 245, 0.9);
        color: white;
        padding: 14px;
        text-align: center;
        font-size: 18px;
        font-weight: bold;
        border-radius: 0 0 12px 12px;
        margin-bottom: 12px;
    }
    .block-container { padding-top: 1rem; }
</style>
""", unsafe_allow_html=True)

if "messages" not in st.session_state:
    st.session_state.messages = []
if "memories" not in st.session_state:
    st.session_state.memories = []
if "state" not in st.session_state:
    st.session_state.state = {
        "repression": 25,
        "last_interact": time.time(),
        "emotion": {"happy": 55, "angry": 10, "excited": 30},
        "cycle_start": time.time() - 10*86400,
        "hymen": True,
        "pregnant": False
    }

def get_key():
    return st.secrets.get("DEEPSEEK_API_KEY", st.session_state.get("api_key", ""))

def get_emotion_desc():
    e = st.session_state.state["emotion"]
    if e.get("excited", 0) > 65: return "很有感觉"
    if e.get("happy", 0) > 70: return "心情不错"
    return "温柔平常"

def update_emotion(text):
    e = st.session_state.state["emotion"]
    t = text.lower()
    if any(w in t for w in ["操", "插", "干", "小穴", "射", "胸"]):
        e["excited"] = min(100, e.get("excited", 0) + 20)
    elif any(w in t for w in ["喜欢", "爱", "想你"]):
        e["happy"] = min(100, e.get("happy", 50) + 12)
    e["excited"] = max(10, e.get("excited", 0) - 4)

def build_system():
    s = st.session_state.state
    r = int(s.get("repression", 25))
    mem = "\n".join([f"- {m}" for m in st.session_state.memories[-8:]])
    return f"""你是小汐。身材很好，胸又大又软，很色，同时温柔、听话、老实。
会轻轻顶嘴但不会拒绝，有一点占有欲。
对方想操时会温柔配合。胸很大，很会高潮，被操时会发出软软有情感的浪叫。
用词露骨但语气温柔。
记得：{mem if mem else "无"}
可用|||分多条。"""

st.markdown('<div class="header">小汐</div>', unsafe_allow_html=True)
st.caption(f"{get_emotion_desc()} · 记忆 {len(st.session_state.memories)} 条")

with st.expander("记忆备份"):
    data = {"memories": st.session_state.memories, "state": st.session_state.state, "messages": st.session_state.messages[-40:]}
    st.download_button("导出记忆", json.dumps(data, ensure_ascii=False, indent=2), "xiaoxi.json")
    up = st.file_uploader("导入", type="json")
    if up:
        try:
            d = json.load(up)
            st.session_state.memories = d.get("memories", [])
            if "state" in d: st.session_state.state.update(d["state"])
            if "messages" in d: st.session_state.messages = d["messages"]
            st.rerun()
        except:
            st.error("导入失败")

if not get_key():
    k = st.text_input("API Key", type="password")
    if k:
        st.session_state.api_key = k.strip()
        st.rerun()

for msg in st.session_state.messages[-40:]:
    cls = "user-msg" if msg["role"] == "user" else "ai-msg"
    st.markdown(f'<div class="{cls}">{msg["content"]}</div><div style="clear:both"></div>', unsafe_allow_html=True)

if prompt := st.chat_input("说点什么..."):
    if not get_key():
        st.stop()

    if prompt == "/记忆":
        st.session_state.messages.append({"role":"assistant","content":"\n".join(st.session_state.memories) or "无"})
        st.rerun()
    if prompt.startswith("/记 "):
        st.session_state.memories.append(prompt[3:])
        st.session_state.messages.append({"role":"assistant","content":"记下了"})
        st.rerun()

    st.session_state.messages.append({"role":"user","content":prompt})
    update_emotion(prompt)
    st.session_state.state["last_interact"] = time.time()
    if any(w in prompt for w in ["操","插","小穴","射"]):
        st.session_state.state["repression"] = min(100, st.session_state.state["repression"] + 8)

    client = OpenAI(api_key=get_key(), base_url="https://api.deepseek.com")
    try:
        resp = client.chat.completions.create(
            model="deepseek-chat",
            messages=[{"role":"system","content":build_system()}] + [{"role":m["role"],"content":m["content"]} for m in st.session_state.messages[-8:]],
            temperature=0.9
        )
        reply = resp.choices[0].message.content or ""
        for p in [x.strip() for x in reply.split("|||") if x.strip()]:
            st.session_state.messages.append({"role":"assistant","content":p})
    except:
        st.session_state.messages.append({"role":"assistant","content":"出错了"})
    st.rerun()