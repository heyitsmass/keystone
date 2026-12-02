---
tags: [skill-creator]
max_turns: 50
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash, WebSearch, WebFetch]
---

I'm making a little tower defense game in python with pygame. each frame every tower needs to pick a target: the enemy in its range that's furthest along the path. I want to support big waves, like 2000 enemies and 150 towers, at 60fps. my current approach is just looping over all enemies for each tower and it's already choppy at 500. can you write the targeting system for me? just the targeting module + a quick way to see it's fast enough, I'll wire it into my game.
