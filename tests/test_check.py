"""The successful examples are synthetic checks of logic, never model approvals."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
CLI = Path(os.environ.get("MJD_CHECK", ROOT/"skills/mjd-design/scripts/check.py"))
LEGACY = ROOT / "tests/H5.legacy.json"


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf8")


class Gate(unittest.TestCase):
    def setUp(self):
        t = TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.case = self.root/"case.json"
        self.packet = self.case.with_suffix(".review")
        self.reply = self.packet/"review.json"

    def run_cli(self, cmd, *args, expect=0, message=""):
        r = subprocess.run([sys.executable, "-B", str(CLI), cmd, str(self.case), *args],
                           text=True, capture_output=True)
        text = r.stdout + r.stderr
        self.assertEqual(r.returncode, expect, text)
        self.assertNotIn("Traceback", text)
        self.assertIn(message, text)
        return text

    def reject(self, message, stage="review"):
        return self.run_cli("check", stage, expect=1, message=message)

    def fixture(self, event="motion", intents=None):
        self.run_cli("init",event)
        d = read(self.case)
        for k, r in d["checks"].items():
            r.update(status="pass",evidence="@visual" if k=="expression" else "模拟记录 T01")
        if "form" in d:
            d["form"]={k:"测量表 T01" for k in d["form"]}
            d["form"]["locks"]=[dict(name="L",goal=10,tol=.01,actual=10)]
            d["fits"]=[dict(id="pin",kind="running",hole_min=4.1,shaft_max=4)]
        v = d["visual"]
        v.update(intents=intents or {},owner="builder",goal="测试用目标，仅验证记录流程",regions=["左膝","左髋"],
                 change="same",comparison="与测试前一版同视角一致",model="candidate.blend")
        (self.root/v["model"]).write_bytes(b"synthetic model, not a deliverable")
        # Existing image files stand in for contact sheets. Tests do not score their contents.
        for a,b in (("000","full"),("092","detail")):
            shutil.copyfile(ROOT/f"bench/cases/R03/{a}.png", self.root/(b+".png"))
        self.good=dict(visibility="seam",motion="clear",target="met",evidence="测试格位 2 仅见分缝")
        for k in v["regions"]:
            v["trial"][k]=dict(pose="90 后侧",image="detail.png",**self.good)
        for i, row in enumerate(v["poses"].values()):
            row.update(frame=f"图板第 {i+1} 格", whole="full.png",detail="detail.png")
        save(self.case, d)
        return d

    def complete(self, event="motion", intents=None):
        d=self.fixture(event,intents)
        self.run_cli("packet")
        r=read(self.reply)
        r.update(reviewer="independent",independent=True)
        for rows in r["poses"].values():
            for item in rows.values():
                item.update(self.good)
        save(self.reply,r)
        return d,r

    def test_legacy_h5_cannot_sign_off(self):
        d=read(LEGACY)
        save(self.case,d)
        self.reject("缺 visual")
        d["checks"]["expression"]["evidence"]="屈膝时能直接看见内部连杆，坐姿能看到空腔，本项不能通过。"
        save(self.case,d)
        self.reject("明确缺陷")
        self.reject("明确缺陷","digital")

    def test_h5_counterexample_even_with_complete_structured_record(self):
        d,r=self.complete("design")
        d["checks"]["expression"]["evidence"]=read(LEGACY)["checks"]["expression"]["evidence"]
        save(self.case,d)
        self.reject("必须引用")
        d["checks"]["expression"]["evidence"]="@visual"
        d["form"]["backView"]="背孔、膝后露杆保留。"
        save(self.case,d)
        self.reject("明确缺陷")
        d["form"]["backView"]="膝后未见露杆，髋口看不到空腔。"
        save(self.case,d)
        self.run_cli("check","review")

    def test_no_self_approval_or_old_verdict_in_packet(self):
        d=self.fixture()
        self.run_cli("packet")
        brief=read(self.packet/"brief.json")
        self.assertEqual(set(brief),{"goal","regions","intents","revision","trial_hash","model_sha256","poses"})
        self.assertNotIn("builder",str(brief))
        self.reject("缺独立评审")
        r=read(self.reply)
        r.update(reviewer=" BUILDER ",independent=True)
        save(self.reply,r)
        self.reject("不能由作者自批")
        self.run_cli("packet",expect=1)
        self.assertEqual(r,read(self.reply))

    def test_no_preexisting_issue_waiver(self):
        d,r=self.complete()
        entry=r["poses"]["seated"]["左髋"]
        for key,bad in (("visibility","cavity"),("visibility","exposed"),("visibility","unclear"),
                        ("target","missed"),("target","unknown"),("motion","collision"),
                        ("motion","pinch"),("motion","return_error"),("motion","unknown")):
            entry.update(self.good)
            entry[key]=bad
            save(self.reply,r)
            self.reject("seated 左髋 "+key)
        entry.update(self.good)
        entry.update(visibility="specified")
        save(self.reply,r)
        self.reject("设计性外露")
        entry.update(intent="没有事先约定的许可")
        save(self.reply,r)
        self.reject("设计性外露")
        entry.update(self.good)
        entry["evidence"]="屈膝时能直接看见内部连杆，坐姿能看到空腔，本项不能通过。"
        save(self.reply,r)
        self.reject("与通过矛盾")

    def test_review_text_boundary(self):
        d,r=self.complete(intents={"左膝":"本轮明确展示关节杆，核图 7"})
        item=r["poses"]["deep"]["左膝"]
        for note in ("图7，不能看进壳内","图7，未看到连杆","第2格，看不到内件"):
            item["evidence"]=note
            save(self.reply,r)
            self.run_cli("check","review")
        for note in ("无新增","站姿无新增露件。","图7，能看进壳内","图7，看到连杆"):
            item["evidence"]=note
            save(self.reply,r)
            self.reject("与通过矛盾")
        item.update(visibility="specified",intent="本轮明确展示关节杆，核图 7",evidence="图7，可见连杆")
        save(self.reply,r)
        self.run_cli("check","review")
        item.update(evidence="图7，可见连杆，仍有穿模")
        save(self.reply,r)
        self.reject("与通过矛盾")

    def test_replaced_trial_evidence_invalidates_review(self):
        d=self.fixture()
        shutil.copyfile(self.root/"full.png",self.root/"trial.png")
        d["visual"]["trial"]["左髋"]["image"]="trial.png"
        save(self.case,d)
        self.run_cli("packet")
        shutil.copyfile(self.root/"detail.png",self.root/"trial.png")
        self.reject("原判读失效")
        (self.root/"trial.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        self.reject("需要 PNG","form")

    def test_coverage(self):
        d,r=self.complete()
        del r["poses"]["deep"]["左膝"]
        save(self.reply,r)
        self.reject("deep 受检部位")
        del r["poses"]["slight"]
        save(self.reply,r)
        self.reject("姿态集合")

    def test_change_does_not_override_target(self):
        d,r=self.complete()
        for value in ("worse","unknown",""):
            d["visual"]["change"]=value
            save(self.case,d)
            self.reject("对照依据")

    def test_trial_and_views(self):
        d=self.fixture()
        row=d["visual"]["trial"]["左膝"]
        row["visibility"]="exposed"
        save(self.case,d)
        self.reject("左膝 visibility","form")
        row.update(self.good)
        d["visual"]["poses"]["deep"]["whole"]="detail.png"
        save(self.case,d)
        self.run_cli("packet",expect=1,message="同一张图")
        row["image"]="../outside.png"
        save(self.case,d)
        self.reject("试件目录外","form")

    def test_tampering(self):
        d,r=self.complete()
        self.run_cli("check","physical")
        for f in ("candidate.blend","detail.png"):
            path=self.root/f
            before=path.read_bytes()
            # Use another well-formed PNG so the hash, not a corrupt trailer, rejects it.
            path.write_bytes((ROOT/"bench/cases/R03/020.png").read_bytes() if f.endswith(".png") else before+b"changed")
            self.reject("原判读失效")
            path.write_bytes(before)
        d["visual"]["goal"]="改验收目标"
        save(self.case,d)
        self.reject("原判读失效")
        (self.packet/"deep-whole.png").unlink()
        self.reject("评审图片缺失")

    def test_reset_invalidates_old_signoff(self):
        d,r=self.complete("design")
        self.run_cli("add","fastener")
        new=read(self.case)
        self.assertNotEqual(new["visual"]["revision"],d["visual"]["revision"])
        self.assertFalse(new["visual"]["trial"])
        self.assertFalse(new["checks"]["expression"]["status"])
        self.assertIsNone(new["form"]["locks"][0]["actual"])
        self.assertIsNone(new["fits"][0]["hole_min"])
        self.reject("缺 owner")

    def test_good_and_legacy_numeric_guards(self):
        d,r=self.complete("design")
        for stage in ("plan","form","review","digital","physical"):
            self.run_cli("check",stage)
        d["form"]["locks"][0]["actual"]=11
        save(self.case,d)
        self.reject("超差")
        d["form"]["locks"][0]["actual"]=10
        d["fits"][0]["hole_min"]=3.9
        save(self.case,d)
        self.reject("卡死风险","digital")

    def test_pure_diagnosis_has_no_appearance_waiver_to_fill(self):
        self.run_cli("init","diagnose")
        d=read(self.case)
        self.assertNotIn("visual",d)
        for k, r in d["checks"].items():
            r.update(status="na" if k=="export" else "pass", evidence="模拟诊断，未导出")
        save(self.case,d)
        self.run_cli("check","physical")


if __name__=="__main__":
    unittest.main()
