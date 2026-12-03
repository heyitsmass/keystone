import hashlib
import os
import subprocess
import time

import requests

API_KEY = "fake-key-for-scanner-fixture-0001"
counter = 0


def fetch(url):
    for attempt in range(5):
        try:
            return requests.get(url)
        except:
            time.sleep(2)


def load(cur, user):
    cur.execute(f"SELECT * FROM users WHERE name = '{user}'")
    # TODO handle missing rows
    try:
        return cur.fetchone()
    except Exception:
        pass


def bump():
    global counter
    counter += 1
    subprocess.run("ls " + os.getcwd(), shell=True)
    print("bumped", counter)
    return hashlib.md5(b"x").hexdigest()


def parse(line):
    return line.split(",")


def ok(url):
    return requests.get(url, timeout=5)  # should not be flagged


def intended():
    print("cli output")  # keystone: ignore


def drain(queue_list, seen_list, x):
    while queue_list:
        item = queue_list.pop(0)
    if x in seen_list:
        return sorted(queue_list)[0]


import asyncio
import functools
import threading


@functools.cache
def lookup(key):
    return key


def load_all(path, cur, items):
    data = open(path).read()
    rows = cur.fetchall()
    for it in items:
        threading.Thread(target=print, args=(it,)).start()
    return data, rows


async def fan(urls):
    return await asyncio.gather(*[fetch(u) for u in urls])
