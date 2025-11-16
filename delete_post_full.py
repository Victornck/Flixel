import sqlite3

DB_PATH = "users.db"

def listar_posts():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        SELECT posts.id, posts.user_id, users.username, posts.content
        FROM posts
        JOIN users ON users.id = posts.user_id
        ORDER BY posts.id DESC
    """)
    posts = cur.fetchall()
    conn.close()
    return posts

def apagar_post(post_id):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # Apaga comentários relacionados
    cur.execute("DELETE FROM comments WHERE post_id=?", (post_id,))
    # Apaga o post
    cur.execute("DELETE FROM posts WHERE id=?", (post_id,))

    conn.commit()
    conn.close()
    print(f"Post {post_id} e todos os comentários foram apagados!")

def main():
    posts = listar_posts()
    if not posts:
        print("Nenhum post encontrado.")
        return

    print("Posts disponíveis:")
    for p in posts:
        print(f"ID: {p[0]} | Autor: {p[2]} | Conteúdo: {p[3]}")

    try:
        post_id = int(input("Digite o ID do post que deseja apagar: "))
    except ValueError:
        print("ID inválido.")
        return

    if not any(p[0] == post_id for p in posts):
        print("ID não encontrado.")
        return

    apagar_post(post_id)

if __name__ == "__main__":
    main()

