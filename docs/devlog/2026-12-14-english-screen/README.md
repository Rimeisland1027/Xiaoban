# 六下英语屏显修复 · 2026-12-14

## 现象与原因

在修复六下数学屏显后复核英语：六下英语 164 道可用题中有 90 道的 `presentation.screen_text` 为 `N/A：纯听题，屏幕不显示文字`，服务端回退成固定文案“请听题。”，这些题只显示“请听题。”而不显示题干。

## 改动

- `knowledge_base/yingyu_g6x_v13.json`：把这 90 道题的 `presentation.screen_text` 设为完整题干，内容与该题的 `presentation.spoken_text`、`material` 一致；其余 74 道原有屏显（单词、选项、阅读材料等）保持不变。
- `server/xiaoban_service.py`：六下题目（数学、英语等）缺少 `screen_text` 时统一回退显示题干 `stem`，只有题干也缺失时才用“请听题。”。
- `server/test_g6x_math_screen.py`：补充英语题库 164 道屏显、出题回包显示题干和缺失屏显回退断言；测试总数 5 项。
- `spoken_text`、参考答案、判分规则未改，原有语音缓存继续有效。
- 原始副本在 `docs/devlog/2026-12-14-english-screen/before/`，更新脚本为同目录 `update_screen_text.py`。

## 验证

- 本机回归：2026-12-14 用 `E:/xiaoban-dev/venvs/banxue/Scripts/python.exe -B -m unittest discover -s server -v`，167 项全部通过，日志见同目录 `suite.log`。
- 运行副本：已同步到 `E:/xiaoban-dev/workspace/knowledge_base/yingyu_g6x_v13.json`、`E:/xiaoban-dev/workspace/server/xiaoban_service.py`，逐题检查六下数学 200 道、英语 164 道，空屏显和“请听题。”均为 0。
- 本机生效：只重启本机 8092，`/api/health` 正常；未改动当前选课、学习库和学生记录。
- 未做：公网部署、刷机、真机圆屏逐题复测。

## 回退

1. 用 `before/yingyu_g6x_v13.json`、`before/xiaoban_service.py` 覆盖工作区同名文件。
2. 用 `before/runtime-yingyu_g6x_v13.json`、`before/runtime-xiaoban_service.py` 覆盖 `E:/xiaoban-dev/workspace/` 对应文件。
3. 重启本机 8092。未改数据库、语音缓存和其他服务，无需回滚音频。
