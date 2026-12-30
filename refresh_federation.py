"""Refresh public indexes from explicit cached origin/main refs or fresh Git clones."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from build_federated_index import MANIFEST, OUT, checked_manifest, build, SHA
from federated_search import load_topics


def git(directory, *args):
    return subprocess.check_output(["git", "-C", str(directory), *args], timeout=120)


def source_url(repo):
    return "https://github.com/faheemkhaskheli9/" + repo


# Only consolidated domain-layout repositories may discover new index files.
DOMAIN_LAYOUT = frozenset({"Physical-Sciences-Knowledge-Base",
                           "Engineering-Knowledge-Base", "Life-Sciences-Knowledge-Base"})


def index_paths(name, known, tree):
    """Keep known indexes and discover documented top-level science domains."""
    paths = set(known)
    if name in DOMAIN_LAYOUT:
        for path in tree:
            if path.count("/") != 1 or not path.endswith("/INDEX.md"):
                continue
            domain = path.split("/")[0]
            if domain.startswith("."):
                continue
            if all(f"{domain}/{file}" in tree for file in ("README.md", "AGENTS.md", "SOURCES.md")):
                paths.add(path)
    for path in paths:
        if path not in tree:
            raise ValueError(f"missing known index: {name}/{path}")
    return sorted(paths)


def new_manifest(workspace, current):
    """Read origin/main, not worktree/HEAD. Fail closed on any missing index."""
    records = []
    for old in current:
        name = old["repository"]
        root = workspace / name
        if not root.is_dir() or root.is_symlink():
            raise ValueError(f"missing or symlinked checkout: {name}")
        origin = git(root, "config", "--get", "remote.origin.url").decode().strip()
        if origin not in (source_url(name), source_url(name)+".git"):
            raise ValueError(f"noncanonical origin: {name}")
        revision = git(root, "rev-parse", "refs/remotes/origin/main").decode().strip()
        if not SHA.fullmatch(revision):
            raise ValueError(f"invalid origin/main for {name}")
        tree = {}
        for item in git(root, "ls-tree", "-rz", revision).split(b"\0"):
            if item:
                meta, path = item.split(b"\t", 1)
                mode, kind, sha = meta.decode().split()
                if mode in ("100644", "100755") and kind == "blob":
                    tree[path.decode("utf-8")] = sha
        indexes = []
        for path in index_paths(name, (i["path"] for i in old["indexes"]), tree):
            indexes.append({"path":path,"blob_sha":tree[path]})
        records.append({"repository":name,"revision":revision,"indexes":indexes})
    return {"schema_version":1,"repositories":records}


def fetch_public(workspace, current):
    """Clone allowlisted public main branches; no source worktree or code execution."""
    for old in current:
        name = old["repository"]
        target = workspace / name
        if target.exists():
            raise ValueError(f"fresh fetch target already exists: {name}")
        subprocess.run(["git","-c","core.hooksPath=/dev/null","clone","--depth","1",
                        "--no-checkout","--branch","main", "--single-branch",
                        source_url(name)+".git",str(target)],check=True,timeout=180)


def refresh(workspace, manifest=MANIFEST, output=OUT, apply=False):
    current = checked_manifest(manifest)
    proposed = new_manifest(workspace,current)
    changed = [r["repository"] for r,prev in zip(proposed["repositories"],current) if r != prev]
    if not changed:
        # Even a no-op must reject corrupt current outputs.
        topics=load_topics(output,manifest)
        return {"changed_repositories": [], "topics":len(topics),"applied":False}
    with tempfile.TemporaryDirectory(prefix="kb-refresh-",dir=manifest.parent) as temp:
        temp=Path(temp)
        staged_manifest=temp/"source-manifest.json"
        staged_manifest.write_text(json.dumps(proposed,indent=2)+"\n",encoding="utf-8")
        staged_topics=temp/"topics"
        counts=build(workspace,staged_topics,manifest_path=staged_manifest)
        topics=load_topics(staged_topics,staged_manifest)
        if len(topics)!=sum(counts.values()):
            raise ValueError("staged topic count mismatch")
        if apply:
            # Git publication is atomic. Failure before here leaves files intact;
            # checksums reject interrupted local publication.
            output.mkdir(parents=True,exist_ok=True)
            for path in sorted(staged_topics.iterdir()):
                shutil.copyfile(path,output/path.name)
            shutil.copyfile(staged_manifest,manifest)
        return {"changed_repositories":changed,"topics":len(topics),"applied":apply,"counts":counts}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--workspace",type=Path,help="existing public Git clones with fetched origin/main")
    mode.add_argument("--fetch",action="store_true",help="clone public sources to a fresh temporary directory")
    p.add_argument("--apply",action="store_true",help="replace local snapshot after validation (otherwise dry run)")
    args=p.parse_args()
    if args.fetch:
        with tempfile.TemporaryDirectory(prefix="kb-public-") as tmp:
            workspace=Path(tmp)
            fetch_public(workspace,checked_manifest())
            result=refresh(workspace,apply=args.apply)
    else:
        result=refresh(args.workspace,apply=args.apply)
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
