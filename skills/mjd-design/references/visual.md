# 独立评图与动作检查

用于 design、sculpt、resize、motion。先做能判断方向的最小试件。只看一张或多张局部照片、只评图或仅诊断时，按图写局部结论与缺项即可，不能据此签整身通过。这里的通过只限所列姿态与部位。

## 作者怎样准备

在一个独立试验目录内建立检查文件，图片和候选模型都放在同目录或其下。用相对路径。以下以 检查.json 为例。原有尺寸、配合和实物关卡仍有效。

1. **plan**。用 check.py init 创建记录。保留自动生成的 visual.revision。填 visual.owner、goal、regions。例为制作者代号、保留外轮廓且屈膝与坐姿不能看进壳内、`["膝后","髋口"]`。按实际风险列部位，关联关节也要覆盖。用户明确想保留的外露构件在 visual.intents 用部位名为键，写出具体可见件、许可范围和用户原始依据。没有确认时不得自行豁免。
2. **form**。按受检部位逐个填 visual.trial。单侧先测最差工作姿态。每条都需要近图、动作与判读。任一不满足就退回该试件，不扩到全身。示意单行如下，不能复制为实际证据。

```json
{"膝后":{"pose":"左侧 90° 后斜视","image":"trial.png","visibility":"exposed","motion":"clear","target":"missed","evidence":"上壳与中节之间可见银色连杆，退回遮挡设计"}}
```

3. **交图**。visual.model 填本轮实际候选模型文件。visual.poses 里的 neutral、slight、seated、deep、returnPose 对应中立、微屈、坐姿或直角、目标深屈和复位。每项用 frame 写场景、角度、机位、帧号或拼图格号，whole 为整体，detail 为可定位近图，支持 PNG、JPEG、WebP。可复用两张不同的多格图，每个检查点须能独立定位。其他部位可用等效工作姿态并解释。优先补侧后、斜上等容易看穿的机位。用编号或剖面区分正常分件缝、可见内件和通到壳内的开口。
4. 运行 `python3 <技能目录>/scripts/check.py packet 检查.json`。这会先查 form，再生成同级 检查.review 目录。只交该目录及下面的判据给另一人或没有继承作者结论的新会话。不要在图注、帧号或目标中暗示结论。不具备独立复核条件就保留待评，可交试验稿。未通过不妨碍继续测量、定位或另存其他局部方案。

## 评审怎样判

只看 brief.json 和图，先独立写 review.json。保留 packet，填 reviewer，确实独立审阅后才填 independent 为 true。每个姿态逐部位填写以下四项，不能拿一个总分覆盖硬伤。

| 字段 | 记录依据 |
|---|---|
| visibility | 完整遮挡 covered，正常分件缝 seam，可见非预期内件 exposed，能看进壳内 cavity，不确定 unclear。特意展示的构件限 specified，另填 intent，必须与 brief.json 同部位预先确定的 intents 文本完全一致。 |
| motion | 动作画面无异常 clear，夹皮 pinch，硬碰或穿模 collision，回位异常 return_error，证据不够 unknown。运动外观通过不能代替碰撞数值检查。 |
| target | 对照本轮目标写 met、missed 或 unknown。任何未达、缺图、死角或争议都不能填 met。 |
| evidence | 指图、格号和具体可见事实。暗线不足以判腔深，要求补斜向图或剖面。只写“无新增”不回答是否达标。 |

## 汇总与复检

作者在 visual.change 填 better、same、worse、first 或 unknown，在 comparison 写基准版本和对照事实。first 仅限无上版的新设计。退步或不确定须复核，same 也须逐项达标。旧版本的缺陷描述放 comparison，当前画面单独记。检查不合格时把 checks.expression 标 fail 或 pending 并填 next。全项满足才可标 pass，evidence 严格填 `@visual`，引用独立记录。运行 `python3 <技能目录>/scripts/check.py check 检查.json review`。digital 与 physical 会重复核查。

模型、图片、目标或受检范围变化后，另存新文件名并 add 相关事件，重新交图。不要把旧评审目录带到新试验。旧记录缺 visual 时按同法迁移。程序核对文件摘要、覆盖、独立声明、结构化判读和少数明显矛盾，不能验证评审人的真实身份、图像是否来自模型、画面内容或全部自然语言矛盾。出现文字冲突先读图核实，不能为了让脚本通过而删除失败证据。
