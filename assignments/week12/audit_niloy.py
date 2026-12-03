#!/usr/bin/env python3
"""
Read-only reproducibility evidence collector for the Homework 12 self-audit.
Run from the repository root:  python3 assignments/week12/audit_niloy.py
Prints evidence only. Changes nothing. Prints no secret values.
"""
import json, os, re, subprocess, sys
from pathlib import Path

ROOT = Path.cwd()

def sh(cmd):
    try:
        return subprocess.run(cmd, shell=True, capture_output=True, text=True,
                              timeout=60).stdout.strip()
    except Exception as e:
        return f"<error: {e}>"

def head(label, s=""):
    print(f"\n### {label} {s}")

print("REPRODUCIBILITY EVIDENCE —", sh("date -u +%Y-%m-%dT%H:%M:%SZ"))
print("repo root:", ROOT)

head("1. git state")
print("branch:", sh("git rev-parse --abbrev-ref HEAD"))
print("HEAD:", sh("git rev-parse --short HEAD"))
print("remote:", sh("git remote -v | head -1"))
dirty = sh("git status --porcelain")
print("uncommitted changes:", len(dirty.splitlines()), "file(s)")
if dirty:
    print(dirty[:1200])

head("2. dependency pinning")
req = ROOT / "requirements.txt"
if req.exists():
    lines = [l.strip() for l in req.read_text().splitlines() if l.strip() and not l.startswith("#")]
    pinned = [l for l in lines if "==" in l]
    print(f"requirements.txt: {len(lines)} deps, {len(pinned)} pinned with ==")
    print("unpinned:", [l for l in lines if "==" not in l] or "none")
else:
    print("requirements.txt: MISSING")
print("python version pinned anywhere:",
      sh("grep -rIl --exclude-dir=.git -E 'python_requires|python-version|3\\.1[0-9]' README.md requirements.txt 2>/dev/null") or "no")

head("3. secrets handling")
print(".env tracked by git:", sh("git ls-files .env") or "no (good)")
print(".env.example present:", "yes" if (ROOT/".env.example").exists() else "NO")
print(".gitignore covers:", [p for p in [".env","__pycache__","*.pyc",".venv"]
      if p in (ROOT/".gitignore").read_text()] if (ROOT/".gitignore").exists() else "NO .gitignore")
print("possible live keys in tracked files:",
      sh("git grep -lIE '(sk-[A-Za-z0-9]{20,}|gsk_[A-Za-z0-9]{20,})' -- . 2>/dev/null") or "none found")

head("4. reproduction entry point")
print("Makefile:", "yes" if (ROOT/"Makefile").exists() else "NO")
if (ROOT/"Makefile").exists():
    print("targets:", sh("grep -oE '^[a-zA-Z_-]+:' Makefile | tr -d : | tr '\\n' ' '"))
print("README.md:", "yes" if (ROOT/"README.md").exists() else "NO")
if (ROOT/"README.md").exists():
    rd = (ROOT/"README.md").read_text().lower()
    for kw in ["install", "reproduce", "requirements", "python", "usage", ".env"]:
        print(f"  README mentions '{kw}':", "yes" if kw in rd else "no")

head("5. tests")
print("test files:", sh("git ls-files '*test*.py' | tr '\\n' ' '") or "none")

head("6. data provenance / checksums")
print("files with recorded checksums:",
      sh("git grep -lI 'sha256' -- . 2>/dev/null | tr '\\n' ' '") or "none")
prov = ROOT/"assignments/week09/provenance_niloy.json"
print("provenance_niloy.json:", "present" if prov.exists() else "absent")
idx = ROOT/"assignments/week07/index/chunks.jsonl"
print("index present locally:", idx.exists(),
      "| tracked by git:", bool(sh(f"git ls-files {idx.relative_to(ROOT)}")))
print("index sha256:", sh(f"sha256sum '{idx}' | cut -c1-16") if idx.exists() else "n/a")

head("7. model + determinism record")
m = ROOT/"assignments/week12/metrics_niloy.json"
if m.exists():
    d = json.loads(m.read_text())
    print("model recorded:", d.get("model"))
    print("temperature_zero:", d.get("temperature_zero"))
    print("n scored:", d.get("n_questions_scored"))
else:
    print("metrics_niloy.json: absent")
print("seed set anywhere:", sh("git grep -lI 'set_seeds\\|random.seed\\|SEED' -- '*.py' | tr '\\n' ' '") or "none")

head("8. what is NOT committed")
print("gitignored dirs that exist locally:")
for p in ["assignments/week07/Documentation", "assignments/week07/index", ".venv"]:
    print(f"  {p}: exists={ (ROOT/p).exists() } tracked={ bool(sh(f'git ls-files {p}')) }")

print("\n--- end of evidence ---")
