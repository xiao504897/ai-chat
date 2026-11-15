import sqlite3 as sql

conn = sql.connect('chat.db')

cur = conn.cursor()
# conn.execute('''CREATE TABLE IF NOT EXISTS chat_sessions (
#     session_id TEXT PRIMARY KEY,
#     messages_json TEXT NOT NULL,
#     updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
# )''')

cur.execute('''select * from sqlite_master where type='table' and name='chat_sessions';''')
print(cur.fetchall())

cur.execute('''select count(*) from chat_sessions;''')
print(cur.fetchall())