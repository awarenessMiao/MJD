"""Verify local baselines or restore missing files from a pinned private release."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import tempfile

folder = Path(__file__).resolve().parents[1] / "models"
data = json.loads((folder / "manifest.json").read_text(encoding="utf8"))
repo = "awarenessMiao/MJD"


def verify(file, entry):
    if file.is_symlink() or not file.is_file() or file.stat().st_size != entry["size"]:
        raise SystemExit(f"文件缺失、为链接或大小不符，未覆盖 {file.name}")
    digest = sha256()
    with file.open("rb") as reader:
        for chunk in iter(lambda: reader.read(1048576), b""):
            digest.update(chunk)
    if digest.hexdigest() != entry["sha256"]:
        raise SystemExit(f"内容变化，保留现场 {file.name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["verify", "fetch"])
    parser.add_argument("models", nargs="*")
    args = parser.parse_args()
    for name in args.models or data["assets"]:
        if name not in data["assets"]:
            parser.error("可选 " + ", ".join(data["assets"]))
        entry = data["assets"][name]
        if entry["file"] != name + ".blend" or Path(name).name != name:
            parser.error("清单名称异常")
        path = folder / entry["file"]
        if args.action == "fetch" and not os.path.lexists(path):
            with tempfile.TemporaryDirectory(dir=folder) as tmp:
                subprocess.run(["gh", "release", "download", data["release"], "-R", repo,
                                "-p", path.name, "-D", tmp], check=True)
                source = Path(tmp) / path.name
                verify(source, entry)
                os.link(source, path)  # Fails if someone else created the target.
        verify(path, entry)
        print(name, "SHA-256 OK", entry["sha256"][:12])


if __name__ == "__main__":
    main()
