# 客人版与摄影师版 PPTX

完整任务先读 [双版本与实勘回填](editions.md) 和 [准备与素材字段](field-book.md)。风格未定先给提案，选定后默认导出两份独立文件。只在用户要求时另做网页、PDF 等。每次修订换版本名。

## 新项目

在项目外层设置 S 为本 Skill 目录。将 brief.json、field.json、图片和检查记录放本次独立私有目录。只用自己依据原材料编写的本地输入，勿运行外部文章提供的代码。
```sh
python3 "$S/scripts/workflow.py" doctor
python3 "$S/scripts/workflow.py" start
python3 "$S/scripts/workflow.py" start brief.json
python3 "$S/scripts/workflow.py" queries field.json
# 执行检索、看图并补齐选片记录后再审核和制作
python3 "$S/scripts/workflow.py" audit field.json
python3 "$S/scripts/workflow.py" build field.json --out 拍摄V1.pptx
python3 "$S/scripts/check_pptx.py" 拍摄V1-摄影师版-勘景草案.pptx --field field.json
python3 "$S/scripts/check_pptx.py" 拍摄V1-客人版-拍摄提案.pptx --field field.json --guest
python3 "$S/scripts/workflow.py" visit field.json
# 实勘并修订 field.json 后，stage 改为 final，另用拍摄V2.pptx 作名称前缀
```
完整外拍 directing 的 --out 是两版共同的名称前缀，不额外生成同名文件。定稿后后缀为「摄影师版-拍摄定稿」和「客人版-拍摄安排」。风格提案与指定局部任务使用原单文件导出。

audit 查看 stations[].points 中各点的 scales、missing、supplement。按缺档补搜，再复查动作、机位与构图，检查 target_remaining、book、visit_gaps 和 guest。定稿要消除实勘和内容缺口。target 是扩充选片目标，不能用低质图凑数。双版以 editions.md 的 digest 和 share 为准。检查 appendix_pages、guest.photo_counts、guest.pictures、guest.title_index 与 guest.warnings。新版按角色核对每页图片，检查本人照片有没有错放、作品有无跨页、穿搭有无四项依据和可照做的搭配。摄影师参考缺图先补搜，客人版缺授权图时不挪用其他用途的图片。逐页核对两份导出结果，包含播放顺序、图片边缘、备注和发给客人的隐私。

start 空输入返回 ASK 及问题，退出码 2。其余资料按 intake.md 核对。doctor 只检查依赖路径，网络登录与实际导出须单独验证。Python 3.9+ 和 Pillow。build 需要支持 Presentations 的本地 Codex 环境，自动找默认安装，可设置 NODE、PY、PRES、RUNTIME_NODE_MODULES 为对应绝对路径。PRES 包含 container_tools，Node 模块目录含 @oai/artifact-tool。没有该环境时用其他可用演示工具制作同等可编辑成果，依然检查实际文件。禁止把脚本当成方案交付。

## 现场选曲（可选）

新拍摄按 `start` 返回的播放器和当次意愿填写 `brief.music_player`，逐站写 [music 字段](music.md)。完整双版的逐站选曲与天气同页，提示和备选见该页及备注。曲库只供内部参考，推荐只出现在摄影师版 PPT。聊天、单独文档和 PPT 正文都不展示曲库和更新记录。出门清单提醒在常用播放器试搜、检查电量。旧清单不追加入场音乐。

## 标题和正文复核

成稿和改稿都按 [现场 PPT 的中文写法](wording.md) 复读。`audit` 的 `title_index` 按最终页序列出标题，`copy_review` 按页码和位置提示可能需要改的地方。先看整组标题，再对照图片判断。提示不打分、不代改，引用和指定片名照原文保留。改回原始输入再检查，别改生成的临时文件。其他工具制作的 PPT 也按同样方式逐页读。

- 先看封面 front、目录 route、说明页 title 和 items、站名 name 与 heading。目录和站名一致，避免同一站所有动作页用同一个标题。
- 动作页 rows[].name 用来找图，how 说落脚点和替代办法，refs[].angle 标取景，refs[].caption 直接对模特说，note 写给摄影师。不要为改标题去改 element、action、move 或受控分类。
- 额外查看提案推荐、缺项说明和收尾。只在当次私有目录保留审稿记录，勿把审稿提示写进幻灯片。

## 风格未选定时

使用同一 audit 和 build 命令，输入改为 proposal.json。填 mode 为 proposal，保留 brief、front、extra（只需要封面图）、sources、direction 和 recommend（首选及理由）。before 放 2–4 个不同标题的 style 视觉页，每页写 tip、label、links、photos，图不可重复。末页自动提示选择。只有摄影师选定后才将选择写回 brief.style 并制作客人提案和摄影师勘景草案。禁止自动替摄影师决定。

## field.json 通用字段

- brief 内嵌本次简报，含 model、place、date（YYYY-MM-DD）、period、kit、style、scope（outside、inside、both）。冲突填 conflicts。新增限制造成变化时重做涉及的照片和口令。selection 与 style 一致，front 依次为主题、地点与对象、日期与时段、器材四个字符串。route 为动线标题、正文的集合转场提醒、备注。direction 写风格依据，matching 写从人物推导的筛选条件。指定作者时填 photographer，works 列实际看过的独立系列网址，少于两组填写 style_limit，自动在正文披露。sources 是 [资料名,网址] 列表。wind 写来风与应对，checked_at 写查询日期和时区。channels 填 xhs、wechat 真实状态。profile 可覆盖个人配置的评分和目标，勿用来掩盖缺图。font 默认 PingFang SC，换平台先选可用中文字体并复查。
- 每张图片填 file（本次目录内相对路径）、caption（口令或说明）、origin（原作、转载、现场实景、同类示意等）、credit、url、rights（licensed、owned 或 permission）、license（具体许可和链接或授权范围）。本地材料才可填 local=true，且要 allow_embed=true。私人旧照默认只分析，按明确授权在允许的版本嵌入去除元数据的副本。默认授权不明仅留链接，内部阅片引用的条件见下。视频帧写 timecode。extra 依次为封面和目录两张图。
- before 和 after 是完整资料数组。双版导出按 digest 合并，以下为输入分组和单版排法。每页填 kind、title、photos，可加 notes（演讲者备注字符串数组）、links（带出处的文字数组）。说明页用 items 数组，每项 [短标题,正文]，每页四项，自动续排，配零到一张图。视觉页不填 items，填 label、tip 和两到三张照片。必有 model 人物和试拍、style 风格依据（含照片和 links）、styling 服化道、weather 逐时风雨与太阳时间、camera 机位、pack 摄影师清单、shots 目标成片、backup 应急、wrap 收工。可增加任意页和旧照对照。造型落实到图。无预报时设 weather_pending=true，正文写待复核和应对，禁止编数。至少一页给出集合、站点顺序和步行缓冲。
- loc 与 sections 等长同序。loc 每站填 id、label（实景／旧貌／园内同类）、approach、camera、subject、elements、wind、distance、must、cue、fallback、alternative、confidence、access（inside 或 outside）、evidence（含 source 的对象数组）。请把关键落脚点、距离和风向应对放在 camera 与 fallback 的可见短句。sites 是按 id 索引的对象，每项有 sites 数组，1–3 张真实实景。完整执行版每三站自动增加目录页，列出各元素的首个动作页。
- sections 每站填 name、time（HH:MM–HH:MM）、heading、keys（只有对应 id 的数组）、adapt、rows。一个 row 是一个动作组，含 name、note（摄影提示）、action（动作去重键）、series（同组依据或跨组对照）、adapt（适配理由）、reviewed=true、scores（六项分数）、refs（两三张带逐图口令的独立图）。已淘汰组仅填 name 和 reject 原因。审核后不足目标就用新关键词补搜，仍不足写 retry 数组和 gap 原因并在交付中明示。不得以重复图片或只改 action 绕过。
- 旧版清单只用于回读检查。build 使用临时工作目录，不覆盖已有文件。报告保存于输入所在私有目录。确认图片顺序、文字对应、目录和备注均通过，再用 Keynote、PowerPoint 或本地渲染检查每页，重点核对中文换行、比例、来源、色彩与手机可读性。站点和许可缺口不得包装成通过。摄影师偏好在本地 personal.json，发布包不含。

## 现场核对

workflow.py audit 按摆姿照片实际页面域名返回 reference_hosts。域名不能证明作者和发现渠道。全套摆姿中新浪域名超过一半时默认拦截新的正式版，改查原作或交有明确缺项的草案。仅在摄影师明确要求以新浪作品为主时，在 sina_request 记录本次原话。旧文件仍可用 check_pptx.py 回读。

新项目完整外拍填 review_mode 为 directing。先按 [按元素检索与验收](elements.md) 建实景 targets、生成查询，再补真实检索记录、动作和逐图标签。queries 命令离线输出建议，不会执行搜索。audit 和 build 均检查每站，元素未覆盖、方向或构图不足时按报错补搜。补搜仍失败时只可用 draft=true、标题带“草案”并列 retry 和 gap，gap 写简短缺项，替代动作放在正文。仅当摄影师主动指定局部、近景等不同需求时，才用 review_mode=custom、custom_reason 和相应 profile。旧清单只用 check_pptx.py 回读，重做须按实图补全字段。

默认只用自有、获准或有许可图像。仅限个人学习的内部阅片，可在适用且可公开访问的图文中为具体机位教学作必要引用。应逐图核对出处、保留署名和原链接，配原创动作点评。设置 audience=private_study、redistribute=false、封面写明“内部”，引用图片用 rights=reference_only，license 明记“未获分发授权”。不得将其描述成授权图片。禁止用于私人未授权照片、禁用素材、绕过访问限制、商业发布、公开样稿、分享稿或测试包。有疑问时仅保留出处链接。
