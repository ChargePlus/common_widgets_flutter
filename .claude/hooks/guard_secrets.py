#!/usr/bin/env python3
"""Keep key files and .env secrets out of every Claude and Codex session.

This package ships no key files, but it is public and sits beside the three
apps that consume it. The guard stops a session from reading or repeating
.env files, TLS/signing keys (*.pem, *.private, *.p12, *.jks, *.keystore) or
key.properties, here or in a sibling checkout. Committed *.example,
*.template, *.templete and *.sample files are fine.

  (no args)  PreToolUse hook (Claude and Codex share the payload shape).
             Exit 2 blocks the call. Checks Bash commands, Read/Grep/Glob
             paths, Write/Edit content, and Codex's apply_patch.
  --key-dirs [DIR]  Print every secret file path for DIR's checkout and the
             main one (paths only), for codex.sh's sandbox denies.
  --post     PostToolUse hook. Exit 2 when a tool's output holds a secret
             value or a private key. It cannot un-show the output; it tells
             the session to stop and report.

The guard stops accidents, not a determined session.
"""

import json
import os
import re
import subprocess
import sys

MIN_SECRET_LEN = 8
# Names whose VALUE in a .env file is a secret.
SECRET_NAME = re.compile(r"KEY|TOKEN|SECRET|PASS|PWD|CREDENTIAL|PRIVATE|AUTH|URI|DSN", re.I)
SECRET_EXTS = ("pem", "private", "p12", "jks", "keystore")
# A path or command word that reaches a secret file. .env.<anything> is
# secret except the committed .example/.template/.templete/.sample.
SECRET_PATH = re.compile(
    r"(?:^|[/\s'\"=])(?:key\.properties|\.env\*"
    r"|\.env(?!\.(?:example|template|templete|sample)(?=$|[\s'\"`);|&>]))(?:\.[\w.-]+)?"
    r"|[^/\s'\"]*\.(?:" + "|".join(SECRET_EXTS) + r"))(?=$|[\s'\"`);|&>])"
)
SKIP_DIRS = {".git", ".dart_tool", "build", "node_modules", ".pub-cache", "Pods"}
SECRET_FILE = re.compile(
    r"\.env(?!\.(?:example|template|templete|sample)$)(?:\.[\w.-]+)?|.*\.(?:" + "|".join(SECRET_EXTS) + r")"
)
ENV_DUMP = re.compile(r"(?:^|[;&|(`]\s*)(?:printenv|env|set|export\s+-p|declare\s+-x)\s*(?=$|[;&|)`])")
PRIVATE_KEY = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")
SELF = re.compile(r"/\.claude/hooks/guard_secrets(?:_test)?\.py$")


def block(reason):
    print(f"BLOCKED by .claude/hooks/guard_secrets.py: {reason}", file=sys.stderr)
    sys.exit(2)


def repo_roots(project=None):
    """This checkout and the main one."""
    project = project or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    roots = {project}
    try:
        common = subprocess.run(
            ["git", "-C", project, "rev-parse", "--path-format=absolute", "--git-common-dir"],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        roots.add(os.path.dirname(common))
    except (OSError, subprocess.CalledProcessError):
        pass
    return roots


def secret_files(root):
    """Paths of the secret files in a checkout root (names only)."""
    found = set()
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        if dirpath[len(root):].count(os.sep) >= 4:
            dirs[:] = []
        for name in files:
            if name == "key.properties" or SECRET_FILE.fullmatch(name):
                found.add(os.path.join(dirpath, name))
    return sorted(found)


def env_values(path):
    try:
        lines = open(path).read().splitlines()
    except OSError:
        return
    for line in lines:
        name, sep, value = line.partition("=")
        if sep and SECRET_NAME.search(name):
            yield value.strip().strip("'\"")


def secrets():
    found = set()
    for root in repo_roots():
        for path in secret_files(root):
            if os.path.basename(path).startswith(".env"):
                found.update(v for v in env_values(path) if len(v) >= MIN_SECRET_LEN)
    return sorted(found, key=len, reverse=True)


def check_text_for_secrets(text, what):
    if PRIVATE_KEY.search(text):
        block(f"{what} holds a private key.")
    if any(s in text for s in secrets()):
        block(f"{what} holds a secret value. Never put a secret in a file or repeat one.")


def check_path(path):
    if SECRET_PATH.search(" " + str(path)):
        block("that reaches a secret file (.env*, *.pem, *.private, key files). Read the committed *.example / *.template instead.")


def check_command(command):
    if SECRET_PATH.search(command):
        block("the command reaches a secret file. Use the committed templates.")
    check_text_for_secrets(command, "the command")
    if ENV_DUMP.search(command):
        block("dumping the environment prints secrets loaded from .env. Read one named, non-secret variable instead.")


PATCH_FILE = re.compile(r"^\*\*\* (?:Add|Update|Delete) File: (.+)$|^\*\*\* Move to: (.+)$")


def patch_files(patch):
    """(path, added text) per file of a Codex apply_patch envelope."""
    files, path = {}, None
    for line in patch.splitlines():
        match = PATCH_FILE.match(line)
        if match:
            path = (match.group(1) or match.group(2)).strip()
            files.setdefault(path, [])
        elif path is not None and line.startswith("+"):
            files[path].append(line[1:])
    return [(p, "\n".join(lines)) for p, lines in files.items()]


def pre(event):
    tool, args = event.get("tool_name"), event.get("tool_input") or {}
    if tool in ("Bash", "apply_patch") and not (isinstance(args, dict) and isinstance(args.get("command"), str)):
        block(f"unexpected {tool} payload shape (Claude and Codex both send tool_input.command as a string); refusing to pass it unchecked.")
    if tool == "Bash":
        check_command(str(args.get("command", "")))
    elif tool == "Read":
        check_path(args.get("file_path", ""))
    elif tool in ("Grep", "Glob"):
        for key in ("path", "glob", "pattern" if tool == "Glob" else "path"):
            check_path(args.get(key, "") or "")
    elif tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        path = str(args.get("file_path") or args.get("notebook_path") or "")
        content = "".join(str(args.get(k, "")) for k in ("content", "new_string", "new_source"))
        content += "".join(str(e.get("new_string", "")) for e in args.get("edits") or [] if isinstance(e, dict))
        check_path(path)
        if not SELF.search(path):
            check_text_for_secrets(content, "that content")
    elif tool == "apply_patch":  # Codex's file edits, paths relative to its cwd
        cwd = event.get("cwd") or os.getcwd()
        for path, content in patch_files(str(args.get("command", ""))):
            path = os.path.join(cwd, path)
            check_path(path)
            if not SELF.search(path):
                check_text_for_secrets(content, "that patch")


def strings(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for v in node.values():
            yield from strings(v)
    elif isinstance(node, list):
        for v in node:
            yield from strings(v)


def post(event):
    text = "\n".join(strings(event.get("tool_response")))
    if PRIVATE_KEY.search(text) or any(s in text for s in secrets()):
        block("that output contained a secret value or private key. Do not repeat, save or send it. Stop and tell the user which tool printed it so it can be rotated.")


def deny_paths(project):
    """Every secret file in the checkout and the main one: paths, never contents."""
    for root in sorted(repo_roots(project)):
        yield from (p for p in secret_files(root) if os.path.exists(p))


def main():
    if sys.argv[1:2] == ["--key-dirs"]:  # for .claude/scripts/codex.sh's sandbox denies
        print("\n".join(deny_paths(sys.argv[2] if len(sys.argv) > 2 else None)))
        return
    raw = sys.stdin.read()
    try:
        event = json.loads(raw)
        post(event) if sys.argv[1:2] == ["--post"] else pre(event)
    except SystemExit:
        raise
    except Exception as error:  # a guard bug fails closed: it must never wave a call through
        block(f"the guard hit an internal error ({type(error).__name__}), so it cannot judge this call. Fix the guard.")


if __name__ == "__main__":
    main()
