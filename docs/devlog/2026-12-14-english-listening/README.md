# 六下英语听力题屏显 · 2026-12-14

## 背景

六下英语 164 道可用题中有 4 道“听句子”听力题。此前补英语屏显时把 90 道原空屏显题统一设成完整题干，导致这 4 道题把要听的英文句子也显示在屏幕上。按确认改为只保留中文问题。

## 改动

- `knowledge_base/yingyu_g6x_v13.json` 中 4 道听力题的 `presentation.screen_text` 去掉“听句子：”和引号内的英文句子，只保留中文问题：
  - `EN6X-U1-03-5`：谁的尺子更长？用中文说。
  - `EN6X-U1-06-5`：哪个动物更小？用中文说。
  - `EN6X-U2-06-3`：他什么时候看的球赛？用中文说。
  - `EN6X-U2-06-4`：他们什么时候去看望了祖父母？用中文说。
- `presentation.spoken_text` 未改，播报仍先读英文句子再提问；语音缓存、判分规则未改。
- `server/test_g6x_math_screen.py`：新增 1 项回归，断言这 4 道题屏显只有中文问题、不含英文句子，且播报仍含英文句子。屏显测试共 6 项。
- 原始副本在 `docs/devlog/2026-12-14-english-listening/before/`，更新脚本为同目录 `update_screen_text.py`。

## 验证

- 本机回归：168 项全部通过，日志见同目录 `suite.log`。
- 运行副本：已同步到 `E:/xiaoban-dev/workspace/knowledge_base/yingyu_g6x_v13.json`，逐题核对 4 道听力题屏显只有中文问题、播报仍含英文句子；六下英语 164 道均无空屏显或“请听题。”。
- 本机生效：只重启本机 8092，`/api/health` 正常；未改动当前选课、学习库和学生记录。
- 未做：公网部署、刷机、真机圆屏复测。

## 回退

1. 用 `before/yingyu_g6x_v13.json` 覆盖工作区同名文件。
2. 用 `before/runtime-yingyu_g6x_v13.json` 覆盖 `E:/xiaoban-dev/workspace/knowledge_base/yingyu_g6x_v13.json`。
3. 重启本机 8092。未改数据库、语音缓存和其他服务。
