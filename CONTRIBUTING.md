# 参与开发与内测

仓库公开供试用，暂未授予开源许可。请用脱敏案例反馈问题。已有写入权限的维护者可在单独分支提交改动，通过 Pull Request 说明场景、预期和验证结果。

## 本地检查

使用 Python 3.9 或更高版本、Google Chrome 和独立虚拟环境。在仓库根目录运行以下命令。

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-search.txt
python -B -m unittest discover -s tests
python portrait-shoot-planner/scripts/workflow.py queries examples/elements.json
```

仅改元素检索与选片逻辑时，可先运行 `python -B -m unittest discover -s tests -p test_elements.py`。完整测试会调用本地 Chrome 加载模拟页面，无需账号。实站登录、原页可用性和成片审美需单独说明。

## 如何验收

- 改检索逻辑时，分别测试查到原页、结果为空、登录受限。保留可重现的模拟输入。
- 改选片逻辑时，用同一站姿配不同口令、缺少站点实景或机位过于单一的反例确认审核能拦截。
- 改 PPTX 模板时，在仓库外生成文件，用 Keynote 或 PowerPoint 检查口令、脚位、图片比例、目录与来源。只提交核对结论。
- 更新字段时同步修改对应 references 和示例，行为变化记入 CHANGELOG.md。

提交前检查 `git diff --cached --name-only` 和 `git diff --cached`。新增项目文件若被忽略，请先检查规则。不要整目录强制加入。私有数据的处理见 [安全与隐私](SECURITY.md)。
