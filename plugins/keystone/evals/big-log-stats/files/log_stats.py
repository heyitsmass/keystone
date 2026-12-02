import re
import sys

import pandas as pd

LINE = re.compile(r'(\S+) - - \[(.*?)\] "(\S+) (\S+) \S+" (\d{3}) (\d+) ".*?" ".*?" rt=([\d.]+)')

path = sys.argv[1] if len(sys.argv) > 1 else "access.log"
with open(path) as f:
    lines = f.readlines()

rows = []
for line in lines:
    m = LINE.match(line)
    if m:
        ip, ts, method, url, status, size, rt = m.groups()
        rows.append({"ip": ip, "ts": ts, "status": int(status), "rt": float(rt)})

df = pd.DataFrame(rows)
df["ts"] = pd.to_datetime(df["ts"], format="%d/%b/%Y:%H:%M:%S %z")
df["hour"] = df["ts"].dt.floor("h")

print("Top 20 IPs:")
print(df["ip"].value_counts().head(20))
print()
print("Requests per hour by status:")
print(df.groupby(["hour", "status"]).size().unstack(fill_value=0))
print()
print("p95 response time:", df["rt"].quantile(0.95))
