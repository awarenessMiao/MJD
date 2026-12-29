"""Independent visual review. Checks provenance and explicit findings, not pixels."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import uuid

POSES = ("neutral", "slight", "seated", "deep", "returnPose")
VIEWS = ("whole", "detail")
SUFFIX = {".png", ".webp", ".jpg", ".jpeg"}
EMPTY = {"", "ok", "pass", "na", "pending", "待测", "待查", "无", "-", "待填", "unknown", "todo", "n/a"}


def filled(s):
    return isinstance(s, str) and s.strip().lower() not in EMPTY


def observation():
    return dict(visibility="", motion="", target="", evidence="")


def blank():
    return dict(revision=uuid.uuid4().hex, owner="", goal="", regions=[], intents={}, trial={}, model="",
                change="", comparison="", poses={p: dict(frame="", whole="", detail="") for p in POSES})


def file_at(base, value, image=False):
    if not filled(value) or Path(value).is_absolute():
        raise ValueError("需要试件目录内的相对文件路径")
    p = (base / value).resolve()
    if not p.is_relative_to(base.resolve()) or not p.is_file() or not p.stat().st_size:
        raise ValueError(f"文件缺失、为空或在试件目录外 {value}")
    if image:
        with p.open("rb") as f:
            head = f.read(16)
        ok = (head.startswith(b"\x89PNG\r\n\x1a\n") or head.startswith(b"\xff\xd8\xff")
              or (head[:4] == b"RIFF" and head[8:12] == b"WEBP"))
        size = p.stat().st_size
        with p.open("rb") as f:
            f.seek(max(0, size - 12))
            tail = f.read()
        if head.startswith(b"\x89PNG"):
            ok = ok and size >= 57 and head[12:16] == b"IHDR" and tail[4:8] == b"IEND"
        elif head.startswith(b"\xff\xd8"):
            ok = ok and size > 24 and tail.endswith(b"\xff\xd9")
        elif head.startswith(b"RIFF"):
            ok = ok and size > 24 and int.from_bytes(head[4:8], "little") + 8 == size
        if p.suffix.lower() not in SUFFIX or not ok:
            raise ValueError(f"需要 PNG、JPEG 或 WebP 原图 {value}")
    return p


def sha(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for part in iter(lambda: f.read(1048576), b""):
            h.update(part)
    return h.hexdigest()


def digest(obj):
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def plan(v):
    for key in ("revision", "owner", "goal"):
        if not filled(v.get(key)):
            raise ValueError("visual 缺 " + key)
    names = v.get("regions")
    if (not isinstance(names, list) or not names or not all(filled(k) for k in names)
            or len({k.strip() for k in names}) != len(names)):
        raise ValueError("visual.regions 需逐一列出受影响部位且不重复")
    intents = v.get("intents", {})
    if not isinstance(intents, dict) or any(k not in names or not filled(r) for k,r in intents.items()):
        raise ValueError("intents 须按受检部位列明预先指定的可见构件和依据")
    return names


def contradiction(s, specified=False):
    # A small extra tripwire, never used to infer that a view is good.
    for part in re.split(r"[。；，,;\n]", s):
        if re.search(r"不能通过|不通过|不合格|未达标|不放行", part):
            return True
        part = re.sub(r"(?:(?:未能|并未|未|无法|不能|不再|没有|无|看不)(?:直接|清晰|明显|仍然|任何|能|新增|再|能直接)?"
                      r"(?:看进壳内?|看见|看到|可见|见|发现|出现|发生|观察到|有|到)?"
                      r"(?:内部的?|明显)?(?:连杆外露|内件外露|连杆|露杆|露轴|露件|露内杆|空腔|内件|穿模|夹皮|硬碰|回位失败|露骨架)"
                      r"|(?:不能|无法|未能|不再)(?:直接)?看进壳内?)", "", part)
        if re.search(r"回位失败|仍有(?:硬碰|夹皮|穿模)|must fail|cannot pass|能看进壳|(?:可见|看到|看见)空腔",part,re.I):
            return True
        if not specified and re.search(r"露杆保留|露内杆|仍露杆|连杆外露|内件外露|"
                                       r"(?:可见|看到|看见)(?:内部的?)?(?:连杆|内件)", part):
            return True
    return False


def findings(label, row, intent=None):
    bad = []
    for key, allowed in (("visibility", ("covered", "seam", "specified")),
                         ("motion", ("clear",)), ("target", ("met",))):
        if row.get(key) not in allowed:
            bad.append(f"{label} {key}={row.get(key) or '待查'}")
    if row.get("visibility") == "specified" and (not filled(intent) or row.get("intent") != intent):
        bad.append(label + " 设计性外露须引用本轮明确要求")
    note = row.get("evidence")
    if (not filled(note) or contradiction(note, row.get("visibility") == "specified")
            or re.fullmatch(r"(?:图\d+|第\d+格|站姿|相对上版|与上版|与原版|[，。 .、])*(?:没有新增|无新增|没有退步|无退步|相同|一致|未变|同上)(?:问题|露件|缺陷|变化)?[。 .]*", note.strip())):
        bad.append(label + " 缺具体判读或与通过矛盾")
    return bad


def trial_errors(v, base):
    bad = []
    regions = plan(v)
    if set(v.get("trial", {})) != set(regions):
        bad.append("试件范围与受检部位不一致")
    for region in regions:
        row = v.get("trial", {}).get(region, {})
        if not filled(row.get("pose")):
            bad.append("试件缺最差姿态 " + region)
        try:
            file_at(base, row.get("image"), True)
        except ValueError as e:
            bad.append(f"试件 {region} {e}")
        bad += findings("试件 " + region, row, v.get("intents", {}).get(region))
    return bad


def bundle(v, base):
    """Only the brief, unlabelled-by-author views, and hashes go to the reader."""
    regions = plan(v)
    model = file_at(base, v.get("model"))
    if model.suffix.lower() in SUFFIX or model.suffix.lower() in {".md", ".txt"}:
        raise ValueError("需要实际候选模型，不能只用说明或图片")
    trial = {k: {"row": v["trial"][k], "image": sha(file_at(base, v["trial"][k]["image"], True))}
             for k in regions}
    brief = dict(trial_hash=digest([v["owner"], trial]), intents=v.get("intents", {}), revision=v["revision"], goal=v["goal"], regions=regions, model_sha256=sha(model), poses={})
    files = {}
    for pose in POSES:
        row = v["poses"].get(pose, {})
        if not filled(row.get("frame")):
            raise ValueError("缺姿态或帧号 " + pose)
        view = dict(frame=row["frame"])
        for kind in VIEWS:
            src = file_at(base, row.get(kind), True)
            name = pose + "-" + kind + src.suffix.lower()
            files[name] = src
            view[kind] = {"file": name, "sha256": sha(src)}
        if view["whole"]["sha256"] == view["detail"]["sha256"]:
            raise ValueError(pose + " 整体与局部不得使用同一张图")
        brief["poses"][pose] = view
    # A contact sheet may span poses. Require an explicit locator per pose.
    if len({r["frame"].strip() for r in brief["poses"].values()}) != len(POSES):
        raise ValueError("五个检查点须分别标姿态与帧号或拼图格号")
    return brief, files


def packet(path, d):
    v = d["visual"]
    brief, files = bundle(v, path.parent)
    dest = path.with_suffix(".review")
    dest.mkdir(exist_ok=False)
    for name, src in files.items():
        shutil.copyfile(src, dest / name)
    template = dict(packet=digest(brief), reviewer="", independent=False,
                    poses={pose: {k: observation() for k in brief["regions"]} for pose in POSES})
    for name, data in (("brief.json", brief), ("review.json", template)):
        (dest / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print("仅将该目录和 visual.md 的判据交给独立评审，先阅图再填写 review.json", dest)


def review_errors(path, d):
    v = d["visual"]
    bad = []
    if v.get("change") not in ("better", "same", "first") or not filled(v.get("comparison")):
        bad.append("缺对照依据或已退步。same 只表示未退步")
    if d["checks"].get("expression", {}).get("evidence") != "@visual":
        bad.append("expression.evidence 必须引用 @visual，禁止用自由判词代替逐姿验收")
    brief, _ = bundle(v, path.parent)
    folder = path.with_suffix(".review")
    if folder.is_symlink() or not folder.is_dir():
        return bad + ["缺独立评审目录，请运行 packet"]
    def read(name):
        p = folder / name
        if p.is_symlink():
            raise ValueError("不能借用别处的评审 " + name)
        return json.loads(p.read_text(encoding="utf8"))
    review = read("review.json")
    if brief != read("brief.json") or review.get("packet") != digest(brief):
        bad.append("模型、要求或图像变更，原判读失效")
    for p in brief["poses"].values():
        for key in VIEWS:
            ref = p[key]
            f = folder / ref["file"]
            if f.is_symlink() or not f.is_file() or sha(f) != ref["sha256"]:
                bad.append("评审图片缺失或内容已变 " + f.name)
    name = review.get("reviewer")
    if (not filled(name) or name.strip().casefold() == v["owner"].strip().casefold()
            or review.get("independent") is not True):
        bad.append("缺独立评审，不能由作者自批")
    if set(review["poses"]) != set(POSES):
        bad.append("姿态集合与任务不符")
    for pose in POSES:
        rows = review["poses"].get(pose, {})
        if set(rows) != set(brief["regions"]):
            bad.append(pose + " 受检部位与任务不符")
        for k in brief["regions"]:
            bad += findings(pose + " " + k, rows.get(k, {}), brief["intents"].get(k))
    return bad


def errors(d, path, level):
    v = d.get("visual")
    bad = []
    if level >= 1:
        texts = [d.get("checks", {}).get(k, {}).get("evidence", "") for k in ("seams",)]
        if level >= 2:
            texts += [d.get("checks", {}).get(k, {}).get("evidence", "") for k in ("views", "expression")]
            texts += [d.get("form", {}).get(k, "") for k in ("frontView","sideView","backView","oblique",*POSES,"remaining")]
        if any(isinstance(t, str) and contradiction(t) for t in texts):
            bad.append("外观判词含明确缺陷或否决，暂停核图。旧版差异另记 comparison")
    if not isinstance(v, dict):
        return bad + ["缺 visual。历史验收不可沿用，另存后 add 并复核"]
    try:
        plan(v)
        if level >= 1:
            bad += trial_errors(v, path.parent)
        if level >= 2:
            bad += review_errors(path, d)
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as e:
        bad.append("外观证据不全或格式有误 " + str(e))
    return bad
