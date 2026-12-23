# Portrait Shoot Planner · 人像摄影策划

**v0.5.0 · 私有内测**　[版本记录](CHANGELOG.md) · [贡献指南](CONTRIBUTING.md) · [安全与隐私](SECURITY.md)

按拍摄现场可用的元素，帮摄影师把“这张照片很好看”变成“模特怎么动、相机放在哪、画面怎么取”。每组动作都能对照一张实景、一组参考和一句中文口令。

给摄影师试用的中文 Codex Skill。助手负责理解照片、核对来源、选片与撰写方案。脚本负责排版、部分校验和可选的网页检索。逐时天气可用 forecast.py 单独查询，人物分析和视觉判断由助手完成。

## 快速体验

在有仓库访问权限的电脑上运行以下命令。离线示例只需 Python 3.9+，不会登录平台、发起检索或上传照片。

```sh
git clone https://github.com/Cashche819/portrait-shoot-planner.git
cd portrait-shoot-planner
python3 portrait-shoot-planner/scripts/workflow.py queries examples/elements.json
```

[虚构广场样例](examples/elements.json) 会生成两组候选词，例如“长椅 侧坐 手撑凳面 斜前平拍 对角线”。潮湿的台阶有备选，临时围栏已排除。实际拍摄时先核查现场可用性，再由助手搜图、选片和编排。

## 第一次对话

新建完整策划时，助手先核对拍谁、在哪里、当地哪天和什么时段拍。未给的关键资料先问清楚。建议提供 3–5 张模特本人喜欢的旧照，附最喜欢的一张和原因，没有照片也能启动。逐时风向与阵风优先。摄影师版提供分项器材核对，按相机或手机调整，提供可编辑、离线查看的 PowerPoint 清单。

[首轮提问与开工条件](portrait-shoot-planner/references/intake.md) 说明如何处理缺失与冲突。intake.py 只检查字段格式，地点、时间和原始资料仍需助手核对。排版工具可单独运行，演示数据不会被当作实际简报。

## 交付格式

默认交付单个可编辑 .pptx，包含场地、动线、造型、组图、逐图口令和摄影师出门清单。图片嵌入文件，来源放在对应页的备注。需要独立模特版时只使用核准的共享资料。测试包不含私人配置或本次拍摄资料。

## 用自己的案例

将内层 portrait-shoot-planner 文件夹复制到 Codex 的技能目录，默认是 ~/.codex/skills/。若有同名技能，先独立备份，避免覆盖私人配置。也可在独立项目里让 Codex 直接读取 portrait-shoot-planner/SKILL.md。示例请求如下。

> 用 $portrait-shoot-planner 策划一场人像外拍。周日下午，地点是我提供的公园。模特喜欢旧照里的回头表情，想拍安静的生活感，全程一套衣服，只拍室外。请先分析人物和服化道，结合机位与光线找能照着做的组照。

[输入约定](portrait-shoot-planner/assets/input.md) · [人物与造型](portrait-shoot-planner/references/person-styling.md) · [机位档案](portrait-shoot-planner/references/scouting.md)

## 依赖与限制

- 带图的离线方案、风格提案和摆姿册需要 Pillow。建议在虚拟环境运行 python3 -m pip install -r requirements.txt。图片和 JSON 在测试包外的私人工作目录准备。只处理已核实、允许使用的素材。
- [可选站内搜索](portrait-shoot-planner/references/social-search.md) 需要本机 Google Chrome 和 Playwright 1.51+。安装可选依赖后执行 python3 tests/test_search.py 测试本地模拟页面，无需登录。已在一台已登录的 Mac 上实测两站的关键词检索、原页打开和多图加载。其他设备请用自己的账号复测。不可用时保留来源缺口，继续获准的公开检索。视频取帧的 frame.swift 只适用于 macOS，可改用已有 ffmpeg。
- 使用支持本地 PPTX 的演示文稿工具。随附可选的 field.mjs 模板依赖含 @oai/artifact-tool 和 container_tools 的 Codex 演示环境，未捆绑运行时。详见 [PowerPoint 制作与验收](portrait-shoot-planner/references/powerpoint.md)。检查工具 check_pptx.py 仅需 Python 标准库。检索和预报依赖网络，已导出的文件不会自动更新。
- 本仓库目前仅供受邀内测，尚未授予开源许可。请勿公开发布或转发。站内检索的上游项目见上述操作说明，未附带第三方仓库、摄影作品、实际账号或登录凭据。

## 试用时请检查

先只给时间地点，检查是否主动询问拍摄对象并暂停。再补充模特情况与已定风格，检查是否直接推进。检查是否把假设写成事实、能否找到机位、单套服装能否完成动作、模特版是否仅含可分享信息。反馈时请附系统、版本、输入条件、预期与实际差异。请勿上传真实人物资料、定位、缓存或私人链接。

## 按实景指导摆姿

[逐元素检索与验收](portrait-shoot-planner/references/elements.md) 从实景支点和线条生成检索词，区分拍摄方向和机位高度。默认完整外拍逐站核对姿态、构图和支点变化。动作页并排展示实景、示范、口令及摄影师拍法。程序检查标注，画面适配需要逐图复核。0.4 版清单重做前按新字段补标，原 PPT 保留。

## 站内搜索

修复微信正文加载后图片地址变化造成的大图漏计。小红书侧栏收起时，登录框消失后用原查询确认结果。

运行 [站内搜索](portrait-shoot-planner/references/social-search.md) 中的带词登录命令，扫码后会在同一次会话检查公开原页。程序分别记录搜索卡片、独立链接、已打开正文、已加载多图的页数。使用者仍须实际审图。新正式版默认拦截新浪来源占多数的摆姿方案。机器未登录时无法验证真实命中，其他用户仍需用自己的账号核对。分发包仅含脚本、文档和模拟测试。

## 试用流程

[现场版字段和命令](portrait-shoot-planner/references/powerpoint.md) · [选片判断及权重](portrait-shoot-planner/references/selection.md)。请在独立项目让 Codex 按 Skill 完成问询和制作，无需摄影师自己写 JSON。在本机安装的 Skill 目录内复制 assets/profile.example.json 为 assets/personal.json 可填写偏好和常用器材，切勿提交该私有文件。助手仅在用户授权时记录匿名反馈。

先用空白简报验证 ASK，再用无风格简报验证 PROPOSE，选定后检查完整 PPT。运行 python3 -B -m unittest discover -s tests 执行测试（包含可选 Chrome 测试）。真实站内权限与模拟测试分开报告。安装目录只需内层同名文件夹。版本写在 VERSION，发布包不包含商业图库、个人影像、平台会话、真实测试输出和私有配置。

0.4.1 新增 360 搜索线索与逐帧景别检查。公共网页、公众号具名转载、微信原文分别记录。授权范围见制作约定，内部阅片稿不得随 Skill 分发。
