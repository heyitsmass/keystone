#!/usr/bin/env python3
"""Install keystone into OpenCode, generated from the Claude Code plugin in plugins/keystone.

  python opencode/install.py                  # global: ~/.config/opencode ($XDG_CONFIG_HOME/opencode if set)
  python opencode/install.py --project DIR    # one project: DIR/.opencode
  python opencode/install.py --uninstall      # remove exactly what was installed (add --project DIR for a project)
  python opencode/install.py --dry-run ...    # print the actions, change nothing
  python opencode/install.py --opencode-version 1   # plugins for OpenCode 1.x (default: what `opencode --version` says)

OpenCode 1.x and 2.x take different plugins (1.x's legacy plugin API, 2.x's V2 API), templated in
opencode/v1/ and opencode/v2/. The installer asks `opencode --version` which set to install; when
opencode isn't on PATH or its version can't be read, it installs the 2.x set. Both sets install to
the same paths, so re-running after an OpenCode upgrade swaps them in place.

What lands where, under the target directory:
  skills/<name>/                   the 14 disciplines (SKILL.md + references/), loaded with the `skill` tool
  commands/keystone.md             /keystone, the router
  commands/keystone/<name>.md      /keystone/<name> (/keystone:<name> in Claude Code)
  keystone/scripts/slop_scan.py    the scanner
  keystone/scripts/ledger_gate.py  the completion-ledger gate
  keystone/scripts/keystone_hook.py  the session guards (loop guard, context and ledger reminders)
  plugins/keystone-slop-scan.js    scans files after edits and shows findings to the model, like the Claude hook
  plugins/keystone-ledger-gate.js  when a session goes idle with open ledger rows, prompts it to keep going,
                                   like the Claude Stop hook
  plugins/keystone-guards.js       runs the session guards on tool calls and compaction, like the Claude
                                   SessionStart/PostToolUse hooks
  keystone/.install-manifest.json  what was installed, so re-runs update in place and --uninstall is exact

Re-running updates in place. Files that already exist and weren't installed by keystone are
left alone unless --force. Stdlib only, Python 3.10+.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
PLUGIN = HERE.parent / "plugins" / "keystone"

MANIFEST_REL = "keystone/.install-manifest.json"
SCRIPTS = ("slop_scan.py", "ledger_gate.py", "keystone_hook.py")  # copied to keystone/scripts/
# OpenCode plugins: template opencode/v<major>/<name> -> plugins/<name>, and the script each one runs.
PLUGINS = (
    ("keystone-slop-scan.js", "__KEYSTONE_SCANNER__", "slop_scan.py"),
    ("keystone-ledger-gate.js", "__KEYSTONE_LEDGER_GATE__", "ledger_gate.py"),
    ("keystone-guards.js", "__KEYSTONE_HOOK__", "keystone_hook.py"),
)
OPENCODE_MAJORS = (1, 2)  # OpenCode versions with a plugin set; the newest is the default
VERSION_RE = re.compile(r"(?<![\w.])v?((\d+)\.\d+(?:\.\d+)?)")  # "1.19.6", "opencode v2.4.5"
VERSION_TIMEOUT_S = 20
SHARED_DIRS = {"skills", "commands", "plugins"}  # OpenCode's own folders; never removed unless we created them
COMMAND_NOTE = "Keystone skills named below (e.g. `framing`) are loaded with the `skill` tool."

ROOT_VAR = "${CLAUDE_PLUGIN_ROOT}"
FORBIDDEN = (ROOT_VAR, "/keystone:")
SKILL_REF_RE = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT\}/skills/([A-Za-z0-9_-]+)/")  # keystone: ignore (markdown, not JSON)
COMMAND_REF_RE = re.compile(r"/keystone:([a-z0-9-]+)")
KEY_RE = re.compile(r"^([A-Za-z0-9_-]+):\s*(.*)$")
SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")  # OpenCode's rule for skill names
SHELL_SAFE_RE = re.compile(r"[A-Za-z0-9_./:+~-]+")  # runs unquoted in bash, zsh, PowerShell and cmd


class InstallError(Exception):
    pass


@dataclass
class Skill:
    name: str
    description: str
    command: bool
    body: str
    folder: Path


def yaml_scalar(raw: str, where: str) -> str:
    """Unquote a one-line YAML scalar (the only kind the skill frontmatter uses)."""
    if len(raw) >= 2 and raw[0] == raw[-1] == '"':
        try:
            return json.loads(raw)  # JSON escapes are a subset of YAML's; covers the \" used here
        except json.JSONDecodeError as e:
            raise InstallError(f"{where}: can't read double-quoted value {raw[:40]!r}...: {e}") from e
    if len(raw) >= 2 and raw[0] == raw[-1] == "'":
        return raw[1:-1].replace("''", "'")
    return raw


def parse_skill(skill_md: Path) -> Skill:
    where = skill_md.relative_to(PLUGIN).as_posix()
    lines = skill_md.read_text(encoding="utf-8").split("\n")
    if not lines or lines[0].strip() != "---":
        raise InstallError(f"{where}: no frontmatter")
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        raise InstallError(f"{where}: frontmatter not closed")
    fields = {}
    for line in lines[1:end]:
        m = KEY_RE.match(line)
        if m:
            fields[m.group(1)] = yaml_scalar(m.group(2).strip(), where)
    name = fields.get("name", "")
    if name != skill_md.parent.name or not SKILL_NAME_RE.match(name):
        raise InstallError(f"{where}: name {name!r} must match the folder and be lowercase-hyphenated")
    if not fields.get("description"):
        raise InstallError(f"{where}: missing description")
    return Skill(
        name=name,
        description=fields["description"],
        command=fields.get("disable-model-invocation", "").lower() == "true",
        body="\n".join(lines[end + 1:]),
        folder=skill_md.parent,
    )


def python_exe() -> str:
    """The interpreter to bake into the plugin and skill text. Inside a venv, prefer the base
    interpreter, which outlives the venv (the scanner is stdlib only)."""
    exe = sys.executable
    base = getattr(sys, "_base_executable", None)
    if sys.prefix != sys.base_prefix and base and Path(base).is_file():
        exe = base
    if not exe:
        return "python" if os.name == "nt" else "python3"
    return Path(exe).as_posix()


def shell_python(exe: str) -> str:
    """How skill text spells the interpreter for the model's shell. OpenCode's shell tool is
    PowerShell on many Windows setups, where a quoted program path is a syntax error, so use
    the absolute path unquoted when it is shell-safe and the PATH name otherwise."""
    if SHELL_SAFE_RE.fullmatch(exe):
        return exe
    return "python" if os.name == "nt" else "python3"


class Generator:
    def __init__(self, target: Path, python: str, skills: list[Skill]):
        root = target.as_posix()
        self.skills_dir = f"{root}/skills"
        self.scripts_dir = f"{root}/keystone/scripts"
        self.shell_py = shell_python(python)
        self.disciplines = {s.name for s in skills if not s.command}

    def rewrite(self, text: str, where: str) -> str:
        text = text.replace(f'python "{ROOT_VAR}/scripts/', f'{self.shell_py} "{self.scripts_dir}/')
        text = text.replace(f"{ROOT_VAR}/scripts/", f"{self.scripts_dir}/")

        def skill_ref(m: re.Match[str]) -> str:
            if m.group(1) not in self.disciplines:
                raise InstallError(f"{where}: refers to skills/{m.group(1)}/, which is not installed as an OpenCode skill")
            return f"{self.skills_dir}/{m.group(1)}/"

        text = SKILL_REF_RE.sub(skill_ref, text)
        return COMMAND_REF_RE.sub(lambda m: f"/keystone/{m.group(1)}", text)


def build(target: Path, python: str, opencode_major: int) -> dict[str, bytes]:
    """Every file to install, as {path relative to target: content}. Nothing touches disk."""
    skills = [parse_skill(p) for p in sorted((PLUGIN / "skills").glob("*/SKILL.md"))]
    if not skills:
        raise InstallError(f"no skills found under {PLUGIN}")
    gen = Generator(target, python, skills)
    files: dict[str, bytes] = {}

    for s in skills:
        where = f"skills/{s.name}/SKILL.md"
        desc = json.dumps(gen.rewrite(s.description, where), ensure_ascii=False)
        body = gen.rewrite(s.body, where)
        extras = [
            p for p in s.folder.rglob("*")
            if p.is_file() and p.name != "SKILL.md" and not p.name.startswith(".") and "__pycache__" not in p.parts
        ]
        if s.command:
            if extras:
                raise InstallError(f"skills/{s.name}/ is a command but has extra files; OpenCode commands are single files")
            rel = "commands/keystone.md" if s.name == "keystone" else f"commands/keystone/{s.name}.md"
            text = f"---\ndescription: {desc}\n---\n\n{COMMAND_NOTE}\n\n{body.lstrip(chr(10))}"
            files[rel] = text.encode("utf-8")
            continue
        files[f"skills/{s.name}/SKILL.md"] = f"---\nname: {s.name}\ndescription: {desc}\n---\n{body}".encode("utf-8")
        for extra in sorted(extras):
            sub = extra.relative_to(s.folder).as_posix()
            data = extra.read_bytes()
            try:
                data = gen.rewrite(data.decode("utf-8"), f"skills/{s.name}/{sub}").encode("utf-8")
            except UnicodeDecodeError:
                pass  # binary asset: copy as is
            files[f"skills/{s.name}/{sub}"] = data

    for script in SCRIPTS:
        files[f"keystone/scripts/{script}"] = (PLUGIN / "scripts" / script).read_bytes()

    for name, script_placeholder, script in PLUGINS:
        template = f"v{opencode_major}/{name}"
        js = (HERE / template).read_text(encoding="utf-8")
        for placeholder, value in (("__KEYSTONE_PYTHON__", python), (script_placeholder, f"{gen.scripts_dir}/{script}")):
            if js.count(f'"{placeholder}"') != 1:
                raise InstallError(f"{template}: expected exactly one \"{placeholder}\"")
            js = js.replace(f'"{placeholder}"', json.dumps(value))
        files[f"plugins/{name}"] = js.encode("utf-8")

    leftovers = [
        f"  {rel}: {token}" for rel, data in sorted(files.items())
        for token in FORBIDDEN if token.encode("utf-8") in data
    ]
    if leftovers:
        raise InstallError("Claude Code-only references survived the rewrite:\n" + "\n".join(leftovers))
    return files


# ---- disk side ---------------------------------------------------------------------------------

def default_target() -> Path:
    # OpenCode (1.19 and 2.x) uses xdg-basedir on every OS, Windows included: $XDG_CONFIG_HOME or ~/.config.
    xdg = os.environ.get("XDG_CONFIG_HOME", "")
    base = Path(xdg) if xdg and Path(xdg).is_absolute() else Path.home() / ".config"
    return base / "opencode"


def safe_rel(rel: str) -> str:
    p = PurePosixPath(rel)
    if p.is_absolute() or ".." in p.parts or not p.parts or ":" in p.parts[0]:
        raise InstallError(f"manifest lists a path outside the target: {rel!r}")
    return p.as_posix()


def read_manifest(target: Path) -> dict | None:
    path = target / MANIFEST_REL
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        data["files"] = [safe_rel(r) for r in data.get("files", [])]
        data["dirs"] = [r and safe_rel(r) for r in data.get("dirs", [])]  # "" is the target itself
        return data
    except (json.JSONDecodeError, OSError, AttributeError, TypeError) as e:
        raise InstallError(f"can't read {path}: {e}; fix or delete it, then re-run") from e


def unit_of(rel: str) -> str:
    """The thing that belongs to keystone as a whole: a skill folder, the keystone/ folder, or a single file."""
    parts = rel.split("/")
    if parts[0] == "skills":
        return "/".join(parts[:2])
    if parts[0] == "keystone":
        return "keystone"
    return rel


def ancestors(rel: str) -> list[str]:
    parts = rel.split("/")[:-1]
    return ["/".join(parts[: i + 1]) for i in range(len(parts))]


def write_manifest(target: Path, files: list[str], dirs: list[str], version: str, opencode_major: int, dry: bool) -> None:
    data = {
        "name": "keystone", "version": version, "opencode": opencode_major, "source": PLUGIN.as_posix(),
        "files": sorted(files), "dirs": sorted(dirs),
    }
    if not dry:
        path = target / MANIFEST_REL
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((json.dumps(data, indent=2) + "\n").encode("utf-8"))


def remove_empty_dirs(target: Path, dirs: set[str], dry: bool, log) -> None:
    for rel in sorted(dirs, key=lambda d: len(PurePosixPath(d).parts), reverse=True):
        path = target / rel if rel else target
        # Python writes __pycache__ next to the installed scripts when they import each other; it's ours to remove.
        cache = path / "__pycache__"
        if cache.is_dir() and not dry:
            shutil.rmtree(cache, ignore_errors=True)
        if path.is_dir() and not any(path.iterdir()):
            log(f"rmdir  {rel or '.'}")
            if not dry:
                path.rmdir()


def plugin_version() -> str:
    try:
        return json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8")).get("version", "?")
    except (OSError, json.JSONDecodeError):
        return "?"


def detect_opencode() -> tuple[int, str]:
    """Which plugin set to install, from `opencode --version`, and why (for the summary line)."""
    newest = OPENCODE_MAJORS[-1]
    exe = shutil.which("opencode")
    if exe is None:
        return newest, "opencode is not on PATH"
    try:
        proc = subprocess.run(
            [exe, "--version"], capture_output=True, encoding="utf-8", errors="replace",
            stdin=subprocess.DEVNULL, timeout=VERSION_TIMEOUT_S, check=False,
        )
        found = VERSION_RE.search(f"{proc.stdout}\n{proc.stderr}")
    except (OSError, subprocess.SubprocessError):
        found = None
    if found is None:
        return newest, "couldn't read the version from `opencode --version`"
    version, major = found.group(1), int(found.group(2))
    if major > newest:
        return newest, f"OpenCode {version} is newer than this keystone knows"
    return max(major, OPENCODE_MAJORS[0]), f"found OpenCode {version}"  # 0.x had the 1.x plugin API


def install(target: Path, force: bool, dry: bool, log, opencode_major: int | None = None) -> int:
    python = python_exe()
    if opencode_major is None:
        opencode_major, why = detect_opencode()
        if not why.startswith("found"):
            why += "; pass --opencode-version 1 for OpenCode 1.x"
    else:
        why = f"--opencode-version {opencode_major}"
    files = build(target, python, opencode_major)
    old = read_manifest(target)
    old_files = set(old["files"]) if old else set()
    owned_units = {unit_of(r) for r in old_files} | ({"keystone"} if old else set())

    conflicts = sorted({unit_of(r) for r in files if (target / unit_of(r)).exists()} - owned_units)
    if conflicts and not force:
        print(f"install.py: these already exist in {target} and weren't installed by keystone:", file=sys.stderr)
        for c in conflicts:
            print(f"  {c}", file=sys.stderr)
        print("Remove or rename them, or re-run with --force to overwrite.", file=sys.stderr)
        return 1
    for c in conflicts:
        print(f"overwriting {c} (--force)")

    # Directories this install owns or creates, so --uninstall can tidy up exactly those.
    new_dirs = {d for rel in files for d in ancestors(rel) if d not in SHARED_DIRS}
    created = {d for rel in files for d in ancestors(rel) if d in SHARED_DIRS and not (target / d).exists()}
    if not target.exists():
        created.add("")
    dirs = new_dirs | created | (set(old["dirs"]) if old else set())

    version = plugin_version()
    # Record the union first, so an interrupted run still leaves a manifest covering every file it wrote.
    write_manifest(target, list(old_files | set(files)), list(dirs), version, opencode_major, dry)

    counts = {"create": 0, "update": 0, "same": 0, "remove": 0}
    for rel, data in sorted(files.items()):
        path = target / rel
        action = "same" if path.is_file() and path.read_bytes() == data else ("update" if path.exists() else "create")
        counts[action] += 1
        if action != "same":
            log(f"{action:<6} {rel}")
            if not dry:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
    for rel in sorted(old_files - set(files)):
        counts["remove"] += 1
        log(f"remove {rel}")
        if not dry:
            (target / rel).unlink(missing_ok=True)
    stale_dirs = {d for rel in old_files - set(files) for d in ancestors(rel) if d not in SHARED_DIRS} - new_dirs
    remove_empty_dirs(target, stale_dirs, dry, log)
    write_manifest(target, list(files), list(dirs - stale_dirs), version, opencode_major, dry)

    n_skills = sum(1 for r in files if r.startswith("skills/") and r.endswith("/SKILL.md"))
    n_cmds = sum(1 for r in files if r.startswith("commands/"))
    verb = "would install" if dry else "installed"
    print(
        f"keystone {version} {verb} into {target}: {n_skills} skills, {n_cmds} commands, scanner, ledger gate, session guards, "
        f"{len(PLUGINS)} plugins ({counts['create']} new, {counts['update']} updated, {counts['same']} unchanged, {counts['remove']} removed)."
    )
    print(f"Plugins for OpenCode {opencode_major}.x ({why}).")
    print(f"Scanner, ledger gate and session guards run with {python}. Restart OpenCode, then type /keystone.")
    return 0


def uninstall(target: Path, dry: bool, log) -> int:
    manifest = read_manifest(target)
    if manifest is None:
        print(f"Nothing to uninstall: no keystone manifest at {target / MANIFEST_REL}.")
        return 0
    for rel in manifest["files"]:
        path = target / rel
        if path.is_file():
            log(f"remove {rel}")
            if not dry:
                path.unlink()
    log(f"remove {MANIFEST_REL}")
    if not dry:
        (target / MANIFEST_REL).unlink(missing_ok=True)
    dirs = set(manifest["dirs"]) | {d for rel in manifest["files"] for d in ancestors(rel) if d not in SHARED_DIRS} | {"keystone"}
    remove_empty_dirs(target, dirs, dry, log)
    print(f"keystone {'would be ' if dry else ''}uninstalled from {target} ({len(manifest['files'])} files).")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Install keystone into OpenCode (generated from plugins/keystone).")
    ap.add_argument("--project", metavar="DIR", help="install into DIR/.opencode instead of the global config")
    ap.add_argument("--uninstall", action="store_true", help="remove what a previous install put there")
    ap.add_argument("--dry-run", action="store_true", help="print the actions without changing anything")
    ap.add_argument("--force", action="store_true", help="overwrite same-named skills/commands that keystone didn't install")
    ap.add_argument(
        "--opencode-version", type=int, choices=OPENCODE_MAJORS, metavar="{1,2}",
        help="install the plugins for this OpenCode major version (default: from `opencode --version`, else 2)",
    )
    args = ap.parse_args(argv)

    if args.project:
        project = Path(args.project).expanduser().resolve()
        if not project.is_dir():
            ap.error(f"--project: {project} is not a directory")
        target = project / ".opencode"
    else:
        target = default_target()

    log = print if args.dry_run else (lambda _msg: None)
    try:
        if args.uninstall:
            return uninstall(target, args.dry_run, log)
        return install(target, args.force, args.dry_run, log, args.opencode_version)
    except InstallError as e:
        print(f"install.py: error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    if sys.version_info < (3, 10):
        sys.exit("install.py needs Python 3.10 or newer")
    sys.exit(main())
