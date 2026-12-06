#!/usr/bin/env python3
"""Check the web installer (install.sh) against this checkout, with KEYSTONE_SOURCE so nothing
is downloaded. Stdlib only; needs bash. Skipped on Windows (install.sh is for Linux/macOS).

Asserts:
  - --help prints usage and exits 0 without touching anything;
  - `bash install.sh --project P` installs skills, commands and plugins into P/.opencode,
    leaves the global config alone, and says how to update;
  - the same through a pipe (`cat install.sh | bash -s -- --project P`);
  - a global install lands in $XDG_CONFIG_HOME/opencode;
  - --opencode-version 1|2 reaches install.py: the 1.x plugin set, then the 2.x set in its place;
  - --uninstall removes each install again;
  - with only a too-old python3/python on PATH it exits 1 with a friendly message;
  - a KEYSTONE_SOURCE without opencode/install.py is refused.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "install.sh"
EXPECTED_SKILLS = 14
EXPECTED_PLUGINS = 3
failures: list[str] = []


def check(cond: bool, msg: str) -> None:
    if not cond:
        failures.append(msg)


def run(args: list[str], env: dict, stdin: bytes | None = None, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(args, env=env, input=stdin, capture_output=True, cwd=cwd, timeout=120)


def out(p: subprocess.CompletedProcess) -> str:
    return (p.stdout + p.stderr).decode("utf-8", "replace")


def assert_installed(target: Path, label: str) -> None:
    skills = list(target.glob("skills/*/SKILL.md"))
    check(len(skills) == EXPECTED_SKILLS, f"{label}: {len(skills)} skills in {target}, expected {EXPECTED_SKILLS}")
    check((target / "commands" / "keystone.md").is_file(), f"{label}: commands/keystone.md missing")
    plugins = list(target.glob("plugins/keystone-*.js"))
    check(len(plugins) == EXPECTED_PLUGINS, f"{label}: {len(plugins)} plugins, expected {EXPECTED_PLUGINS}")
    check((target / "keystone" / ".install-manifest.json").is_file(), f"{label}: manifest missing")


def main() -> int:
    if os.name == "nt":
        print("check_install_sh: skipped on Windows (install.sh targets Linux/macOS)")
        return 0
    bash = shutil.which("bash")
    if not bash:
        print("check_install_sh: bash not found", file=sys.stderr)
        return 1

    with tempfile.TemporaryDirectory(prefix="ks-install-sh-") as tmp:
        tmp_path = Path(tmp)
        home, xdg = tmp_path / "home", tmp_path / "xdg"
        proj, proj2, proj3 = tmp_path / "proj", tmp_path / "proj2", tmp_path / "proj3"
        for d in (home, xdg, proj, proj2, proj3):
            d.mkdir()
        env = {**os.environ, "HOME": str(home), "XDG_CONFIG_HOME": str(xdg), "KEYSTONE_SOURCE": str(ROOT)}
        env.pop("KEYSTONE_REF", None)
        has_opencode = shutil.which("opencode") is not None

        # --help, with a bogus source to prove it stops before anything else
        p = run([bash, str(SCRIPT), "--help"], {**env, "KEYSTONE_SOURCE": str(tmp_path / "nope")})
        check(p.returncode == 0, f"--help exited {p.returncode}: {out(p)}")
        check("Usage:" in out(p) and "--project" in out(p) and "--opencode-version" in out(p), f"--help output lacks usage: {out(p)}")
        check(not any(xdg.iterdir()), "--help wrote to the config dir")

        # project install from a file
        p = run([bash, str(SCRIPT), "--project", str(proj)], env)
        check(p.returncode == 0, f"project install exited {p.returncode}: {out(p)}")
        assert_installed(proj / ".opencode", "project install")
        check(not (xdg / "opencode").exists(), "project install touched the global config")
        check("Re-run the same command to update" in out(p), "project install: no update hint")
        if not has_opencode:
            check("opencode.ai" in out(p), "project install: no note about installing opencode")
        check("\x1b[" not in out(p), "colors printed although stdout is not a TTY")

        # re-run updates in place
        p = run([bash, str(SCRIPT), "--project", str(proj)], env)
        check(p.returncode == 0 and "0 new, 0 updated" in out(p), f"re-run was not a no-op: {out(p)}")

        # project install through a pipe, as with curl | bash
        p = run([bash, "-s", "--", "--project", str(proj2)], env, stdin=SCRIPT.read_bytes())
        check(p.returncode == 0, f"piped install exited {p.returncode}: {out(p)}")
        assert_installed(proj2 / ".opencode", "piped install")

        # global install honors XDG_CONFIG_HOME
        p = run([bash, str(SCRIPT)], env)
        check(p.returncode == 0, f"global install exited {p.returncode}: {out(p)}")
        assert_installed(xdg / "opencode", "global install")
        check(not (home / ".config").exists(), "global install ignored XDG_CONFIG_HOME")

        # the OpenCode version flag passes through: 1.x plugins, then 2.x in their place
        guards = proj3 / ".opencode" / "plugins" / "keystone-guards.js"
        p = run([bash, str(SCRIPT), "--project", str(proj3), "--opencode-version", "1"], env)
        check(p.returncode == 0 and "Plugins for OpenCode 1.x" in out(p), f"--opencode-version 1 exited {p.returncode}: {out(p)}")
        check(guards.is_file() and "export default {" not in guards.read_text(encoding="utf-8"), "--opencode-version 1: not the 1.x plugin")
        p = run([bash, str(SCRIPT), "--project", str(proj3), "--opencode-version", "2"], env)
        check(p.returncode == 0 and "3 updated" in out(p), f"--opencode-version 2 over 1.x exited {p.returncode}: {out(p)}")
        check(guards.is_file() and "export default {" in guards.read_text(encoding="utf-8"), "--opencode-version 2: not the 2.x plugin")
        assert_installed(proj3 / ".opencode", "1.x -> 2.x install")

        # uninstall each
        for args, target in (
            (["--project", str(proj3), "--uninstall"], proj3 / ".opencode"),
            (["--project", str(proj), "--uninstall"], proj / ".opencode"),
            (["--project", str(proj2), "--uninstall"], proj2 / ".opencode"),
            (["--uninstall"], xdg / "opencode"),
        ):
            p = run([bash, str(SCRIPT), *args], env)
            check(p.returncode == 0, f"uninstall {args} exited {p.returncode}: {out(p)}")
            check(not target.exists(), f"uninstall {args} left {target} behind")

        # only a too-old python on PATH
        fakebin = tmp_path / "fakebin"
        fakebin.mkdir()
        for name in ("python3", "python"):
            f = fakebin / name
            f.write_text("#!/bin/sh\necho 3.8\n")
            f.chmod(0o755)
        p = run([bash, str(SCRIPT), "--project", str(proj)], {**env, "PATH": f"{fakebin}{os.pathsep}{os.environ['PATH']}"})
        check(p.returncode == 1, f"too-old python: exited {p.returncode}, expected 1: {out(p)}")
        check("Python 3.10 or newer" in out(p) and "3.8" in out(p), f"too-old python: unfriendly message: {out(p)}")
        check("Traceback" not in out(p), "too-old python: traceback shown")
        check(not (proj / ".opencode").exists(), "too-old python: installed anyway")

        # a source without install.py
        p = run([bash, str(SCRIPT)], {**env, "KEYSTONE_SOURCE": str(tmp_path)})
        check(p.returncode == 1 and "no opencode/install.py" in out(p), f"bad KEYSTONE_SOURCE accepted: {out(p)}")

    if failures:
        print("check_install_sh: FAILED", file=sys.stderr)
        for f in failures:
            print(f"  - {f}", file=sys.stderr)
        return 1
    print("check_install_sh: OK (help, project/piped/global install, re-run, --opencode-version, uninstall, old python, bad source)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
