---
tags: [skill-creator]
max_turns: 50
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash, WebSearch, WebFetch]
---

my script enrich.py looks up each of my 50,000 product SKUs from our supplier's API and saves the results. it takes like 14 hours, and if it crashes halfway I lose everything and have to start over. the API allows 20 requests per second. can you make it way faster and less fragile?

Input files: enrich.py, items.csv
