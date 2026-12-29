# MJD 素体设计

先选要保留的设计，再做一个局部试件。这里保留四份不同用途的数字模型，均未批准整身生产。[模型恢复与来源](models/README.md) · [技能](skills/mjd-design/SKILL.md) · [真实返工题](bench/README.md) · [历史边界](archive/README.md)

| 本轮要做什么 | 起点 | 状态和对照 |
|---|---|---|
| 保护轻量版原造型、原肘原膝 | B618 | 场景 02 完整装配，按形态键生效后核对。[同高正侧图](design/B618.png) |
| 研究轻量版髋、内件或动作 | H5 | 数字试验版，膝后与髋口仍需处理。H6 暂停。[试验报告](design/H5.html) · [外观复核](knowledge/H5.md) |
| 研究圆弧双肘 | D13E | 独立设计分支，不能照搬膝关节角度。[整身](design/D13E-assembly.png) · [肘部](design/D13E.png) |
| 修改另一套 500 mm 工程 | MJD500-R7 | 单侧试打前数字样机。R8 保留在历史试验区。[四视](design/MJD500-R7.png) · [屈膝](design/MJD500-R7-knee.png) · [试装记录](design/MJD500-R7.md) |

## 下次从哪里开始

在本机用 Codex 打开此文件夹。说明用哪份底稿、改哪里、要保留什么。AI 负责验证文件、另存试件和检查，无需每次重述旧错。比如可以说「从 H5 另存，只研究左膝。保留腿部轮廓和已有动作，屈膝时不露内部连杆。先交同角度对照，暂不镜像。」该例不代表工程已重启。

本机 models 下有基准原件。远端 [baseline-v1 附件](https://github.com/awarenessMiao/MJD/releases/tag/baseline-v1) 单独保存模型，普通 git clone 只下载文档、评测及脚本。用 Python 3.9+ 从项目根目录运行。

```sh
python3 tools/models.py fetch H5
python3 tools/models.py verify H5
python3 tools/start.py H5 knee-01 motion sculpt --owner modeler-01 --goal '保持腿形，屈膝遮住内部连杆' --region 左膝后
```

最后一行只在确定要做试件时运行。会创建 experiments/knee-01，含模型副本和未填写完的检查表，拒绝覆盖同名试验。对照图与独立复核见 [操作说明](skills/mjd-design/references/visual.md)。

## 验收与回退

- [H5 旧错复核](knowledge/H5.md) 区分与上版比较和本次达标。先测最差姿态，再做五个检查点和受影响部位的独立评图。没有图或判读存疑就暂停放行。
- 从根目录运行 `python3 -B -m unittest discover -s tests -v`。测试验证检查逻辑，不给任何模型颁发生产许可。
- 模型以 [清单](models/manifest.json) 的 SHA-256 为准。试验不改变基准。新基准用新标签，不替换旧附件。技能修改前的版本可以在 Git 标签 skill-before-visual 查看，旧验收逻辑仅供复盘。
- 七题基于真实用户纠错，未做独立行业认证。仅在比较人或 AI 的表现时按 [盲测说明](bench/README.md) 发题。日常改模先跑受影响的检查。
