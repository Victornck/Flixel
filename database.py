import sqlite3

conn = sqlite3.connect("users.db")
cursor = conn.cursor()

# ---------------------------------------------------
# TABELA DE USUÁRIOS
# ---------------------------------------------------
cursor.execute("""
CREATE TABLE IF NOT EXISTS users(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    profile_pic TEXT DEFAULT 'default.png'
)
""")

# ---------------------------------------------------
# TABELA DE POSTS
# ---------------------------------------------------
cursor.execute("""
CREATE TABLE IF NOT EXISTS posts(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    content TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    image TEXT,               -- ← ADICIONADO AQUI
    FOREIGN KEY(user_id) REFERENCES users(id)
)
""")

# ---------------------------------------------------
# TABELA DE SEGUIDORES
# ---------------------------------------------------
cursor.execute("""
CREATE TABLE IF NOT EXISTS followers(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    follower_id INTEGER NOT NULL,
    followed_id INTEGER NOT NULL,
    FOREIGN KEY(follower_id) REFERENCES users(id),
    FOREIGN KEY(followed_id) REFERENCES users(id)
)
""")

# ---------------------------------------------------
# ADICIONAR COLUNA profile_pic CASO NÃO EXISTA
# ---------------------------------------------------
cursor.execute("PRAGMA table_info(users)")
columns = [col[1] for col in cursor.fetchall()]

if "profile_pic" not in columns:
    cursor.execute("ALTER TABLE users ADD COLUMN profile_pic TEXT DEFAULT 'default.png'")
    print("✔ Coluna profile_pic adicionada!")
else:
    print("✔ Coluna profile_pic já existe.")

# ---------------------------------------------------
# ADICIONAR COLUNA image NA TABELA POSTS (CASO NÃO EXISTA)
# ---------------------------------------------------
cursor.execute("PRAGMA table_info(posts)")
post_columns = [col[1] for col in cursor.fetchall()]

if "image" not in post_columns:
    cursor.execute("ALTER TABLE posts ADD COLUMN image TEXT")
    print("✔ Coluna image adicionada!")
else:
    print("✔ Coluna image já existe.")

# ---------------------------------------------------
conn.commit()
conn.close()
print("Banco atualizado com sucesso!")
