"""Open a clean local experiment from exactly one verified Blender snapshot."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
from models import data, folder, verify

root = folder.parent
check = root / "skills/mjd-design/scripts/check.py"
cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument("base", choices=data["assets"])
cli.add_argument("name", help="单层新目录名")
cli.add_argument("events", nargs="+", choices="sculpt design resize fastener motion repair print diagnose".split())
cli.add_argument("--goal", required=True)
cli.add_argument("--owner", required=True)
cli.add_argument("--region", action="append", default=[])
args = cli.parse_args()
if (not args.name.strip() or Path(args.name).name != args.name or args.name.startswith(".")
        or not args.goal.strip() or not args.owner.strip()):
    cli.error("请使用新的单层试验名和明确的目标、作者")
if set(args.events) & {"motion","sculpt","design","resize"} and not args.region:
    cli.error("请用 --region 标出受影响部位，可重复")
if len(set(args.region)) != len(args.region) or any(not k.strip() for k in args.region):
    cli.error("受影响部位不能重复或空白")
entry = data["assets"][args.base]
original = folder / entry["file"]
verify(original, entry)
experiments = root / "experiments"
if experiments.is_symlink() or not experiments.is_dir():
    cli.error("experiments 需为项目内的普通目录")
job = experiments / args.name
if job.exists() or job.is_symlink():
    cli.error("试验名已存在，拒绝覆盖")
job.mkdir()
p = job / "check.json"
model = job / "candidate.blend"
shutil.copyfile(original, model)
verify(model, entry)
subprocess.run([sys.executable,"-B",str(check),"init",str(p),*args.events],check=True)
d = json.loads(p.read_text(encoding="utf8"))
d["baseline"] = dict(release=data["release"], **entry)
if "visual" in d:
    v = d["visual"]
    v.update(owner=args.owner,goal=args.goal,regions=args.region,model=model.name)
    for key in args.region:
        v["trial"][key]=dict(pose="",image="",visibility="",motion="",target="",evidence="")
p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
(job/"README.md").write_text(f"# {args.name}\n\n{args.goal}\n\n基准 {args.base} · {data['release']} · {entry['sha256']}\n\n作者 {args.owner}。未验收。只编辑 candidate.blend。\n",encoding="utf8")
print("已建立试件，尚未验收",job)
