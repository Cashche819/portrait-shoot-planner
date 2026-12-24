# Portrait Shoot Planner · 人像摄影策划

**v0.5.1 · 公开试用，暂未授予开源许可**　[下载 v0.5.1 项目 ZIP](https://github.com/Cashche819/portrait-shoot-planner/archive/refs/tags/v0.5.1.zip) · [提交反馈](https://github.com/Cashche819/portrait-shoot-planner/issues/new?template=feedback.md) · [版本记录](CHANGELOG.md)

这套 Skill 帮摄影师做外拍策划。它先查场地，再按长椅、台阶、栏杆等现场元素找摆姿参考。实景照片、动作示范和机位提示放在同一页，整份 PPTX 可以离线查看和编辑。

## v0.5.1 的现场用语

以拍台阶坐姿为例，摄影师翻到这一页，就能把图下的话直接念给模特听。

| 页面位置 | 示例 |
| --- | --- |
| 标题 | 台阶侧坐 |
| 第一张图下 | 侧着坐，把一只脚放到下一级。 |
| 第二张图下 | 手撑在身旁，回头看我。 |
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

**从旧版升级**　先把技能目录里的 `assets/personal.json`（如有）备份到目录外，再运行上面的安装命令。安装后检查 `.codebuddy/skills/portrait-shoot-planner/VERSION`，本版应显示 `0.5.1`。恢复个人配置后，新建对话试用。需要固定使用此版本时，请按下文用 ZIP 安装。

### 试用口令

> 请使用 portrait-shoot-planner 为我策划一场人像外拍。先询问缺少的必要信息，再分析人物和服化道。勘景后按现场元素找不同姿势、机位和构图的参考图。先说明当前环境能否检索图片和生成 PPTX。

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

助手先核对拍摄对象、具体地点、当地日期和时段。可补充风格、服装、器材和 3–5 张本人满意的旧照，没有旧照也能开始。使用本人的授权资料，勿把真实照片或简报提交到本仓库。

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
- **站内检索**　[小红书与微信公众号](portrait-shoot-planner/references/social-search.md) 需要网络及本人可用的登录状态。仅在平台官方窗口登录。站点受限时应说明缺口。气象预报另需联网，已生成的 PPTX 不会自动更新。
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
