#!/usr/bin/env python3
"""Scan a release tree for credentials and host-identifying data before upload.

    python3 -I scripts/secret_scan.py <dir> [<dir> ...] [--allow scripts/secret_scan_allow.txt]

Exit 1 on any finding not covered by the allow list. The allow list holds one
`relative/path:regex-name` per line, each with a reason after '#'. A finding is
never silenced by a blanket rule: allow a file and a pattern together, or not
at all.

Patterns: private keys, cloud and git tokens, password/secret/token assignments,
the production host's addresses and name, home-directory paths, .env and ssh
key files, and e-mail addresses other than the declared contact addresses.
"""
import argparse, os, re, sys

PATTERNS = {
    "private_key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY"),
    "aws_key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "github_token": re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36}\b|\bgithub_pat_[A-Za-z0-9_]{40,}"),
    "slack_token": re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    "zenodo_token": re.compile(r"(?i)zenodo[_-]?(?:access[_-]?)?token\s*[=:]\s*\S{8,}"),
    "assignment": re.compile(r"(?i)\b(?:password|passwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token)\b\s*[=:]\s*['\"]?[^\s'\"#]{6,}"),
    "prod_ipv4": re.compile(r"\b178\.105\.160\.221\b"),
    "prod_ipv6": re.compile(r"2a01:4f8:1c18:947a", re.I),
    "prod_hostname": re.compile(r"cybernord-prod-\d"),
    "home_path": re.compile(r"/(?:Users|home)/[A-Za-z0-9._-]+/|/root/(?!\.ccr)[A-Za-z0-9._-]+"),
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
}
ALLOWED_EMAILS = {"dev.nikita@outlook.com", "nikita.a.tarasov@lpnu.ua", "noreply@github.com"}
BAD_FILES = re.compile(r"(?:^|/)(?:\.env(?:\..*)?|id_rsa|id_ed25519|id_ecdsa|\.netrc|\.pgpass|credentials(?:\.json)?|.*\.pem|.*\.key)$")
TEXT_LIMIT = 50 * 1024 * 1024

def load_allow(path):
    allow = set()
    if path and os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            line = line.split("#", 1)[0].strip()
            if line: allow.add(line)
    return allow

def scan(root, allow):
    findings = []
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in (".git", "__pycache__")]
        for f in fn:
            p = os.path.join(dp, f); rel = os.path.relpath(p, root)
            if BAD_FILES.search(rel) and f"{rel}:bad_file" not in allow:
                findings.append((rel, 0, "bad_file", f))
            try:
                if os.path.getsize(p) > TEXT_LIMIT: continue
                with open(p, "rb") as fh: raw = fh.read()
            except OSError:
                continue
            if b"\x00" in raw[:4096]: continue
            text = raw.decode("utf-8", "replace")
            for i, line in enumerate(text.splitlines(), 1):
                for name, rx in PATTERNS.items():
                    for m in rx.finditer(line):
                        hit = m.group(0)
                        if name == "email" and hit.lower() in ALLOWED_EMAILS: continue
                        if f"{rel}:{name}" in allow: continue
                        findings.append((rel, i, name, hit[:80]))
    return findings

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dirs", nargs="+")
    ap.add_argument("--allow", default="scripts/secret_scan_allow.txt")
    a = ap.parse_args(); allow = load_allow(a.allow); total = 0
    for d in a.dirs:
        f = scan(d, allow); total += len(f)
        for rel, i, name, hit in f[:400]:
            print(f"{d}/{rel}:{i}: {name}: {hit}")
        if len(f) > 400: print(f"... {len(f) - 400} more in {d}")
    print(f"secret scan: {total} finding(s)")
    return 1 if total else 0

if __name__ == "__main__":
    sys.exit(main())
