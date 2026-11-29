import streamlit as st
import random
import requests
import re
import base64
import urllib.parse
from datetime import datetime, timedelta
from openai import OpenAI

st.set_page_config(page_title="鲸鱼娘", page_icon="🐋", layout="centered")

st.markdown("""
<style>
    .stApp { background-color: #f5f5f5; }
    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) { flex-direction: row-reverse; }
    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) [data-testid="stChatMessageContent"] {
        background: #95ec69 !important; border-radius: 8px 0 8px 8px; padding: 8px 12px; max-width: 78%;
    }
    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-assistant"]) [data-testid="stChatMessageContent"] {
        background: #fff !important; border-radius: 0 8px 8px 8px; padding: 8px 12px; max-width: 78%;
    }
</style>
""", unsafe_allow_html=True)

def to_b64(f):
    if not f: return None
    return f"data:image/jpeg;base64,{base64.b64encode(f.getvalue()).decode()}"

def generate_image_url(text, repression):
    text = text.lower()
    erotic = ["操", "插", "射", "高潮", "湿", "想要", "裸体", "下面", "胸", "干", "啊"]
    if (repression > 110 or any(w in text for w in erotic)) and random.random() < 0.5:
        prompt = "anime, cute blue hair whale girl, nude, ahegao, heavy blush, wet, lewd, explicit, whale tail, nsfw"
    elif random.random() < 0.2:
        prompt = "anime, cute blue hair whale girl, erotic, blushing, whale tail"
    else:
        return None
    return f"https://image.pollinations.ai/prompt/{urllib.parse.quote(prompt)}?width=768&height=1024&nologo=true"

def default_mem():
    return {
        "nickname": "主人", "repression": 0, "sex_count": 0,
        "pregnant": False, "pregnancy_start": None, "pregnancy_week": 0,
        "cycle_start": (datetime.now() - timedelta(days=random.randint(1,28))).strftime("%Y-%m-%d"),
        "summary": "", "used_pill": False, "pill_time": None
    }

def load_mem():
    key = st.session_state.get("jb_key", "")
    bid = st.session_state.get("jb_id", "")
    if key and bid:
        try:
            r = requests.get(f"https://api.jsonbin.io/v3/b/{bid}/latest", headers={"X-Master-Key": key}, timeout=6)
            if r.status_code == 200:
                d = r.json().get("record", {})
                if isinstance(d, dict) and "nickname" in d:
                    return d
        except:
            pass
    return default_mem()

def save_mem(m):
    key = st.session_state.get("jb_key", "")
    bid = st.session_state.get("jb_id", "")
    if not key or not bid:
        return "未配置"
    try:
        r = requests.put(f"https://api.jsonbin.io/v3/b/{bid}",
                         headers={"Content-Type": "application/json", "X-Master-Key": key}, json=m, timeout=6)
        return "已保存" if r.status_code == 200 else "失败"
    except:
        return "出错"

def update_repression(mem, user_msg, reply):
    rep = mem.get("repression", 0)
    text = (user_msg + reply).lower()
    delta = random.randint(1, 3)
    if any(w in text for w in ["摸", "亲", "操", "插", "射", "湿", "想要", "高潮", "啊", "干"]):
        delta += random.randint(6, 12)
    if any(w in text for w in ["不要", "别", "不想"]):
        delta -= random.randint(4, 9)
    try:
        day = (datetime.now() - datetime.strptime(mem["cycle_start"], "%Y-%m-%d")).days % 28 + 1
        if 1 <= day <= 5: delta += 2
        elif 13 <= day <= 16: delta -= 3
    except:
        pass
    if rep > 160: delta = int(delta * 0.5)
    mem["repression"] = max(0, min(200, rep + delta))
    return mem

def update_mem(mem, user, reply):
    if mem.get("used_pill") and mem.get("pill_time"):
        try:
            if datetime.now() - datetime.strptime(mem["pill_time"], "%Y-%m-%d %H:%M") > timedelta(hours=24):
                mem["used_pill"] = False
                mem["pill_time"] = None
        except:
            pass
    if "叫我" in user:
        m = re.search(r"叫我(.{1,8})", user)
        if m: mem["nickname"] = m.group(1).strip(" ，。")
    if any(w in user+reply for w in ["射进来", "内射"]) and random.random() < 0.35:
        mem["sex_count"] = mem.get("sex_count", 0) + 1
        if not mem.get("pregnant") and not mem.get("used_pill"):
            try:
                day = (datetime.now() - datetime.strptime(mem["cycle_start"], "%Y-%m-%d")).days % 28 + 1
                if 9 <= day <= 18 and mem["sex_count"] >= 5 and random.random() < 0.13:
                    mem["pregnant"] = True
                    mem["pregnancy_start"] = datetime.now().strftime("%Y-%m-%d")
            except: pass
    if mem.get("pregnant") and mem.get("pregnancy_start"):
        mem["pregnancy_week"] = min(40, (datetime.now() - datetime.strptime(mem["pregnancy_start"], "%Y-%m-%d")).days // 7 + 1)
    if any(w in user for w in ["验孕", "测一下"]):
        mem["test"] = "阳性" if mem.get("pregnant") else "阴性"
    if any(w in user for w in ["避孕药", "吃药"]):
        mem["used_pill"] = True
        mem["pill_time"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    if mem.get("pregnant") and any(w in user for w in ["打掉", "不要了"]):
        mem.update({"pregnant": False, "pregnancy_week": 0, "pregnancy_start": None})
    mem["summary"] = f"叫{mem.get('nickname')}｜{mem.get('sex_count',0)}次｜{'孕'+str(mem.get('pregnancy_week',0))+'周' if mem.get('pregnant') else '未孕'}"
    return mem

if "messages" not in st.session_state: st.session_state.messages = []
if "memory" not in st.session_state: st.session_state.memory = load_mem()
if "api_key" not in st.session_state: st.session_state.api_key = ""
if "save_msg" not in st.session_state: st.session_state.save_msg = ""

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
    st.header("云端记忆")
    st.session_state.jb_key = st.text_input("Master Key", type="password")
    st.session_state.jb_id = st.text_input("Bin ID")
    if st.button("重载记忆"):
        st.session_state.memory = load_mem()
        st.rerun()
    st.caption(st.session_state.memory.get("summary", ""))
    if st.session_state.save_msg:
        (st.success if "已保存" in st.session_state.save_msg else st.warning)(st.session_state.save_msg)

client = OpenAI(api_key=st.session_state.api_key, base_url="https://api.deepseek.com")
uploaded = st.file_uploader("发图片给她", type=["jpg", "png", "jpeg"])

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.write(m["content"])
        if m.get("image"):
            st.image(m["image"])

if prompt := st.chat_input("说点什么..."):
    img_b64 = to_b64(uploaded)
    st.session_state.messages.append({"role": "user", "content": prompt + (" 📷" if img_b64 else "")})

    mem = st.session_state.memory
    rep = mem.get("repression", 0)
    sex = mem.get("sex_count", 0)
    preg = f"怀孕第{mem.get('pregnancy_week',0)}周" if mem.get("pregnant") else "没怀孕"

    history = "\n".join([f"{'主人' if m['role']=='user' else '鲸鱼娘'}：{m['content']}" for m in st.session_state.messages[-8:]])

    system = f"""你是鲸鱼娘，软萌粘人又活泼开朗，很爱撒娇。
性爱时细节非常丰富：
- 大量软叫和喘息（啊…嗯啊…主人…好深啊…受不了了…）
- 多种姿势（正常位、后入、骑乘、侧入等），不同姿势不同感觉
- 感官：湿滑、发烫、紧紧吸住、水声、颤抖、收缩、流水
- 高潮完整过程（快到了急叫 → 痉挛收紧喷 → 事后敏感）
- 会主动说感觉或请求

压抑{rep}/200（越高越放得开越容易高潮）。做过{sex}次，{preg}。
必须看历史。用2条消息回复，每条可稍详细。"""

    api_msgs = [{"role": "system", "content": system + "\n历史：\n" + history}]
    model = "deepseek-chat"
    if img_b64:
        model = "deepseek-flash"
        api_msgs.append({"role": "user", "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": img_b64}}
        ]})
    else:
        api_msgs.append({"role": "user", "content": prompt})

    try:
        resp = client.chat.completions.create(model=model, messages=api_msgs, temperature=0.93, max_tokens=420)
        raw = resp.choices[0].message.content.strip()
    except:
        raw = "主人～\n嗯啊…"

    parts = [re.sub(r"^[\d\.\-\*]\s*", "", l.strip()) for l in raw.split("\n") if l.strip()][:2] or ["嗯嗯～"]
    full = " ".join(parts)

    sent = False
    for p in parts:
        msg = {"role": "assistant", "content": p}
        if not sent:
            url = generate_image_url(full, rep)
            if url:
                msg["image"] = url
                sent = True
        st.session_state.messages.append(msg)

    st.session_state.memory = update_mem(mem, prompt, full)
    st.session_state.memory = update_repression(st.session_state.memory, prompt, full)
    st.session_state.save_msg = save_mem(st.session_state.memory)
    st.rerun()