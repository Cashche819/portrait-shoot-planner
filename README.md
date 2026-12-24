# Portrait Shoot Planner · 人像摄影策划

**v0.7.3 · 公开试用，暂未授予开源许可**　[下载 v0.7.3 项目 ZIP](https://github.com/Cashche819/portrait-shoot-planner/archive/refs/tags/v0.7.3.zip) · [提交反馈](https://github.com/Cashche819/portrait-shoot-planner/issues/new?template=feedback.md) · [版本记录](CHANGELOG.md)

## v0.7.3 客人版用自己的往期作品

完整策划包含两份离线可编辑的 PPTX。客人可以先看看这次想拍的画面，摄影师带着另一份去勘景。

- 客人版通常用 7 页、16 张图。先从摄影师指定且获准向新客人展示的作品中，挑出最贴近本次风格的照片。开场写想为她拍下的瞬间，场景页写她可以怎样自在地参与，末页集中放时间、地点、路线和天气备选。作品少就缩短提案，没有合适的作品时先出摄影师版，不自动用网图补位。
- 摄影师版第 1 页看路线，第 2 页开始看参考。长椅、台阶、栏杆分别找远景、全景、中景、近景和特写。用不同姿势、角度和构图示范同一点怎么拍。按 150 张以上选片，至少保留 100 张独立人像。实景、空镜和裁切重复不算。常规三站将准备资料合并到最后四页，详细依据留在备注。
- 线上勘景后先出提案和勘景草案。走过现场后，把照片、视频或笔记发给助手，它会按实测的光线、风向、退距和步行时间改图、改路线，核对完再出两份定稿。
- 现场选曲默认参考汽水音乐上高源创建的公开歌单。安装包带有文字索引，不含音频、歌词或账号信息。助手按人物偏好、风向天气、地点、动作和风格选曲，只在摄影师版显示推荐。可指定其他播放器或关闭音乐。每 15 天到期后，在下次选曲时核对，无法访问时保留上次结果。详见[选曲说明](portrait-shoot-planner/references/music.md)。

[双版使用说明](portrait-shoot-planner/references/editions.md) · [按点位找图](portrait-shoot-planner/references/elements.md) · [准备与选片](portrait-shoot-planner/references/field-book.md)

## 现场用语

以拍台阶坐姿为例，摄影师翻到这一页，就能把图下的话直接念给模特听。

| 页面位置 | 示例 |
| --- | --- |
| 标题 | 台阶侧坐 |
| 第一张图下 | 侧坐，一脚放下一级 |
| 第二张图下 | 手撑身旁，回头看我 |
| 摄影师提示 | 站在台阶斜下方，镜头与模特的眼睛齐平。竖拍全身，脚下留一级台阶。 |

导出前，助手会按页序通读标题，对照参考图检查口令。内置检查会提示同一场景下的重名标题、模糊的动作描述，以及写进模特口令的相机操作。助手结合画面判断哪些地方需要改，保留原话、拍摄参数和安全提醒。

已安装 `humanizer` 时，助手会用它复核文案。没有安装也可以直接使用随包提供的[中文写作指南](portrait-shoot-planner/references/wording.md)。

## 快速安装

### WorkBuddy 项目安装

先安装 [Node.js](https://nodejs.org/zh-cn/download)（22.20.0 或更高版本，含 npm 和 npx）和 [Git](https://git-scm.com/downloads)。在 WorkBuddy 将要打开的**拍摄项目文件夹**里打开终端，运行下面一行。首次运行需要联网，已有同名技能时请先备份个人配置。

```sh
npx -y skills@1.12.2 add Cashche819/portrait-shoot-planner --skill portrait-shoot-planner -a codebuddy --copy -y
```

这里用 npm 的 `npx` 运行 [Vercel Skills CLI](https://github.com/vercel-labs/skills)，从本仓库复制 Skill。无需单独安装同名 npm 包。命令只作用于当前项目，两个 `-y` 分别确认运行工具和安装技能。

1. 看到 `Installed 1 skill` 后，确认项目中有 `.codebuddy/skills/portrait-shoot-planner/SKILL.md`。
2. 在 WorkBuddy 中打开同一个项目，新建对话，发送下方试用口令。
3. 若没有识别，先核对打开的目录和技能启用状态。这个 CLI 版本使用 `-a codebuddy`，不识别 `-a workbuddy`。参见 [WorkBuddy 项目配置](https://wb.tencentbuddy.com/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Project)。

### 更新已安装的 Skill

1. 打开原来的拍摄项目。先把 `.codebuddy/skills/portrait-shoot-planner/` 里的 `assets/personal.json`、`assets/music/` 和自己另加的文件（如有）备份到技能目录外。重新安装可能清空旧目录。
2. 用 npx 安装的用户，在**原项目根目录**重跑上面的安装命令，获取 GitHub 主分支最新版。其他客户端沿用上次的 `-a` 参数及安装范围。手动安装的用户下载本页顶部 ZIP，按下文替换内层技能文件夹。
3. 恢复自己的配置和私人曲库。保留新版的 `assets/gaoyuan.md`，不要用旧版整个 assets 目录覆盖它。没有个人配置时跳过恢复。
4. 检查 `.codebuddy/skills/portrait-shoot-planner/VERSION`，本版为 `0.7.3`。打开新对话试用。只需检查曲库时，在项目根目录执行 `python3 .codebuddy/skills/portrait-shoot-planner/scripts/music_library.py --status`，`bundled` 表示使用内置索引，`local` 表示使用本地核对结果。

### 试用口令

> 请使用 portrait-shoot-planner 为我策划一场人像外拍。先询问缺少的必要信息，再分析人物和服化道。按每个点从远景到特写找不同姿势、机位和构图的参考图，先出客人提案和摄影师勘景草案。先说明当前环境能否检索图片和生成 PPTX。

### ZIP 安装

不能直接从 GitHub 安装时，可让朋友发送本项目的 ZIP 文件。解压后找到内含 `SKILL.md`、`references/`、`scripts/` 和 `assets/` 的 `portrait-shoot-planner` 文件夹。GitHub 下载的最外层目录还包含 README 和测试，不能直接当作单个技能包。

- **不使用终端**　将内层文件夹完整复制到项目的 `.codebuddy/skills/`。也可将内层技能文件夹单独压缩为 ZIP，在 WorkBuddy 的「技能 → 添加技能 → 上传技能」中尝试导入，随后检查「已安装」。参见 [WorkBuddy 上传技能说明](https://www.codebuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Skills-Market)。
- **使用本地文件安装**　先把内层文件夹放到拍摄项目根目录，在该目录运行下面一行。首次运行 npx 仍可能需要联网获取工具。

```sh
npx -y skills@1.12.2 add ./portrait-shoot-planner -a codebuddy --copy -y
```

### 其他 Agent

把上面命令中的 `-a codebuddy` 替换为对应参数。下表列出 CLI 1.12.2 接受的名称，安装路径由工具选择。

| 客户端 | 安装参数 |
| --- | --- |
| WorkBuddy 项目 / CodeBuddy | `-a codebuddy` |
| Trae 国内版 | `-a trae-cn` |
| Qoder 国内版 | `-a qoder-cn` |
| 通义灵码 | `-a lingma` |
| Qwen Code | `-a qwen-code` |
| Kimi Code CLI | `-a kimi-code-cli` |
| Codex | `-a codex` |
| Claude Code | `-a claude-code` |

**验证范围**　已在 macOS 隔离目录用 `-a codebuddy` 验证 GitHub 和本地安装、文件完整性及离线检索词示例。WorkBuddy 界面导入和各客户端完整拍摄流程尚未逐一验证。安装 Skill 不会自动配置浏览器登录、Python 库或演示文稿运行环境。

## 第一次拍摄

助手先核对拍摄对象、具体地点、当地日期和时段。可补充风格、服装、器材和 3–5 张本人满意的旧照，没有旧照也能开始。客人的旧照默认只用于了解偏好。制作客人版时，请另行指定可展示的往期作品或本地作品集目录。勿把真实照片或简报提交到本仓库。

> 周日下午 15:30–17:30 拍一位经验较少的女生，地点是我接下来提供的公园。喜欢自然回眸，单套衣服，只拍室外。请先检查还缺什么资料。

| 阶段 | 现场要解决的问题 |
| --- | --- |
| 人物和造型 | 本人偏好是什么？服装适合哪些动作？ |
| 实景和天气 | 哪些设施能安全使用？风向、光线和步行时间如何影响顺序？ |
| 按元素找图 | 长椅能否示范侧坐、撑手和起身？台阶能否分别俯拍和仰拍？ |
| 现场 PPTX | 同页对照实景与动作，给出引导口令、退距、构图、备选和出门清单。 |

[首轮问询](portrait-shoot-planner/references/intake.md) · [人物与造型](portrait-shoot-planner/references/person-styling.md) · [机位档案](portrait-shoot-planner/references/scouting.md) · [按元素选片](portrait-shoot-planner/references/elements.md) · [选片验收](portrait-shoot-planner/references/selection.md)

## 依赖和功能边界

- **基础检查**　Python 3.9+。需要图像校验时安装 Pillow，站内检索还需 Google Chrome 和 Playwright。以下命令在解压或克隆后的仓库根目录执行，建议使用独立虚拟环境。Windows 可按环境将 `python3` 换成 `py`。
- **站内检索**　[小红书与微信公众号](portrait-shoot-planner/references/social-search.md) 中，自动检索仅限微信公众号文章。小红书只用站外索引及手动提供的资料，禁止模拟真人操作。站点受限时应说明缺口。气象预报另需联网，已生成的 PPTX 不会自动更新。
- **导出 PPTX**　默认模板依赖 Codex 演示环境中的 `@oai/artifact-tool` 和 `container_tools`，本仓库不附带该运行时。其他 Agent 可使用自身可用的 PPTX 工具，具体效果需实测。参见 [制作与验收](portrait-shoot-planner/references/powerpoint.md)。

```sh
python3 -m pip install -r requirements.txt -r requirements-search.txt
python3 portrait-shoot-planner/scripts/workflow.py doctor
```

## 离线验证与反馈

在仓库根目录使用 Python 标准库运行下方命令，不会访问社交平台或上传图片。

```sh
python3 portrait-shoot-planner/scripts/workflow.py queries examples/elements.json
```

[虚构广场样例](examples/elements.json) 应输出长椅、宽台阶两组检索词，并排除临时围栏。生成检索词不代表已经搜到图片。个人设备偏好可按 [输入说明](portrait-shoot-planner/assets/input.md) 在本机设置。

欢迎反馈客户端、系统版本、安装方式、预期与实际结果。Issue 内容公开，请使用虚构示例。不要上传模特照片、精确行程、带个人信息的 PPT、登录资料或私人链接。详见 [安全与隐私](SECURITY.md) 和 [测试指南](CONTRIBUTING.md)。

## 许可状态

仓库公开供试用和反馈，暂未授予开源许可。请分享本仓库链接。第三方作品、平台内容和本地运行时不随项目分发。
