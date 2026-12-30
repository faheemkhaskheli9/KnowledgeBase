"""Build a deterministic discovery snapshot from pinned, public repository indexes.

Git clones are the normal input. An explicitly supplied export directory supports
connector-based reads: index files plus paths.json for each pinned tree.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "federated/source-manifest.json"
OUT = ROOT / "federated/topics"
SHA = re.compile(r"[0-9a-f]{40}")
SAFE_PATH = re.compile(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*")
LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
STOP = frozenset("""a an and are as at be been but by can could do does for from had has have how i if in into is it its may me my no not of on or our should so than that the their them then there these they this to use using was we were what when where which who why will with would you your also both make need want work works approach example examples model models system systems design development study learn data based new build compare explain evaluate calculate plan analyze understanding analysis find good near tell latest today current request write cause change result under great best""".split())


def normalize(value):
    words = re.findall(r"[^\W_]+", value.casefold(), re.UNICODE)
    out = []
    for word in words:
        if len(word) < 2 or word in STOP or word.isdigit():
            continue
        if len(word) > 4 and word.endswith("ies"):
            word = word[:-3] + "y"
        elif len(word) > 4 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
            word = word[:-1]
        if word not in STOP:
            out.append(word)
    return out


def safe_path(path):
    return isinstance(path, str) and SAFE_PATH.fullmatch(path) and not any(part in (".", "..") for part in path.split("/"))


def git_blob_sha(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def checked_manifest(path=MANIFEST):
    data = json.loads(path.read_text(encoding="utf-8"))
    catalog = json.loads((ROOT / "catalog.json").read_text(encoding="utf-8"))
    allowed = {r["id"] for r in catalog["repositories"] if r["visibility"] == "public" and r["kind"] == "knowledge"}
    if data.get("schema_version") != 1:
        raise ValueError("invalid source manifest version")
    seen = set()
    for r in data["repositories"]:
        repo = r["repository"]
        if repo not in allowed or repo in seen or not SHA.fullmatch(r["revision"]):
            raise ValueError("invalid, duplicate or non-public source repository")
        seen.add(repo)
        if not r["indexes"]:
            raise ValueError(f"no source indexes: {repo}")
        indexes = set()
        for idx in r["indexes"]:
            if not safe_path(idx["path"]) or not SHA.fullmatch(idx["blob_sha"]) or idx["path"] in indexes:
                raise ValueError(f"invalid source index: {repo}")
            indexes.add(idx["path"])
    if seen != allowed:
        raise ValueError("manifest must cover every public knowledge repository")
    return data["repositories"]


def list_words(value):
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [v for v in value if isinstance(v, str)]
    return []


def json_rows(text):
    data = json.loads(text)
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict):
        rows = data.get("topics", data.get("pages"))
    else:
        raise ValueError("unsupported JSON index")
    if not isinstance(rows, list):
        raise ValueError("JSON index has no topics/pages array")
    for r in rows:
        tags = list_words(r.get("tags")) + list_words(r.get("topics")) + list_words(r.get("category")) + list_words(r.get("domain")) + list_words(r.get("folder"))
        details = list_words(r.get("summary")) + list_words(r.get("covers")) + list_words(r.get("use_cases")) + list_words(r.get("sections"))
        status = r.get("status", r.get("reviewed_by", "unreported"))
        verified = r.get("last_verified", r.get("last_reviewed"))
        yield r["path"], r["title"], tags, details, status, verified


def split_table(line):
    # The generated tables escape the literal separator.
    return [p.strip().replace(r"\|", "|") for p in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def markdown_rows(text):
    headers = None
    for line in text.splitlines():
        if line.startswith("|"):
            parts = split_table(line)
            if parts and parts[0] in ("Topic", "File"):
                headers = [p.casefold() for p in parts]
                continue
            if not headers or not parts:
                continue
            # Reject unexpected row shapes rather than silently truncating.
            if not LINK.search(parts[0]):
                continue
            if len(parts) != len(headers):
                raise ValueError("malformed index table row: " + parts[0])
            row = dict(zip(headers, parts))
            match = LINK.fullmatch(parts[0])
            if not match:
                raise ValueError("invalid index link: " + parts[0])
            title, path = match.groups()
            tags = [row.get("tags", ""), row.get("category", "")]
            details = [row.get("use when", ""), row.get("summary", ""), row.get("covers", "")]
            yield path, title, tags, details, row.get("status", "unreported"), row.get("verified") or None
        elif line.startswith("- ["):
            match = LINK.match(line[2:])
            if match:
                title, path = match.groups()
                details = line[2+match.end():].strip(" —–:;")
                yield path, title, [details], [], "draft", None


def normalize_row(row, index, paths):
    path, title, tags, details, status, verified = row
    if not isinstance(path, str) or urlsplit(path).scheme or "#" in path or "?" in path:
        raise ValueError("invalid topic reference")
    path = unquote(path)
    if not safe_path(path):
        raise ValueError("unsafe index topic path")
    # Medical machine-readable index paths are repo-relative despite being in docs/.
    if index == "docs/kb-index.json":
        resolved = path
    else:
        resolved = str(PurePosixPath(index).parent / path)
    if not safe_path(resolved) or resolved not in paths or not resolved.endswith(".md"):
        raise ValueError(f"topic not in pinned tree: {resolved}")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("missing topic title")
    if not isinstance(status, str):
        status = "unreported"
    # Only discovery words, never full article/summary paragraphs.
    return {"path": resolved, "title": title.strip(), "index": index,
            "tags": sorted(set(normalize(" ".join(tags)))),
            "terms": sorted(set(normalize(" ".join(details)))) if details else [],
            "status_reported": status, "date_reported": verified if isinstance(verified, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", verified) else None}


def read_inputs(repo, workspace, export):
    base = workspace / repo["repository"]
    revision = repo["revision"]
    if not base.is_dir() or base.is_symlink():
        raise ValueError(f"missing or symlinked source directory: {repo['repository']}")
    if export:
        def read(path):
            candidate = base / path
            if candidate.is_symlink() or not candidate.resolve().is_relative_to(base.resolve()):
                raise ValueError("unsafe exported file path")
            return candidate.read_bytes()
        paths = set(json.loads(read("paths.json")))
    else:
        def git(*args):
            return subprocess.check_output(["git", "-C", str(base), *args], timeout=30)
        origin = git("config", "--get", "remote.origin.url").decode().strip()
        expected = f"https://github.com/faheemkhaskheli9/{repo['repository']}"
        if origin not in (expected, expected + ".git"):
            raise ValueError("checkout origin does not match public catalog")
        paths = set()
        for line in git("ls-tree", "-rz", revision).split(b"\0"):
            if line:
                meta, path = line.split(b"\t", 1)
                mode, kind, _ = meta.split()
                if mode in (b"100644", b"100755") and kind == b"blob":
                    paths.add(path.decode("utf-8"))
        read = lambda path: git("show", f"{revision}:{path}")
    return paths, read


def build(workspace, output=OUT, export=False, manifest_path=MANIFEST):
    output.mkdir(parents=True, exist_ok=True)
    counts = {}
    shards = {}
    for r in checked_manifest(manifest_path):
        paths, read = read_inputs(r, workspace, export)
        topics = {}
        for idx in r["indexes"]:
            if idx["path"] not in paths:
                raise ValueError(f"index not a regular file in pinned tree: {idx['path']}")
            raw = read(idx["path"])
            if git_blob_sha(raw) != idx["blob_sha"]:
                raise ValueError(f"index blob mismatch: {r['repository']}/{idx['path']}")
            text = raw.decode("utf-8")
            rows = json_rows(text) if idx["path"].endswith(".json") else markdown_rows(text)
            count = 0
            for raw_row in rows:
                row = normalize_row(raw_row, idx["path"], paths)
                if row["path"] in topics:
                    raise ValueError(f"duplicate topic path: {row['path']}")
                topics[row["path"]] = row
                count += 1
            if not count:
                raise ValueError(f"empty index: {idx['path']}")
        target = output / (r["repository"] + ".jsonl")
        target.write_text("".join(json.dumps(topics[p], ensure_ascii=False, sort_keys=True, separators=(",", ":"))+"\n" for p in sorted(topics)), encoding="utf-8")
        counts[r["repository"]] = len(topics)
        shards[r["repository"]] = {"count": len(topics), "sha256": hashlib.sha256(target.read_bytes()).hexdigest()}
    snapshot = {"schema_version": 1, "source_manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(), "shards": shards}
    (output / "snapshot.json").write_text(json.dumps(snapshot, indent=2, sort_keys=True)+"\n", encoding="utf-8")
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path, help="directory containing repository clones or connector exports")
    parser.add_argument("--export", action="store_true", help="read exported index files and paths.json instead of Git clones")
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    counts = build(args.workspace, args.output, args.export)
    print(json.dumps({"repositories": counts, "total": sum(counts.values())}, indent=2))


if __name__ == "__main__":
    main()
