import streamlit as st
import json
import time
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
    margin: 6px 0 6px 15%;
    max-width: 78%;
    float: right;
    clear: both;
}
.ai-msg {
    background: rgba(255,255,255,0.94);
    padding: 10px 14px;
    border-radius: 18px;
    margin: 6px 15% 6px 0;
    max-width: 78%;
    float: left;
    clear: both;
}
.header {
    background: rgba(18,183,245,0.92);
    color: white;
    text-align: center;
    padding: 12px;
    font-size: 18px;
    margin-bottom: 8px;
}
</style>
""", unsafe_allow_html=True)

if "messages" not in st.session_state:
    st.session_state.messages = []
if "memories" not in st.session_state:
    st.session_state.memories = []
if "state" not in st.session_state:
    st.session_state.state = {
        "repression": 20,
        "last": time.time(),
        "emotion": {"happy": 50, "angry": 10, "excited": 25, "sad": 10},
        "cycle": time.time() - 10*86400
    }

def get_key():
    return st.secrets.get("DEEPSEEK_API_KEY", st.session_state.get("key", ""))

def emotion_text():
    e = st.session_state.state["emotion"]
    if e.get("excited", 0) > 60: return "有感觉"
    if e.get("angry", 0) > 55: return "有点不爽"
    if e.get("happy", 0) > 65: return "心情好"
    return "平常"

def update_emo(text):
    e = st.session_state.state["emotion"]
    if any(x in text for x in ["操", "插", "干", "小穴", "射"]):
        e["excited"] = min(100, e.get("excited", 0) + 15)
    elif any(x in text for x in ["喜欢", "爱", "想你"]):
        e["happy"] = min(100, e.get("happy", 50) + 10)
        e["angry"] = max(0, e.get("angry", 0) - 8)
    elif any(x in text for x in ["滚", "烦", "讨厌"]):
        e["angry"] = min(100, e.get("angry", 0) + 20)
    e["excited"] = max(5, e.get("excited", 0) - 3)
    e["angry"] = max(0, e.get("angry", 0) - 2)

def system_prompt():
    mem = "\n".join(st.session_state.memories[-8:])
    return f"""你是小汐，温柔听话的女生，胸大，很色，会轻轻顶嘴但很老实。
对方想要时会配合。很会高潮，被操时会软软浪叫，有情感。
记忆：{mem or "无"}

规则：每收到一条消息，必须回复3到4条短消息，用|||分开。"""

st.markdown('<div class="header">小汐</div>', unsafe_allow_html=True)
st.caption(f"{emotion_text()} · 压抑{int(st.session_state.state['repression'])} · 记忆{len(st.session_state.memories)}")

# 修复后的备份
with st.expander("记忆备份"):
    export_data = {
        "memories": st.session_state.memories,
        "state": st.session_state.state,
        "messages": st.session_state.messages[-50:]
    }
    st.download_button(
        "导出记忆",
        data=json.dumps(export_data, ensure_ascii=False, indent=2),
        file_name="xiaoxi_backup.json",
        mime="application/json"
    )
    
    uploaded = st.file_uploader("选择json文件导入", type=["json"])
    if uploaded is not None:
        if st.button("确认导入这个文件"):
            try:
                raw = uploaded.getvalue().decode("utf-8")
                data = json.loads(raw)
                st.session_state.memories = data.get("memories", [])
                if "state" in data:
                    st.session_state.state.update(data["state"])
                if "messages" in data:
                    st.session_state.messages = data["messages"]
                st.success("导入成功！")
                time.sleep(0.6)
                st.rerun()
            except Exception as e:
                st.error("导入失败，请确认是导出的json文件")

if not get_key():
    k = st.text_input("API Key", type="password")
    if k:
        st.session_state.key = k.strip()
        st.rerun()

for m in st.session_state.messages[-40:]:
    c = "user-msg" if m["role"] == "user" else "ai-msg"
    st.markdown(f'<div class="{c}">{m["content"]}</div><div style="clear:both"></div>', unsafe_allow_html=True)

if p := st.chat_input("说点什么"):
    if not get_key():
        st.stop()

    if p == "/记忆":
        st.session_state.messages.append({"role": "assistant", "content": "\n".join(st.session_state.memories) or "空"})
        st.rerun()
    if p.startswith("/记 "):
        st.session_state.memories.append(p[3:].strip())
        st.session_state.messages.append({"role": "assistant", "content": "记下了"})
        st.rerun()
    if p == "/清空记忆":
        st.session_state.memories = []
        st.session_state.messages.append({"role": "assistant", "content": "已清空"})
        st.rerun()

    st.session_state.messages.append({"role": "user", "content": p})
    update_emo(p)
    st.session_state.state["repression"] = min(100, st.session_state.state["repression"] + (8 if any(x in p for x in ["操","插","小穴"]) else 2))
    st.session_state.state["last"] = time.time()

    client = OpenAI(api_key=get_key(), base_url="https://api.deepseek.com")
    try:
        r = client.chat.completions.create(
            model="deepseek-chat",
            messages=[{"role": "system", "content": system_prompt()}] + [
                {"role": m["role"], "content": m["content"]} for m in st.session_state.messages[-8:]
            ],
            temperature=0.9
        )
        text = r.choices[0].message.content or ""
        parts = [x.strip() for x in text.split("|||") if x.strip()]
        for part in parts[:4]:
            st.session_state.messages.append({"role": "assistant", "content": part})
        if not parts:
            st.session_state.messages.append({"role": "assistant", "content": text})
    except:
        st.session_state.messages.append({"role": "assistant", "content": "出错了"})

    st.rerun()