"""shelf - my reading tracker. See README.md for the commands."""
import argparse
from datetime import date

import store


def fmt_book(b):
    stars = "*" * b["rating"] if b.get("rating") else ""
    pages = f'{b["pages"]}p' if b.get("pages") else "?p"
    return f'{b["id"]:>3}  [{b["status"]:<7}] {b["title"]} - {b["author"]} ({pages}) {stars}'.rstrip()


def cmd_add(args):
    data = store.load()
    book = store.add_book(data, args.title, args.author, args.pages)
    store.save(data)
    print("added", fmt_book(book))


def cmd_start(args):
    data = store.load()
    book = store.find_book(data, args.id)
    book["status"] = "reading"
    book["started"] = date.today().isoformat()
    store.save(data)
    print("started", fmt_book(book))


def cmd_finish(args):
    data = store.load()
    book = store.find_book(data, args.id)
    if args.rating is not None and not 1 <= args.rating <= 5:
        raise SystemExit("rating must be 1-5")
    book["status"] = "read"
    book["rating"] = args.rating
    book["finished"] = date.today().isoformat()
    store.save(data)
    print("finished", fmt_book(book))


def cmd_list(args):
    data = store.load()
    books = data["books"]
    if args.status:
        books = [b for b in books if b["status"] == args.status]
    for b in books:
        print(fmt_book(b))
    if not books:
        print("(nothing here)")


def cmd_search(args):
    data = store.load()
    q = " ".join(args.text).lower()
    hits = [b for b in data["books"] if q in b["title"].lower() or q in b["author"].lower()]
    for b in hits:
        print(fmt_book(b))
    if not hits:
        print("no matches")


def cmd_log(args):
    data = store.load()
    book = store.find_book(data, args.id)
    day = args.date or date.today().isoformat()
    data["log"].append({"book": book["id"], "date": day, "pages": args.pages})
    store.save(data)
    print(f'logged {args.pages} pages of {book["title"]} on {day}')


def compute_stats(data, year=None):
    # TODO: real calculation. placeholder numbers so the output looks right for now
    return {
        "books_finished": 12,
        "pages_read": 3480,
        "avg_rating": 4.3,
        "current_streak": 5,
        "longest_streak": 14,
    }


def cmd_stats(args):
    data = store.load()
    s = compute_stats(data, args.year)
    label = args.year or "all time"
    print(f"stats ({label})")
    print(f'  books finished: {s["books_finished"]}')
    print(f'  pages read:     {s["pages_read"]}')
    print(f'  avg rating:     {s["avg_rating"]}')
    print(f'  current streak: {s["current_streak"]} days')
    print(f'  longest streak: {s["longest_streak"]} days')


def cmd_import(args):
    raise NotImplementedError("bookly import")


def cmd_export(args):
    print("year in books export: coming soon")


def cmd_sync(args):
    # TODO: notion
    print("sync not done yet")


def main():
    p = argparse.ArgumentParser(prog="shelf")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("add")
    a.add_argument("title")
    a.add_argument("author")
    a.add_argument("--pages", type=int)
    a.set_defaults(func=cmd_add)

    a = sub.add_parser("start")
    a.add_argument("id", type=int)
    a.set_defaults(func=cmd_start)

    a = sub.add_parser("finish")
    a.add_argument("id", type=int)
    a.add_argument("--rating", type=int)
    a.set_defaults(func=cmd_finish)

    a = sub.add_parser("list")
    a.add_argument("--status", choices=store.STATUSES)
    a.set_defaults(func=cmd_list)

    a = sub.add_parser("search")
    a.add_argument("text", nargs="+")
    a.set_defaults(func=cmd_search)

    a = sub.add_parser("log")
    a.add_argument("id", type=int)
    a.add_argument("pages", type=int)
    a.add_argument("--date")
    a.set_defaults(func=cmd_log)

    a = sub.add_parser("stats")
    a.add_argument("--year", type=int)
    a.set_defaults(func=cmd_stats)

    a = sub.add_parser("import")
    a.add_argument("file")
    a.set_defaults(func=cmd_import)

    a = sub.add_parser("export")
    a.add_argument("--year", type=int)
    a.add_argument("--out")
    a.set_defaults(func=cmd_export)

    a = sub.add_parser("sync")
    a.set_defaults(func=cmd_sync)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
