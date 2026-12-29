"""Export inputs only. Avoid exposing adjacent answers or historical verdicts."""
import argparse
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

cases = Path(__file__).resolve().parents[1] / "bench/cases"
cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument("case", choices=[f"R{i:02}" for i in range(1,8)])
cli.add_argument("output", type=Path)
args = cli.parse_args()
base = cases / args.case
if args.output.suffix != ".zip" or base.resolve() in args.output.resolve().parents:
    cli.error("请使用题目目录以外的新 .zip 路径")
names = {
    "R01":["compare.png"],"R02":["front.png","oblique.png"],
    "R03":["000.png","020.png","044.png","092.png","172.png"],
    "R04":["record.md","knee.npz"],"R05":["record.md"],
    "R06":["compare.png"],"R07":["body.png","motion.png"],
}[args.case] + ["问题.txt"]
if base.is_symlink() or any(not (base/n).is_file() or (base/n).is_symlink() for n in names):
    cli.error("题目缺文件或含链接")
with ZipFile(args.output,"x",compression=ZIP_DEFLATED) as z:
    for name in names:
        z.write(base/name,name)
with ZipFile(args.output) as z:
    assert sorted(z.namelist()) == sorted(names) and z.testzip() is None
print(args.case, len(names), "份题面文件", args.output)
