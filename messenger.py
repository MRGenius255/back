import streamlit as st
import psycopg2
import os
from datetime import datetime
from streamlit_autorefresh import st_autorefresh

# --- CONFIG ---
st.set_page_config(page_title="Messenger", layout="wide")
st_autorefresh(interval=500, key="chatrefresh")  # 0.5 sec refresh

# --- DATABASE (POSTGRESQL) ---
DATABASE_URL = os.getenv("DATABASE_URL")

conn = psycopg2.connect(DATABASE_URL)
conn.autocommit = True
c = conn.cursor()

# --- INIT TABLES ---
c.execute("""
CREATE TABLE IF NOT EXISTS users (
    username TEXT PRIMARY KEY
)
""")

c.execute("""
CREATE TABLE IF NOT EXISTS chats (
    id SERIAL PRIMARY KEY,
    name TEXT,
    is_group INT
)
""")

c.execute("""
CREATE TABLE IF NOT EXISTS chat_members (
    chat_id INT,
    username TEXT
)
""")

c.execute("""
CREATE TABLE IF NOT EXISTS messages (
    id SERIAL PRIMARY KEY,
    chat_id INT,
    username TEXT,
    message TEXT,
    timestamp TEXT
)
""")

# --- STYLE ---
st.markdown("""
<style>
body {background-color:#0e1621;color:white;}
.message {padding:10px;border-radius:12px;margin:5px;max-width:70%;}
.me {background:#2b5278;margin-left:auto;}
.other {background:#182533;margin-right:auto;}
</style>
""", unsafe_allow_html=True)

# --- USER ---
if "username" not in st.session_state:
    st.session_state.username = ""

username = st.text_input("Enter username", st.session_state.username)
if username:
    st.session_state.username = username
    c.execute("INSERT INTO users (username) VALUES (%s) ON CONFLICT DO NOTHING", (username,))

if not st.session_state.username:
    st.stop()

# --- SIDEBAR ---
st.sidebar.title("💬 Chats")

# Private chat
with st.sidebar.expander("➕ New Private Chat"):
    user2 = st.text_input("Username")
    if st.button("Create Private"):
        c.execute("INSERT INTO chats (name, is_group) VALUES (%s, 0) RETURNING id", ("private",))
        chat_id = c.fetchone()[0]

        c.execute("INSERT INTO chat_members (chat_id, username) VALUES (%s, %s)", (chat_id, st.session_state.username))
        c.execute("INSERT INTO chat_members (chat_id, username) VALUES (%s, %s)", (chat_id, user2))
        st.rerun()

# Group chat
with st.sidebar.expander("👥 New Group"):
    group_name = st.text_input("Group name")
    members = st.text_input("Members comma separated")
    if st.button("Create Group"):
        c.execute("INSERT INTO chats (name, is_group) VALUES (%s, 1) RETURNING id", (group_name,))
        chat_id = c.fetchone()[0]

        c.execute("INSERT INTO chat_members (chat_id, username) VALUES (%s, %s)", (chat_id, st.session_state.username))
        for m in members.split(","):
            m = m.strip()
            if m:
                c.execute("INSERT INTO chat_members (chat_id, username) VALUES (%s, %s)", (chat_id, m))
        st.rerun()

# Load chats
c.execute("""
SELECT chats.id, chats.name, chats.is_group
FROM chats
JOIN chat_members ON chats.id = chat_members.chat_id
WHERE chat_members.username = %s
""", (st.session_state.username,))

chats = c.fetchall()

chat_dict = {}
for cid, name, is_group in chats:
    if is_group:
        title = f"👥 {name}"
    else:
        c.execute("SELECT username FROM chat_members WHERE chat_id=%s AND username!=%s",
                  (cid, st.session_state.username))
        other = c.fetchone()
        title = f"👤 {other[0] if other else 'Private'}"
    chat_dict[title] = cid

if not chat_dict:
    st.write("Create a chat")
    st.stop()

selected_chat = st.sidebar.radio("Chats", list(chat_dict.keys()))
chat_id = chat_dict[selected_chat]

# --- CHAT ---
st.title(selected_chat)

c.execute("SELECT username, message, timestamp FROM messages WHERE chat_id=%s ORDER BY id ASC", (chat_id,))
msgs = c.fetchall()

for user, msg, time in msgs:
    cls = "me" if user == st.session_state.username else "other"
    st.markdown(f'<div class="message {cls}"><b>{user}</b><br>{msg}<br><small>{time}</small></div>', unsafe_allow_html=True)

# --- INPUT ---
col1, col2 = st.columns([6,1])
with col1:
    text = st.text_input("", placeholder="Message...")

with col2:
    if st.button("➤"):
        if text:
            c.execute(
                "INSERT INTO messages (chat_id, username, message, timestamp) VALUES (%s, %s, %s, %s)",
                (chat_id, st.session_state.username, text, datetime.now().strftime("%H:%M:%S"))
            )
            st.rerun()
