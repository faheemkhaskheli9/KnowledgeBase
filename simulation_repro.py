"""Validate pinned standalone simulation inventory; optionally execute trusted local copies."""
import argparse
import csv
import hashlib
import io
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath

from federated_search import load_topics

ROOT = Path(__file__).resolve().parent
INVENTORY = ROOT / "metadata/simulation-inventory.json"
REPORT = ROOT / "metadata/simulation-reproduction.json"
REPOS = frozenset({"Physical-Sciences-Knowledge-Base", "Engineering-Knowledge-Base",
                   "Life-Sciences-Knowledge-Base"})
SHA = re.compile(r"[0-9a-f]{40}")
DIGEST = re.compile(r"[0-9a-f]{64}")
MODEL = re.compile(r"[a-z0-9-]+/simulations/[a-z0-9-]+/simulation\.py")


def blob_hash(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def validate_inventory(data, topics):
    require(data.get("schema_version") == 1 and isinstance(data.get("models"), list),
            "invalid inventory")
    known = {(t.repo, t.revision, t.row["path"]) for t in topics}
    seen = set()
    for r in data["models"]:
        require(set(r) == {"repository","revision","topic","script","test","script_blob","test_blob"},
                "unexpected inventory fields")
        repo, rev, script = r["repository"], r["revision"], r["script"]
        require(repo in REPOS and isinstance(rev,str) and SHA.fullmatch(rev), "invalid repository/revision")
        require(isinstance(script,str) and MODEL.fullmatch(script), "invalid script path")
        require(r["test"] == str(PurePosixPath(script).with_name("test_simulation.py")),
                "test not colocated")
        require(all(isinstance(r[x],str) and SHA.fullmatch(r[x]) for x in ("script_blob","test_blob")),
                "invalid blob hash")
        # Inventory pins remain valid historical references after snapshot refresh.
        # Report stale associations separately rather than silently moving revisions.
        require(isinstance(r["topic"],str) and r["topic"].endswith(".md") and
                re.fullmatch(r"[a-zA-Z0-9_.-]+(?:/[a-zA-Z0-9_.-]+)*",r["topic"]) and
                not any(x in (".","..") for x in r["topic"].split("/")), "invalid topic path")
        key = (repo, rev, script)
        require(key not in seen, "duplicate model")
        seen.add(key)
    require(bool(seen),"empty inventory")
    return {"models":len(seen),"indexed_at_pin":sum(
        (r["repository"],r["revision"],r["topic"]) in known for r in data["models"])}


def validate_csv(raw):
    rows=list(csv.reader(io.StringIO(raw.decode("utf-8")),strict=True))
    require(len(rows)>1 and rows[0] and all(c.strip() for c in rows[0]),"empty CSV")
    require(len(set(rows[0]))==len(rows[0]) and all(len(r)==len(rows[0]) for r in rows),"invalid CSV shape")
    return len(rows)-1


def verified_bytes(workspace, repo, path, expected):
    root=workspace/repo
    candidate=root/path
    require(root.is_dir() and not root.is_symlink() and candidate.is_file() and
            not candidate.is_symlink() and candidate.resolve().is_relative_to(root.resolve()), "unsafe or missing local file")
    raw=candidate.read_bytes()
    require(blob_hash(raw)==expected, f"blob mismatch: {repo}/{path}")
    return raw


def run_model(workspace, model, timeout=30):
    """Only call for code explicitly trusted to execute; temp cwd is NOT a sandbox."""
    repo=model["repository"]
    script=verified_bytes(workspace,repo,model["script"],model["script_blob"])
    test=verified_bytes(workspace,repo,model["test"],model["test_blob"])
    with tempfile.TemporaryDirectory(prefix="kb-repro-") as d:
        base=Path(d)
        (base/"simulation.py").write_bytes(script)
        (base/"test_simulation.py").write_bytes(test)
        env={k:v for k,v in os.environ.items() if k in ("PATH","SYSTEMROOT","WINDIR","TMP","TEMP","LANG","LC_ALL")}
        env["PYTHONHASHSEED"]="0"
        def run(args):
            return subprocess.run([sys.executable,"-s","-B",*args],cwd=base,env=env,
                                  capture_output=True,timeout=timeout,check=True)
        result=run(["-m","unittest","-v"])
        m=re.search(rb"Ran (\d+) tests? in",result.stderr)
        require(m and int(m.group(1))>0 and b"skipped=" not in result.stderr and
                b"expected failures=" not in result.stderr, "no fully executed passing tests")
        a=run(["simulation.py"]).stdout
        b=run(["simulation.py"]).stdout
        rows=validate_csv(a)
        require(a==b,"repeat output differs")
        return {"repository":repo,"revision":model["revision"],"script":model["script"],
                "script_blob":model["script_blob"],"test_blob":model["test_blob"],
                "tests":int(m.group(1)),"csv_rows":rows,"output_sha256":digest(a),
                "repeat_equal":True}


def validate_report(data, inventory):
    require(data.get("schema_version")==1 and isinstance(data.get("runs"),list) and
            isinstance(data.get("python"),str) and bool(data["python"]) and
            isinstance(data.get("platform"),str) and bool(data["platform"]), "invalid report")
    expected={(r["repository"],r["revision"],r["script"]):(r["script_blob"],r["test_blob"])
              for r in inventory["models"]}
    seen=set()
    for r in data["runs"]:
        require(set(r)=={"repository","revision","script","script_blob","test_blob","tests","csv_rows","output_sha256","repeat_equal"},"invalid run fields")
        key=(r["repository"],r["revision"],r["script"])
        require(key not in seen and expected.get(key)==(r["script_blob"],r["test_blob"]),"unknown, duplicate or changed run")
        require(type(r["tests"]) is int and r["tests"]>0 and type(r["csv_rows"]) is int and r["csv_rows"]>0
                and r["repeat_equal"] is True and isinstance(r["output_sha256"],str) and DIGEST.fullmatch(r["output_sha256"]),"invalid run result")
        seen.add(key)
    require(seen==set(expected),"incomplete reproduction report")
    return {"models":len(seen),"tests":sum(r["tests"] for r in data["runs"]),"repeat_equal":len(seen)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workspace",type=Path,help="explicit local directory containing trusted model repositories")
    p.add_argument("--execute-trusted",action="store_true",help="authorize local execution; NOT sandboxed")
    p.add_argument("--output",type=Path,help="new reproduction report path")
    args=p.parse_args()
    inventory=json.loads(INVENTORY.read_text())
    coverage=validate_inventory(inventory,load_topics())
    if args.execute_trusted:
        if not args.workspace or not args.output:
            p.error("--execute-trusted requires --workspace and --output")
        if args.output.exists():
            p.error("output already exists; choose a new report path")
        runs=[run_model(args.workspace,m) for m in inventory["models"]]
        data={"schema_version":1,"python":platform.python_version(),"platform":platform.platform(),"runs":runs}
        summary=validate_report(data,inventory)
        args.output.write_text(json.dumps(data,indent=2)+"\n")
    else:
        if args.workspace or args.output:
            p.error("execution requires explicit --execute-trusted")
        summary=validate_report(json.loads(REPORT.read_text()),inventory)
    print(json.dumps({"inventory":coverage,"recorded_run":summary},indent=2))


if __name__=="__main__":
    main()
