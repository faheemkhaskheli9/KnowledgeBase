"""Validate public catalog shape and, optionally, current GitHub entry paths."""
import argparse
import json
import re
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
OWNER = "faheemkhaskheli9"
NAME = re.compile(r"[A-Za-z0-9_.-]+")
PATH = re.compile(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*")


def validate(data):
    if data.get("schema_version") != 1 or not isinstance(data.get("repositories"), list):
        raise ValueError("unsupported or missing catalog schema")
    records = data["repositories"]
    if not records:
        raise ValueError("empty catalog")
    seen = set()
    for record in records:
        repo = record["id"]
        entry = record["entry"]
        if not NAME.fullmatch(repo) or repo in (".", "..") or repo.casefold() in seen:
            raise ValueError("invalid or duplicate repository ID: " + repo)
        seen.add(repo.casefold())
        if record["url"] != f"https://github.com/{OWNER}/{repo}":
            raise ValueError("noncanonical repository URL: " + repo)
        if record["visibility"] != "public" or record["kind"] not in ("knowledge", "implementation"):
            raise ValueError("invalid visibility or kind: " + repo)
        if not PATH.fullmatch(entry) or any(p in (".", "..") for p in entry.split("/")):
            raise ValueError("unsafe entry path: " + entry)
        if not isinstance(record["keywords"], list) or not record["keywords"] or any(
            not isinstance(word, str) or not word.strip() for word in record["keywords"]
        ):
            raise ValueError("invalid keywords: " + repo)
    return records


def check_remote(records, opener=urlopen):
    """Return failures separately from temporary/unverified network conditions."""
    failures, unverified = [], []
    for r in records:
        label = f"{r['id']}/{r['entry']}"
        url = f"https://api.github.com/repos/{OWNER}/{quote(r['id'], safe='')}/contents/{quote(r['entry'], safe='/')}"
        request = Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "KnowledgeBase-Catalog-Check"})
        try:
            with opener(request, timeout=15) as response:
                item = json.load(response)
            if not isinstance(item, dict) or item.get("type") != "file" or item.get("path") != r["entry"]:
                failures.append(f"{label}: entry is not the expected file")
        except HTTPError as exc:
            if exc.code == 404:
                failures.append(f"{label}: HTTP 404 (missing or not public)")
            else:
                unverified.append(f"{label}: HTTP {exc.code}")
        except (URLError, TimeoutError, OSError, ValueError) as exc:
            unverified.append(f"{label}: {exc}")
    return failures, unverified


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--remote", action="store_true", help="check public GitHub entry files")
    args = parser.parse_args()
    records = validate(json.loads((ROOT / "catalog.json").read_text(encoding="utf-8")))
    print(f"Validated {len(records)} catalog entries")
    if args.remote:
        failures, unverified = check_remote(records)
        for line in failures:
            print("FAIL:", line)
        for line in unverified:
            print("UNVERIFIED:", line)
        print(f"Remote verified: {len(records) - len(failures) - len(unverified)}/{len(records)}")
        return 1 if failures else 2 if unverified else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
