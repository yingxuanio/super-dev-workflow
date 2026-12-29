#!/usr/bin/env python3
"""Check Keychain metadata and sync selected credentials to one GitHub environment."""
import argparse
import base64
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import quote

HOME = Path.home()
CONFIG = HOME / ".config/credentials-manager/profiles.json"
KEYCHAIN = HOME / "Library/Keychains/login.keychain-db"
GROUPS = {
    "apple": ("APPLE_API_KEY_ID", "APPLE_API_ISSUER", "APPLE_API_KEY_P8"),
    "r2": ("R2_ACCOUNT_ID", "R2_BUCKET_NAME", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY"),
}
VARIABLES = {"R2_ACCOUNT_ID", "R2_BUCKET_NAME"}


def gh(*args, data=b""):
    env = {k: v for k, v in os.environ.items() if k != "GH_DEBUG"}
    result = subprocess.run(["gh", *args], input=data, capture_output=True,
                            env=dict(env, GH_HOST="github.com", GH_PROMPT_DISABLED="1"))
    if result.returncode:
        raise SystemExit(f"GitHub {args[0]} failed. Check login, target and permissions. Recheck names before retrying.")
    return result.stdout.decode().strip()


def lookup(profile, name, read=False):
    args = ["/usr/bin/security", "find-generic-password", "-s", profile["prefix"] + name,
            "-a", profile["account"]]
    if read:
        args.append("-w")
    result = subprocess.run([*args, KEYCHAIN], stdin=subprocess.DEVNULL, capture_output=True)
    if result.returncode == 44 and not read:
        return False
    if result.returncode:
        raise SystemExit(f"Keychain unavailable or access denied for {name}")
    if not read:
        return True
    value = result.stdout.removesuffix(b"\n")
    if not value or not value.isascii() or any(c < 33 or c > 126 for c in value):
        raise SystemExit(f"Invalid single-line value for {name}")
    if name == "APPLE_API_KEY_P8":
        try:
            pem = base64.b64decode(value, validate=True).strip()
        except ValueError:
            raise SystemExit("Expected Base64 P8") from None
        if not (pem.startswith(b"-----BEGIN PRIVATE KEY-----") and pem.endswith(b"-----END PRIVATE KEY-----")):
            raise SystemExit("Expected a Base64-encoded PKCS#8 private key")
    return value


def sync(repo, env, profiles, groups, apply=False, replace=()):
    if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_][A-Za-z0-9_.-]*", repo):
        raise SystemExit("Expected OWNER/REPO")
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_. -]*", env):
        raise SystemExit("Invalid environment name")
    profile = profiles.get(repo.split("/")[0].lower(), {})
    if any(g not in profile for g in groups):
        raise SystemExit("Owner or credential group missing from local profiles.json")
    items = {name: profile[g] for g in groups for name in GROUPS[g]}
    if set(replace) - items.keys():
        raise SystemExit("Replacement must name a selected credential")
    if replace:
        items = {k: items[k] for k in dict.fromkeys(replace)}
    if gh("api", f"repos/{repo}", "--jq", ".full_name").lower() != repo.lower():
        raise SystemExit("Repository redirected to another target")
    url = f"repos/{repo}/environments/{quote(env, safe='')}"
    if gh("api", url, "--jq", ".name") != env:
        raise SystemExit("Exact environment name required")

    def remote_names():
        names = set()
        for kind in ("secrets", "variables"):
            if any((key in VARIABLES) == (kind == "variables") for key in items):
                found = gh("api", f"{url}/{kind}", "--paginate", "--jq", f".{kind}[].name")
                for key in found.splitlines():
                    if key in items and (key in VARIABLES) != (kind == "variables"):
                        raise SystemExit(f"Unexpected GitHub storage type for {key}")
                    names.add(key)
        return names

    print(f"github.com/{repo}  {env}  {'apply' if apply else 'plan'}")
    existing = remote_names()
    pending = {}
    for name, source in items.items():
        present = lookup(source, name)
        action = "keep" if name in existing else "add"
        if name in replace:
            if name not in existing:
                raise SystemExit(f"Cannot rotate missing entry {name}")
            action = "replace"
        print(name, "variable" if name in VARIABLES else "secret",
              "local-ok" if present else "local-missing", action)
        if action != "keep":
            if not present:
                raise SystemExit(f"Missing Keychain source for {name}")
            pending[name] = source
    if not apply or not pending:
        return
    # Finish all Keychain prompts before the first remote change.
    values = {key: lookup(source, key, read=True) for key, source in pending.items()}
    if (remote_names() & pending.keys()) != set(replace):
        raise SystemExit("Target changed during preflight. Recheck the plan.")
    for name, value in values.items():
        kind = "variable" if name in VARIABLES else "secret"
        gh(kind, "set", name, "--repo", repo, "--env", env, data=value)
        print("Saved", name)
    if not values.keys() <= remote_names():
        raise SystemExit("Remote name verification failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--env", required=True)
    parser.add_argument("--group", choices=GROUPS, action="append", required=True)
    parser.add_argument("--apply", action="store_true", help="Write missing entries")
    parser.add_argument("--replace", action="append", default=[], metavar="NAME",
                        help="Only rotate these existing entries. Repeat per name.")
    args = parser.parse_args()
    if not CONFIG.is_file():
        parser.error(f"Create {CONFIG} using the SKILL.md example")
    sync(args.repo, args.env, json.loads(CONFIG.read_text()), args.group, args.apply, args.replace)
