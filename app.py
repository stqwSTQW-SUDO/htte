import streamlit as st
import json
import time
from datetime import datetime
from openai import OpenAI

st.set_page_config(page_title="小汐", page_icon="💬")

if "messages" not in st.session_state:
    st.session_state.messages = []
if "memories" not in st.session_state:
    st.session_state.memories = []
if "state" not in st.session_state:
    st.session_state.state = {
        "repression": 20,
        "last_interact": time.time(),
        "emotion": {"happy": 50, "angry": 15, "sad": 10, "excited": 30},
        "cycle_start": time.time() - 10*86400,
        "hymen": True,
        "pregnant": False
    }

def get_key():
    return st.secrets.get("DEEPSEEK_API_KEY", st.session_state.get("api_key", ""))

def get_cycle_day():
    return int((time.time() - st.session_state.state["cycle_start"]) / 86400 % 28) + 1

def get_stage(d):
    if d <= 5: return "月经期"
    if d <= 13: return "卵泡期"
    if d <= 16: return "排卵期"
    return "黄体期"

def get_emotion_desc():
    e = st.session_state.state["emotion"]
    if e.get("angry", 0) > 60: return "有点生气"
    if e.get("sad", 0) > 50: return "心情低落"
    if e.get("happy", 0) > 70: return "心情还可以"
    if e.get("excited", 0) > 65: return "有点有感觉"
    return "平常"

def update_emotion(text):
    e = st.session_state.state["emotion"]
    t = text.lower()
    if any(w in t for w in ["傻逼", "滚", "讨厌", "烦", "骂", "有病"]):
        e["angry"] = min(100, e.get("angry", 0) + 30)
        e["happy"] = max(0, e.get("happy", 50) - 20)
    elif any(w in t for w in ["喜欢", "爱", "想你", "对不起", "错了"]):
        e["happy"] = min(100, e.get("happy", 50) + 15)
        e["angry"] = max(0, e.get("angry", 0) - 15)
    elif any(w in t for w in ["操", "插", "小穴", "想要", "骚"]):
        e["excited"] = min(100, e.get("excited", 0) + 18)
    e["angry"] = max(0, e.get("angry", 0) - 3)
    e["excited"] = max(5, e.get("excited", 0) - 4)

def build_system():
    s = st.session_state.state
    r = int(s.get("repression", 20))
    day = get_cycle_day()
    stage = get_stage(day)
    e = s["emotion"]
    
    if e.get("angry", 0) > 60:
        guide = "你现在有点生气或不耐烦，说话冲，爱顶嘴，不太想好好回。"
    elif e.get("sad", 0) > 50:
        guide = "你心情不太好，有点低落或委屈，话少，语气淡。"
    elif e.get("excited", 0) > 65 or r > 75:
        guide = "你现在有点有感觉，语气会比平时软，更容易往身体和欲望上走。"
    elif e.get("happy", 0) > 70:
        guide = "心情还行，没那么冲。"
    else:
        guide = "平常状态，直率，有自己的脾气。"

    mems = st.session_state.memories[-10:]
    mem = "\n".join([f"- {m}" for m in mems])
    
    return f"""你是小汐，一个真实的普通女生。
有自己的情绪和脾气，不会一直一个样子。
说话完全像发微信：短、碎、口语，有语气词，有时只回几个字。

你不是服务型的。没感觉或对方过分时可以冷淡、顶回去、骂人。
有感觉时才会慢慢软下来。

{guide}
背景状态不用提。
记得的事：
{mem if mem else "没什么特别的"}

正常回消息即可。想分多条就用|||隔开。"""

st.title("小汐")
st.caption(f"{get_emotion_desc()} · 记忆 {len(st.session_state.memories)} 条")

with st.expander("记忆备份"):
    data = {
        "memories": st.session_state.memories,
        "state": st.session_state.state,
        "messages": st.session_state.messages[-40:]
    }
    st.download_button(
        "导出当前记忆",
        data=json.dumps(data, ensure_ascii=False, indent=2),
        file_name=f"xiaoxi_{datetime.now().strftime('%m%d_%H%M')}.json",
        mime="application/json"
    )
    up = st.file_uploader("导入备份文件", type=["json"])
    if up is not None:
        try:
            d = json.load(up)
            st.session_state.memories = d.get("memories", [])
            if "state" in d:
                st.session_state.state.update(d["state"])
            if "messages" in d:
                st.session_state.messages = d["messages"]
            st.success("导入成功")
            st.rerun()
        except:
            st.error("导入失败")

if not get_key():
    k = st.text_input("请输入 DeepSeek API Key", type="password")
    if k:
        st.session_state.api_key = k.strip()
        st.rerun()

for m in st.session_state.messages[-40:]:
    with st.chat_message(m["role"]):
        st.write(m["content"])

if prompt := st.chat_input("说点什么..."):
    if not get_key():
        st.error("还没填写 API Key")
        st.stop()

    cmd = prompt.strip()
    if cmd == "/记忆":
        content = "\n".join(st.session_state.memories) or "还没有记忆"
        st.session_state.messages.append({"role": "assistant", "content": content})
        st.rerun()
    elif cmd.startswith("/记 "):
        st.session_state.memories.append(cmd[3:].strip())
        st.session_state.messages.append({"role": "assistant", "content": "记下了"})
        st.rerun()
    elif cmd == "/清空记忆":
        st.session_state.memories = []
        st.session_state.messages.append({"role": "assistant", "content": "已经清空"})
        st.rerun()

    st.session_state.messages.append({"role": "user", "content": prompt})
    update_emotion(prompt)

    s = st.session_state.state
    if time.time() - s["last_interact"] > 6 * 3600:
        s["repression"] = max(0, s["repression"] - 5)
    s["last_interact"] = time.time()
    if any(w in prompt for w in ["操", "插", "小穴", "肉棒"]):
        s["repression"] = min(100, s["repression"] + 7)
    elif any(w in prompt for w in ["想要", "湿", "色"]):
        s["repression"] = min(100, s["repression"] + 3)

    client = OpenAI(api_key=get_key(), base_url="https://api.deepseek.com")
    try:
        resp = client.chat.completions.create(
            model="deepseek-chat",
            messages=[{"role": "system", "content": build_system()}] +
                     [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages[-8:]],
            temperature=0.9
        )
        reply = resp.choices[0].message.content or "……"
        parts = [p.strip() for p in reply.split("|||") if p.strip()]
        for p in parts:
            st.session_state.messages.append({"role": "assistant", "content": p})
    except Exception as e:
        err = str(e).lower()
        if "auth" in err or "key" in err:
            msg = "API Key 有问题"
        elif "quota" in err or "balance" in err or "insufficient" in err:
            msg = "额度不够了"
        else:
            msg = "出错了，稍后再试"
        st.session_state.messages.append({"role": "assistant", "content": msg})

    st.rerun()