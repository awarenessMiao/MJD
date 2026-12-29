"""Mechanical doll stage checklist. Python 3.9+, standard library only."""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import visual

STAGES = ["plan", "form", "review", "digital", "physical"]
RULES = {
    "brief": (0, "定风格、锁定尺寸、同尺度视图、优先区及退回条件"),
    "lines": (1, "单侧原型跨分件检查四线、体积峰与负空间，含剪影和单色图"),
    "seams": (1, "确认接缝两侧切向、可见内件、薄边、净空和选择理由"),
    "views": (2, "同姿整身与局部正侧背斜对比，核尺寸和最差区域"),
    "expression": (2, "带壳常用姿势、弯曲和复位图，对照夹皮和露缝"),
    "handling": (4, "成品穿衣、摆拍、换件、手感和复位观察"),
    "source": (0, "基准版本、单位、零件与材料、左右和替换件"),
    "mechanism": (0, "关节轴、遮挡、壳件配对和对标型号证据"),
    "datum": (0, "站姿、量高口径、插深与尺寸链"),
    "change": (0, "保留或重做哪些接口，选用该方案的依据"),
    "parts": (0, "实物五金分类、孔、头窝、槽、材料与工艺"),
    "target": (3, "回读成品量两条高度、左右及腕落点"),
    "engage": (3, "复测孔、轴、插深、槽、壁、螺纹啮合、工具路径"),
    "poses": (3, "裸架和带壳分别转动及复位，三面观察与首碰"),
    "load": (3, "质量、力臂和保持力矩估算或限制"),
    "export": (3, "分件回读、封闭、自交、杂片、材料分组、排液"),
    "symptom": (0, "故障重现条件及候选原因"),
    "sample": (4, "同材代表件与五金实测，装拆、清孔、间隙与活动范围"),
    "wear": (4, "负载、静置、循环、穿壳复验及停止条件"),
}
EVENTS = {
    "sculpt": "mechanism datum change engage poses load sample wear",
    "design": "mechanism change parts engage poses load sample wear",
    "resize": "mechanism datum change parts target engage poses load sample wear",
    "fastener": "parts change engage poses load sample wear",
    "motion": "mechanism change engage poses load sample wear",
    "repair": "change engage poses load sample wear",
    "print": "parts engage poses load sample wear",
    "diagnose": "mechanism symptom poses load sample wear",
}
FIT_EVENTS = {"fastener", "resize", "design", "print"}


FORM_EVENTS = {"design", "resize", "sculpt"}
VISUAL_EVENTS = FORM_EVENTS | {"motion"}
FORM_TASKS = {"brief", "lines", "seams", "views", "expression", "handling"}
FIELDS = [
    "style scope camera landmarks constraints rollback",
    "outer inner front back spacing peaks silhouette mono joint wall tradeoff",
    "whole detail frontView sideView backView oblique silhouetteAfter monoAfter neutral slight seated deep returnPose remaining",
]


def blank_form(old):
    locks = [{"name": r.get("name"), "goal": r.get("goal"), "tol": r.get("tol"), "actual": None}
             for r in old.get("locks", [{}])]
    return dict(locks=locks, **{field: "" for group in FIELDS for field in group.split()})


def form_errors(form, level):
    bad = []
    for group in FIELDS[:level+1]:
        for key in group.split():
            v = form.get(key)
            if not isinstance(v, str) or v.strip().lower() in {"", "pass", "ok", "na", "pending", "待测", "无", "-"}:
                bad.append("造型记录缺 " + key)
    rows = form.get("locks")
    if not isinstance(rows, list) or not rows:
        return bad + ["缺锁定尺寸"]
    seen = set()
    for row in rows:
        k = str(row.get("name") or "").strip()
        if (not k or k in seen or not num(row.get("goal")) or
                not num(row.get("tol")) or row["tol"] < 0):
            bad.append("锁定尺寸未命名、重复或缺目标与容差 " + k)
        elif level >= 2 and (not num(row.get("actual")) or abs(row["actual"]-row["goal"]) > row["tol"]+1e-9):
            bad.append(k + " 回读缺失或超差")
        seen.add(k)
    return bad


def required(events):
    if not events or set(events) - EVENTS.keys():
        raise ValueError("事件须选 " + ", ".join(EVENTS))
    tasks = {"source", "export"}.union(*(EVENTS[x].split() for x in events))
    if FORM_EVENTS.intersection(events):
        tasks.update(FORM_TASKS)
    if VISUAL_EVENTS.intersection(events):
        tasks.add("expression")
    return tasks


def start(path, ev, init):
    req = required(ev)
    d = {"events": [], "checks": {}} if init else json.loads(path.read_text(encoding="utf8"))
    d["events"] = sorted(set(d["events"] + ev))
    all_req = required(d["events"])
    if VISUAL_EVENTS.intersection(d["events"]) and (set(ev) - {"diagnose"} or "visual" not in d):
        d["visual"] = visual.blank()
        req.add("expression")
    if FORM_EVENTS.intersection(d["events"]) and (set(ev) - {"diagnose"} or "form" not in d):
        req.update(FORM_TASKS)
        d["form"] = blank_form(d.get("form", {}))
    if "resize" in d["events"] and set(ev) - {"diagnose"}:
        req.update(("datum", "target"))
        h = d.get("height", {})
        d["height"] = {k: h.get(k) for k in ("goal", "tolerance", "use_neck_or_peg")}
        d["height"].update(sole=None, neck=None, peg=None)
    if FIT_EVENTS.intersection(d["events"]) and set(ev) - {"diagnose"}:
        # Preserve the interface inventory so a change cannot silently drop other rows.
        rows = d.get("fits") or [{"id": "", "kind": "running"}]
        for row in rows:
            if row.get("kind") == "running" or "hole_min" in row or "shaft_max" in row:
                row.update(hole_min=None, shaft_max=None)
            if "evidence" in row or row.get("kind") != "running":
                row["evidence"] = ""
        d["fits"] = rows
    for k, (n, label) in RULES.items():
        if k in req or (k in all_req and k not in d["checks"]):
            d["checks"][k] = dict(stage=STAGES[n], task=label, status="", evidence="", next="")
    with path.open("x" if init else "w", encoding="utf8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)


def num(x):
    return type(x) in (int, float) and math.isfinite(x)


def present(x):
    return bool(str(x or "").strip())


def height_errors(h, level):
    base = h.get("use_neck_or_peg")
    if (base not in ("neck", "peg") or not num(h.get("goal")) or h["goal"] <= 0
            or not num(h.get("tolerance")) or h["tolerance"] < 0):
        return ["需正目标高度、非负容差和 neck 或 peg 基准"]
    if not level:
        return []
    if (not all(num(h.get(x)) for x in ("sole", "neck", "peg"))
            or min(h["neck"], h["peg"]) <= h["sole"]):
        return ["高度缺值或基准无效"]
    a = h[base] - h["sole"]
    print("选定高度 mm", round(a, 3), "目标偏差", round(a - h["goal"], 3))
    return ["高度超差"] if abs(a - h["goal"]) > h["tolerance"] + 1e-9 else []


def fit_errors(rows, no_hardware):
    bad = []
    if not isinstance(rows, list):
        return ["fits 须为列表"]
    if not rows and not no_hardware:
        return ["缺代表配合"]
    for r in rows:
        # An unused template is allowed only when there is no hardware.
        if no_hardware and not any(present(r.get(k)) for k in ("id", "evidence")) and all(
                r.get(k) is None for k in ("hole_min", "shaft_max")):
            continue
        i = str(r.get("id") or "").strip()
        kind = r.get("kind")
        if not i:
            bad.append("未命名 缺配合数据")
        elif kind == "running" and all(num(r.get(x)) and r[x] > 0 for x in ("hole_min", "shaft_max")):
            gap = r["hole_min"] - r["shaft_max"]
            print(i, "最坏直径间隙 mm", round(gap, 4))
            if gap <= 0:
                bad.append(i + " 有卡死风险")
        elif kind not in ("press", "fixed") or not present(r.get("evidence")):
            bad.append(i + " 缺配合数据")
    return bad


def check(d, stage, path=None):
    level = STAGES.index(stage)
    events = set(d["events"])
    bad = []
    allow_na = set()
    if events == {"diagnose"}:
        allow_na.add("export")
    if "fastener" not in events:
        allow_na.add("parts")
    for k in sorted(required(events)):
        n, task = RULES[k]
        if n > level:
            continue
        r = d["checks"].get(k, {})
        s = r.get("status")
        if (s != "pass" and not (s == "na" and k in allow_na)) or not present(r.get("evidence")):
            hint = "本项不能跳过" if s == "na" and k not in allow_na else "请补测量或说明"
            bad.append(f"{k} {task} {s or '未填'} {r.get('next') or hint}")
    if events & FORM_EVENTS:
        bad += form_errors(d.get("form", {}), level)
    if events & VISUAL_EVENTS:
        if path is None:
            bad.append("请从检查记录路径复核图片与评审包")
        else:
            bad += visual.errors(d, path, level)
    if "resize" in events:
        bad += height_errors(d.get("height", {}), level >= 2)
    if level >= 3 and events & FIT_EVENTS:
        no_hardware = d["checks"].get("parts", {}).get("status") == "na" and "parts" in allow_na
        bad += fit_errors(d.get("fits", []), no_hardware)
    print("\n".join(bad) if bad else "该阶段记录与可执行校验通过。脚本未判断画面、身份真实性或实物性能。")
    return 1 if bad else 0


if __name__ == "__main__":
    try:
        cmd, p, *args = sys.argv[1:]
        p = Path(p)
        if cmd in ("init", "add"):
            start(p, args, cmd == "init")
        elif cmd == "packet" and not args:
            data = json.loads(p.read_text(encoding="utf8"))
            if not VISUAL_EVENTS.intersection(data["events"]):
                raise ValueError("当前事件未触发外观评审")
            if check(data, "form", p):
                sys.exit(1)
            visual.packet(p, data)
        elif cmd == "check" and len(args) == 1 and args[0] in STAGES:
            sys.exit(check(json.loads(p.read_text(encoding="utf8")), args[0], p))
        else:
            raise ValueError("使用 init/add 文件 事件... 或 packet 文件 或 check 文件 plan|form|review|digital|physical")
    except (IndexError, KeyError, ValueError, OSError, TypeError, AttributeError, OverflowError) as e:
        sys.exit(str(e))
