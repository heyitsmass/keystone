# shelf

My reading tracker. Plain Python, no installs, data lives in `books.json` next to the script.

## What I want it to do

1. **Add books and track status** - `add`, `start`, `finish` (want -> reading -> read, with a 1-5 rating when I finish)
2. **List my books** - `list`, optionally `--status reading` etc.
3. **Search** - `search le guin` matches title or author
4. **Log pages** - `log <id> <pages>` records how many pages I read today (or `--date 2024-05-01`)
5. **Stats** - `stats` (optionally `--year 2024`): books finished, pages read, average rating, my current reading streak and longest streak (a streak = consecutive days with at least one log entry)
6. **Import my old Bookly history** - `import bookly_export.csv`. Bookly's export is a mess: authors are "Last, First", dates come in a few different formats (slashed ones are day/month/year), ratings are sometimes "4", sometimes "4/5", sometimes stars, pages sometimes say "320 pages". Some of these books are already in shelf so don't add them twice.
7. **Year in books** - `export --year 2024 --out 2024.md` writes a markdown page I can paste into my blog: every book I finished that year with its rating, plus totals and my top rated
8. **Notion sync** - `sync` pushes my finished books into the "Reading" database in my Notion workspace. I have a Notion account but haven't set up an integration or anything yet.
