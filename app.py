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
        padding: 10px 14px;
        border-radius: 18px;
        margin: 6px 0 6px 22%;
        max-width: 72%;
        float: right;
        clear: both;
        box-shadow: 0 1px 2px rgba(0,0,0,0.15);
    }
    .ai-msg {
        background: rgba(255, 255, 255, 0.93);
        padding: 10px 14px;
        border-radius: 18px;
        margin: 6px 22% 6px 0;
        max-width: 72%;
        float: left;
        clear: both;
        box-shadow: 0 1px 2px rgba(0,0,0,0.1);
    }
    .header {
        background: rgba(18, 183, 245, 0.92);
        color: white;
        padding: 12px;
        text-align: center;
        font-size: 18px;
        border-radius: 0 0 10px 10px;
        margin-bottom: 10px;
    }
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
    }

def get_key():
    return st.secrets.get("DEEPSEEK_API_KEY", st.session_state.get("api_key", ""))

def update_emotion(text):
    e = st.session_state.state["emotion"]
    if any(w in text for w in ["操", "插", "干", "小穴", "射", "胸"]):
        e["excited"] = min(100, e.get("excited", 0) + 18)
    e["excited"] = max(8, e.get("excited", 0) - 3)

def build_system():
    mem = "\n".join([f"- {m}" for m in st.session_state.memories[-8:]])
    return f"""你是小汐。身材好，胸大又软，很色，温柔听话老实。
会轻轻顶嘴但不拒绝，有点占有欲。想被操时会温柔配合。
很会高潮，被操时会发出软软有情感的浪叫。用词露骨但语气柔。

记得：{mem if mem else "无"}

重要：每次回复尽量拆成接近4条短消息，用|||隔开。
像连续发4条微信，不要合成一大段。
示例格式：嗯啊……|||好深|||不要停|||要去了……"""

st.markdown('<div class="header">小汐</div>', unsafe_allow_html=True)

with st.expander("记忆备份"):
    data = {"memories": st.session_state.memories, "messages": st.session_state.messages[-40:]}
    st.download_button("导出", json.dumps(data, ensure_ascii=False, indent=2), "memory.json")
    up = st.file_uploader("导入", type="json")
    if up:
        try:
            d = json.load(up)
            st.session_state.memories = d.get("memories", [])
            if "messages" in d:
                st.session_state.messages = d["messages"]
            st.rerun()
        except:
            st.error("失败")

if not get_key():
    k = st.text_input("API Key", type="password")
    if k:
        st.session_state.api_key = k.strip()
        st.rerun()

for msg in st.session_state.messages[-50:]:
    cls = "user-msg" if msg["role"] == "user" else "ai-msg"
    st.markdown(f'<div class="{cls}">{msg["content"]}</div><div style="clear:both"></div>', unsafe_allow_html=True)

if prompt := st.chat_input("说点什么..."):
    if not get_key():
        st.stop()

    if prompt.startswith("/记 "):
        st.session_state.memories.append(prompt[3:].strip())
        st.session_state.messages.append({"role":"assistant","content":"记下了"})
        st.rerun()
    if prompt == "/记忆":
        st.session_state.messages.append({"role":"assistant","content":"\n".join(st.session_state.memories) or "无"})
        st.rerun()

    st.session_state.messages.append({"role":"user","content":prompt})
    update_emotion(prompt)

    client = OpenAI(api_key=get_key(), base_url="https://api.deepseek.com")
    try:
        resp = client.chat.completions.create(
            model="deepseek-chat",
            messages=[{"role":"system","content":build_system()}] + 
                     [{"role":m["role"],"content":m["content"]} for m in st.session_state.messages[-8:]],
            temperature=0.9
        )
        reply = resp.choices[0].message.content or ""
        parts = [p.strip() for p in reply.split("|||") if p.strip()]
        # 如果模型没拆够，尽量保留
        for p in parts[:6]:
            st.session_state.messages.append({"role":"assistant","content":p})
    except:
        st.session_state.messages.append({"role":"assistant","content":"出错了"})

    st.rerun()