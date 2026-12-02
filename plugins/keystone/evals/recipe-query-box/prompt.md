---
tags: [skill-creator]
max_turns: 50
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash, WebSearch, WebFetch]
---

I've got my recipe collection as json files in recipes/ (title, ingredients, tags, minutes). there's only ~300 now but I'm importing a big dataset later so it'll be more like 200k. I want a little search where I can type stuff like `chicken and (rice or noodles) -spicy time<30 tag:dinner` and get matching recipes back. python cli is fine for now, I might put a web UI on it later

Input files: recipes/
