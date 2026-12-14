# 六下数学屏显修复 · 2026-12-14

## 现象与原因

实测六年级下册数学题时，有大量题目圆屏只显示“请听题。”。

- 题库 `knowledge_base/shuxue_g6x_v13.json` 共 200 道可用数学题，其中 96 道的 `presentation.screen_text` 写的是 `N/A：纯听题，题面全部在播报文本中`。
- `server/grade6_review.py` 的 `learner_text` 把 `N/A` 开头的字段清成空串。
- `server/xiaoban_service.py` 的 `question_payload` 对六下空 `screen_text` 回退成固定文案“请听题。”，于是这 96 题不显示题面。

## 改动

- `knowledge_base/shuxue_g6x_v13.json`：为这 96 道题补上完整 `presentation.screen_text`，按屏显习惯使用阿拉伯数字和数学符号（如 `127℃`、`-183℃`、`+5克`、`40%`），其余题干、播报文本、参考答案、判分规则未改。另有 104 道原本已有屏显文本，保持不动。
- `server/xiaoban_service.py`：六下题目若 `screen_text` 缺失，回退显示题干 `stem`，不再落成“请听题。”；随后按同日英语屏显交接扩展到六下英语题。
- `server/test_g6x_math_screen.py`：新增 3 项回归：全部 200 道题有有效屏显、全部出题回包不是“请听题。”、缺失屏显时回退到题干。
- 只改了屏显字段，`spoken_text` 未变，原有题目语音缓存继续有效，不需要重建音频。
- 工作区原始副本在 `docs/devlog/2026-12-14-math-screen/before/`，更新脚本为同目录 `update_screen_text.py`。

## 验证

- 本机回归：2026-12-14 用 `E:/xiaoban-dev/venvs/banxue/Scripts/python.exe -B -m unittest discover -s server -v`，165 项全部通过，日志见同目录 `suite.log`。
- 运行副本：已把题库和服务同步到 `E:/xiaoban-dev/workspace/knowledge_base/shuxue_g6x_v13.json`、`E:/xiaoban-dev/workspace/server/xiaoban_service.py`，并用运行副本逐题检查 200 道题，空屏显和“请听题。”均为 0。
- 本机生效：2026-12-14 20:41 只重启了本机 8092，`/api/health` 正常；未改动当前选课、学习库和学生记录。
- 未做：公网部署、刷机、真机圆屏逐题复测。

## 回退

1. 用 `before/shuxue_g6x_v13.json`、`before/xiaoban_service.py` 覆盖工作区同名文件。
2. 用 `before/runtime-shuxue_g6x_v13.json`、`before/runtime-xiaoban_service.py` 覆盖 `E:/xiaoban-dev/workspace/` 对应文件。
3. 重启本机 8092。未改数据库、语音缓存和其他服务，无需回滚音频。
