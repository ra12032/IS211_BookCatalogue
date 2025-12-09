import sqlite3
from pathlib import Path

import requests
from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash
)

# ----------------- CONFIG -----------------

app = Flask(__name__)
app.config["SECRET_KEY"] = "change-this-secret-key"
DATABASE = "books.db"

GOOGLE_BOOKS_API_URL = "https://www.googleapis.com/books/v1/volumes"


# ----------------- DB HELPERS -----------------

def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create tables if they don't exist and insert a default user."""
    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        );
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            isbn TEXT NOT NULL,
            title TEXT NOT NULL,
            author TEXT,
            page_count INTEGER,
            average_rating REAL,
            thumbnail TEXT,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        """
    )

    # Create default user if missing
    cur.execute("SELECT * FROM users WHERE username = ?", ("student",))
    if cur.fetchone() is None:
        cur.execute(
            "INSERT INTO users (username, password) VALUES (?, ?)",
            ("student", "password"),
        )
        print("Created default user -> username: student, password: password")

    conn.commit()
    conn.close()


# ----------------- INITIALIZE DATABASE -----------------

# Run database setup ONCE at startup
if not Path(DATABASE).exists():
    print("Initializing database...")
init_db()


# ----------------- AUTH UTILS -----------------

def get_current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    conn = get_db_connection()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return user


def login_required(view_func):
    from functools import wraps

    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in first.", "warning")
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)

    return wrapped


# ----------------- ROUTES -----------------

@app.route("/")
def home():
    if session.get("user_id"):
        return redirect(url_for("list_books"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        conn = get_db_connection()
        user = conn.execute(
            "SELECT * FROM users WHERE username = ? AND password = ?",
            (username, password),
        ).fetchone()
        conn.close()

        if user:
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            flash("Logged in successfully.", "success")
            return redirect(url_for("list_books"))
        else:
            flash("Invalid username or password.", "danger")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


@app.route("/books")
@login_required
def list_books():
    user = get_current_user()
    conn = get_db_connection()
    books = conn.execute(
        """
        SELECT id, isbn, title, author, page_count,
               average_rating, thumbnail
        FROM books
        WHERE user_id = ?
        ORDER BY id DESC;
        """,
        (user["id"],),
    ).fetchall()
    conn.close()

    return render_template("books.html", books=books, user=user)


@app.route("/add", methods=["GET", "POST"])
@login_required
def add_book():
    user = get_current_user()

    if request.method == "POST":
        isbn = request.form.get("isbn", "").strip()

        if not isbn:
            flash("Please enter an ISBN.", "warning")
            return render_template("add_book.html", user=user)

        try:
            # Request book from Google API
            params = {"q": f"isbn:{isbn}"}
            response = requests.get(GOOGLE_BOOKS_API_URL, params=params, timeout=10)

            if response.status_code != 200:
                flash("Error contacting Google Books API.", "danger")
                return render_template("add_book.html", user=user)

            data = response.json()

            if "items" not in data or len(data["items"]) == 0:
                flash("No book found for that ISBN.", "warning")
                return render_template("add_book.html", user=user)

            volume = data["items"][0]["volumeInfo"]

            title = volume.get("title", "Unknown title")
            authors = volume.get("authors", ["Unknown author"])
            author = ", ".join(authors)
            page_count = volume.get("pageCount")
            average_rating = volume.get("averageRating")

            thumbnail = None
            if "imageLinks" in volume:
                thumbnail = volume["imageLinks"].get("thumbnail")

            conn = get_db_connection()
            conn.execute(
                """
                INSERT INTO books
                    (user_id, isbn, title, author,
                     page_count, average_rating, thumbnail)
                VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    user["id"],
                    isbn,
                    title,
                    author,
                    page_count,
                    average_rating,
                    thumbnail,
                ),
            )
            conn.commit()
            conn.close()

            flash("Book added!", "success")
            return redirect(url_for("list_books"))

        except Exception as e:
            print("ERROR:", e)
            flash("An error occurred while processing the ISBN.", "danger")

    return render_template("add_book.html", user=user)


@app.route("/delete/<int:book_id>", methods=["POST"])
@login_required
def delete_book(book_id):
    user = get_current_user()
    conn = get_db_connection()

    book = conn.execute(
        "SELECT * FROM books WHERE id = ? AND user_id = ?",
        (book_id, user["id"]),
    ).fetchone()

    if book:
        conn.execute("DELETE FROM books WHERE id = ?", (book_id,))
        conn.commit()
        flash("Book deleted.", "info")
    else:
        flash("Book not found.", "warning")

    conn.close()
    return redirect(url_for("list_books"))


# ----------------- MAIN -----------------

if __name__ == "__main__":
    app.run(debug=True)
