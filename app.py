from flask import Flask, render_template, request, redirect, session, flash, url_for
import sqlite3
import os
from werkzeug.utils import secure_filename
from datetime import datetime

# -------------------------
# Configs e paths
# -------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "users.db")

UPLOAD_FOLDER_PROFILE = os.path.join(BASE_DIR, "static", "uploads", "profile_pics")
UPLOAD_FOLDER_POSTS = os.path.join(BASE_DIR, "static", "uploads", "posts")
os.makedirs(UPLOAD_FOLDER_PROFILE, exist_ok=True)
os.makedirs(UPLOAD_FOLDER_POSTS, exist_ok=True)

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif"}

# -------------------------
# App
# -------------------------
app = Flask(__name__)
app.secret_key = "chave_secreta_para_sessoes"
app.config["UPLOAD_FOLDER_PROFILE"] = UPLOAD_FOLDER_PROFILE
app.config["UPLOAD_FOLDER_POSTS"] = UPLOAD_FOLDER_POSTS

# -------------------------
# DB helpers
# -------------------------
def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def ensure_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # users
    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        profile_pic TEXT DEFAULT 'default.png'
    )
    """)

    # posts
    cur.execute("""
    CREATE TABLE IF NOT EXISTS posts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        content TEXT,
        image TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )
    """)

    # comments
    cur.execute("""
    CREATE TABLE IF NOT EXISTS comments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        post_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        content TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(post_id) REFERENCES posts(id),
        FOREIGN KEY(user_id) REFERENCES users(id)
    )
    """)
    conn.commit()
    conn.close()

ensure_db()

# -------------------------
# Util
# -------------------------
def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def save_post_image(file, prefix="post", identifier=None):
    """Save uploaded image and return filename, or None."""
    if not file or file.filename == "":
        return None
    if not allowed_file(file.filename):
        return None
    ext = file.filename.rsplit(".", 1)[1].lower()
    unique = os.urandom(6).hex()
    ident = identifier if identifier is not None else unique
    filename = secure_filename(f"{prefix}_{ident}_{unique}.{ext}")
    path = os.path.join(app.config["UPLOAD_FOLDER_POSTS"], filename)
    file.save(path)
    return filename

# -------------------------
# Routes
# -------------------------
@app.route("/")
def index():
    if "user_id" in session:
        return redirect("/home")
    return render_template("index.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "").strip()
        if not username or not password:
            flash("Preencha usuário e senha.")
            return redirect("/login")

        db = get_db()
        cur = db.cursor()
        cur.execute("SELECT id, username FROM users WHERE username=? AND password=?", (username, password))
        user = cur.fetchone()
        db.close()

        if user:
            session["user_id"] = user["id"]
            session["user"] = user["username"]
            flash("Bem vindo(a)!")
            return redirect("/home")
        else:
            flash("Usuário ou senha incorretos.")
    return render_template("login.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "").strip()

        if len(username) < 3 or len(password) < 4:
            flash("Usuário precisa ter >=3 e senha >=4 caracteres.")
            return redirect("/register")

        db = get_db()
        cur = db.cursor()

        try:
            cur.execute("INSERT INTO users(username,email,password) VALUES (?,?,?)",
                        (username, email, password))
            db.commit()
            flash("Conta criada! Faça login.")
            return redirect("/login")
        except sqlite3.IntegrityError:
            flash("Usuário ou email já cadastrados.")
        finally:
            db.close()

    return render_template("register.html")

# -------------------------
# Helper para criar post (usado por /home POST e /create_post)
# -------------------------
def _handle_create_post(user_id, req):
    content = req.form.get("content", "").strip() or None
    image_file = req.files.get("photo")
    image_name = None

    if image_file and allowed_file(image_file.filename):
        # usa user_id no nome para identificação
        image_name = save_post_image(image_file, prefix="post", identifier=user_id)

    if not content and not image_name:
        return False, "Post vazio!"

    db = get_db()
    cur = db.cursor()
    cur.execute("INSERT INTO posts(user_id, content, image) VALUES (?,?,?)",
                (user_id, content, image_name))
    db.commit()
    db.close()
    return True, "Post publicado!"

# -------------------------
# Feed / Home
# -------------------------
@app.route("/home", methods=["GET", "POST"])
def home():
    if "user_id" not in session:
        return redirect("/login")

    # suportamos POST aqui por compatibilidade com templates antigos
    if request.method == "POST":
        ok, msg = _handle_create_post(session["user_id"], request)
        flash(msg)
        return redirect("/home")

    db = get_db()
    cur = db.cursor()
    user_id = session["user_id"]

    # FEED (traz username e profile_pic do autor)
    cur.execute("""
        SELECT posts.id AS post_id, posts.user_id AS author_id, posts.content, posts.image, posts.created_at,
               users.username, users.profile_pic
        FROM posts
        JOIN users ON users.id = posts.user_id
        ORDER BY posts.id DESC
    """)
    posts_rows = cur.fetchall()

    posts = []
    for row in posts_rows:
        post = dict(row)
        cur.execute("""
            SELECT comments.id AS comment_id, comments.content AS text, comments.created_at, users.username
            FROM comments
            JOIN users ON users.id = comments.user_id
            WHERE comments.post_id=?
            ORDER BY comments.id ASC
        """, (post["post_id"],))
        post["comments"] = [dict(c) for c in cur.fetchall()] or []
        posts.append(post)

    db.close()
    return render_template("home.html", posts=posts, current_user_id=user_id)

# nova rota dedicada para criação de post (recomendada se seu home.html usa create_post)
@app.route("/create_post", methods=["POST"])
def create_post():
    if "user_id" not in session:
        flash("Faça login primeiro.")
        return redirect("/login")

    ok, msg = _handle_create_post(session["user_id"], request)
    flash(msg)
    return redirect("/home")

# -------------------------
# Atualizar FOTO DE PERFIL
# -------------------------
@app.route("/update_profile_pic", methods=["POST"])
def update_profile_pic():
    if "user_id" not in session:
        flash("Faça login primeiro.")
        return redirect("/login")

    file = request.files.get("photo")
    if not file or not allowed_file(file.filename):
        flash("Arquivo inválido.")
        return redirect(url_for("user_profile", username=session["user"]))

    ext = file.filename.rsplit(".", 1)[1].lower()
    unique = os.urandom(6).hex()
    filename = secure_filename(f"profile_{session['user_id']}_{unique}.{ext}")

    file.save(os.path.join(app.config["UPLOAD_FOLDER_PROFILE"], filename))

    db = get_db()
    cur = db.cursor()
    cur.execute("UPDATE users SET profile_pic=? WHERE id=?", (filename, session["user_id"]))
    db.commit()
    db.close()

    flash("Foto de perfil atualizada!")
    return redirect(url_for("user_profile", username=session["user"]))

# -------------------------
# Perfil público/privado
# -------------------------
@app.route("/user/<username>")
def user_profile(username):
    db = get_db()
    cur = db.cursor()

    cur.execute("SELECT * FROM users WHERE username=?", (username,))
    user = cur.fetchone()
    if not user:
        db.close()
        flash("Usuário não encontrado.")
        return redirect("/home")

    cur.execute("SELECT * FROM posts WHERE user_id=? ORDER BY id DESC", (user["id"],))
    posts_rows = cur.fetchall()

    posts = []
    for row in posts_rows:
        post = dict(row)
        cur.execute("""
            SELECT comments.id AS comment_id, comments.content AS text, comments.created_at, users.username
            FROM comments
            JOIN users ON users.id = comments.user_id
            WHERE comments.post_id=?
            ORDER BY comments.id ASC
        """, (post["id"],))
        post["comments"] = [dict(c) for c in cur.fetchall()] or []
        posts.append(post)

    db.close()
    return render_template("profile.html", user=dict(user), posts=posts, current_user_id=session.get("user_id"))

# -------------------------
# Logout
# -------------------------
@app.route("/logout")
def logout():
    session.clear()
    flash("Desconectado.")
    return redirect("/login")

# -------------------------
# Deletar post
# -------------------------
@app.route("/delete_post/<int:post_id>", methods=["POST"])
def delete_post(post_id):
    if "user_id" not in session:
        flash("Faça login primeiro.")
        return redirect("/login")

    db = get_db()
    cur = db.cursor()

    cur.execute("SELECT user_id, image FROM posts WHERE id=?", (post_id,))
    post = cur.fetchone()

    if not post:
        db.close()
        flash("Post não encontrado.")
        return redirect("/home")

    if post["user_id"] != session["user_id"]:
        db.close()
        flash("Você não pode apagar esse post.")
        return redirect("/home")

    # remover imagem do disco (se existir)
    try:
        if post["image"]:
            os.remove(os.path.join(app.config["UPLOAD_FOLDER_POSTS"], post["image"]))
    except Exception:
        pass

    # deletar comentários relacionados
    cur.execute("DELETE FROM comments WHERE post_id=?", (post_id,))

    # deletar post
    cur.execute("DELETE FROM posts WHERE id=?", (post_id,))
    db.commit()
    db.close()

    flash("Post apagado com sucesso.")
    return redirect("/home")

# -------------------------
# Editar post
# -------------------------
@app.route("/edit_post/<int:post_id>", methods=["GET", "POST"])
def edit_post(post_id):
    if "user_id" not in session:
        flash("Faça login primeiro.")
        return redirect("/login")

    db = get_db()
    cur = db.cursor()

    # busca o post
    cur.execute("SELECT * FROM posts WHERE id=?", (post_id,))
    post = cur.fetchone()

    if not post:
        db.close()
        flash("Post não encontrado.")
        return redirect("/home")

    # checar dono
    if post["user_id"] != session["user_id"]:
        db.close()
        flash("Você não pode editar esse post.")
        return redirect("/home")

    # PROCESSAR EDIÇÃO
    if request.method == "POST":
        new_content = request.form.get("content", "").strip()
        photo_file = request.files.get("photo")
        remove_photo = request.form.get("remove_photo")

        updated_image = post["image"]

        # remover foto atual
        if remove_photo and post["image"]:
            try:
                os.remove(os.path.join(app.config["UPLOAD_FOLDER_POSTS"], post["image"]))
            except Exception:
                pass
            updated_image = None

        # trocar por nova foto
        if photo_file and allowed_file(photo_file.filename):
            filename = save_post_image(photo_file, prefix="post", identifier=post_id)
            # excluir foto antiga, se existir
            if post["image"]:
                try:
                    os.remove(os.path.join(app.config["UPLOAD_FOLDER_POSTS"], post["image"]))
                except Exception:
                    pass
            updated_image = filename

        # atualizar no banco
        cur.execute("""
            UPDATE posts 
            SET content=?, image=?, updated_at=datetime('now')
            WHERE id=?
        """, (new_content, updated_image, post_id))

        db.commit()
        db.close()

        flash("Post atualizado!")
        return redirect("/home")

    db.close()
    # passar dicionário pro template (compatível com {{ post.image }} e {{ post.content }})
    return render_template("edit_post.html", post=dict(post))

# -------------------------
# Busca
# -------------------------
@app.route("/search", methods=["GET"])
def search():
    if "user_id" not in session:
        flash("Faça login primeiro.")
        return redirect("/login")

    query = request.args.get("query", "").strip()
    results = []

    if query:
        db = get_db()
        cur = db.cursor()
        cur.execute("SELECT id, username, profile_pic FROM users WHERE username LIKE ?", (f"%{query}%",))
        results = cur.fetchall()
        db.close()

    return render_template("search.html", results=results, query=query)

# -------------------------
# Comentários
# -------------------------
@app.route("/add_comment/<int:post_id>", methods=["POST"])
def add_comment(post_id):
    if "user_id" not in session:
        flash("Faça login primeiro.")
        return redirect("/login")

    text = request.form.get("text", "").strip()

    if not text:
        flash("Comentário vazio.")
        return redirect(request.referrer or "/home")

    db = get_db()
    cur = db.cursor()

    # verifica se o post existe
    cur.execute("SELECT id FROM posts WHERE id=?", (post_id,))
    post = cur.fetchone()

    if not post:
        db.close()
        flash("Post não encontrado.")
        return redirect("/home")

    # insere comentário
    cur.execute("""
        INSERT INTO comments (post_id, user_id, content)
        VALUES (?, ?, ?)
    """, (post_id, session["user_id"], text))

    db.commit()
    db.close()

    return redirect(request.referrer or "/home")

# -------------------------
# Run
# -------------------------
if __name__ == "__main__":
    app.run(debug=True)
