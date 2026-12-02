"""Tiny personal notes CLI. Usage:
  python notes.py add "Title" "Body text"
  python notes.py list
  python notes.py show <id>
  python notes.py edit <id> "New body"
"""
import sys
from datetime import date

DB = "notes.csv"


def load():
    notes = []
    with open(DB) as f:
        lines = f.read().split("\n")
    for line in lines[1:]:
        if not line.strip():
            continue
        parts = line.split(",")
        nid, title = parts[0], parts[1]
        created = parts[-1]
        body = ",".join(parts[2:-1]).strip('"')
        notes.append({"id": int(nid), "title": title, "body": body, "created": created})
    return notes


def save(notes):
    out = "id,title,body,created\n"
    for n in notes:
        out += f'{n["id"]},{n["title"]},"{n["body"]}",{n["created"]}\n'
    with open(DB, "w") as f:
        f.write(out)


def main():
    cmd = sys.argv[1]
    notes = load()
    if cmd == "add":
        nid = max([n["id"] for n in notes] + [0]) + 1
        notes.append({"id": nid, "title": sys.argv[2], "body": sys.argv[3], "created": str(date.today())})
        save(notes)
        print("added", nid)
    elif cmd == "list":
        for n in notes:
            print(n["id"], n["title"])
    elif cmd == "show":
        for n in notes:
            if n["id"] == int(sys.argv[2]):
                print(n["title"])
                print(n["body"])
    elif cmd == "edit":
        for n in notes:
            if n["id"] == int(sys.argv[2]):
                n["body"] = sys.argv[3]
        save(notes)


if __name__ == "__main__":
    main()
