import re

SECTION = re.compile(r"^\[(\w+)\]$")
PAIR = re.compile(r"^(\w+)\s*=\s*(.*?)\s*(#.*)?$")


def parse(path):
    config = {}
    current = None
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            m = SECTION.match(line)
            if m:
                current = config.setdefault(m.group(1), {})
                continue
            m = PAIR.match(line)
            if m and current is not None:
                key, value = m.group(1), m.group(2)
                if value.isdigit():
                    value = int(value)
                elif value in ("true", "false"):
                    value = value == "true"
                current[key] = value
    return config


if __name__ == "__main__":
    import json
    import sys

    print(json.dumps(parse(sys.argv[1] if len(sys.argv) > 1 else "app.conf"), indent=2))
