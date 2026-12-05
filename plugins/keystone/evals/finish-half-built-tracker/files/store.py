"""Loading and saving shelf data (a single JSON file)."""
import json
import os

DATA_FILE = os.environ.get(
    "SHELF_DATA",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "books.json"),
)

STATUSES = ("want", "reading", "read")


def load():
    if not os.path.exists(DATA_FILE):
        return {"next_id": 1, "books": [], "log": []}
    with open(DATA_FILE, encoding="utf-8") as f:
        return json.load(f)


def save(data):
    tmp = DATA_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, DATA_FILE)


def find_book(data, book_id):
    for book in data["books"]:
        if book["id"] == book_id:
            return book
    raise SystemExit(f"no book with id {book_id}")


def add_book(data, title, author, pages=None, status="want", rating=None, finished=None):
    book = {
        "id": data["next_id"],
        "title": title,
        "author": author,
        "pages": pages,
        "status": status,
        "rating": rating,
        "started": None,
        "finished": finished,
    }
    data["next_id"] += 1
    data["books"].append(book)
    return book
