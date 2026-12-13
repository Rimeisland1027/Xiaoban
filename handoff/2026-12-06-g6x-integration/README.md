# 六年级下册 v1.3-Codex 本机实装

日期 2026-12-06

## 来源与范围

按 Notion 当日开发日志、阶段 4 终审日志和 Drive 六下定稿实施。六下专用判分按《六下题目编制与文本验收规范 v1.3-Codex》，通用出题和播报沿用 Notion 06 / 05。三科题库与三份知识点原始 JSON 已逐文件验证，与 Drive 下载字节一致。运行副本逐文件 SHA-256 一致。

| 科目 | 定稿题数 | 可选题数 | 知识点 | 可选课时 |
| --- | ---: | ---: | ---: | ---: |
| 语文 | 177 | 177 | 121 | 31 |
| 数学 | 200 | 200 | 74 | 7 |
| 英语 | 169 | 164 | 51 | 5 |
| 合计 | 546 | 541 | 246 | 43 |

英语 EN6X-RC-11-1 至 EN6X-RC-11-5 是定稿标注 excluded 的辨音题，保留原稿，运行时排除。语文 3 个无题课时不显示。六下题号关联知识点 ID 可在出题接口检查。个人知识星图的六下学习证据尚未接入。

## 本机验收

- 家长页 http://127.0.0.1:8088/xiaoban/。Chrome 渲染了六下三个分组。8092 提供选课、确认、出题和文本判分，8000/8003 语音服务及 8095 CosyVoice3 已启动。
- 隔离数据库 HTTP 流程跑过 18 道演示题，对照 36/36。62 条语义答例复演与来源一致，认读卡可生成且播报不泄露字词。必需单位漏答定向追问，补齐记 assisted。17 道古诗的 138 条逐字对照全部通过。
- 从运行中的语音合成配置抽取三科各一题走实际提供方，统一 zh 整句合成，中英混读用混合说话人。三条均返回 24 kHz 单声道 PCM 且开头 120 毫秒静音。SenseVoice 数学完整、英语无英文漏词，语文出现《泊船瓜洲》同音转写“泊船瓜州”；人工试听、实际录音判分与硬件播放待验收。全库语音在需要时合成，尚未生成六下全量预存缓存。
- 定向服务回归 9/9。全量回归 72/73，现有 test_voice_auth 的模拟对象缺少 _speak_review_start；该测试与对应的 knowledgeVoice.py 本轮未改。
- 线上公网部署与真机验收未执行。固件无需随本次题库更新刷写。

## 文件与回退

- 仓库文件 server/grade6_review.py、server/xiaoban_service.py、server/rubric_eval.py、web/xiaoban/index.html、firmware/xiaozhi_tutor/server/tutorFlow.py 和六个 knowledge_base/*_g6x_v13*.json。运行副本 E:/xiaoban-dev/workspace。
- 小智语音服务在 E:/xiaoban-dev/src/xiaozhi-server，修改 core/handle/tutorFlow.py 和 core/providers/tts/cosyvoice3_local.py。差异见同目录 cosyvoice3_local.patch；before 下分别保留修改前三份 tutorFlow.py 和提供方原件。
- 回退时从 before 恢复仓库和运行副本的服务、网页、语音文件，移走新增的六下 JSON 和 grade6_review.py，再重启本地 8092 与小智服务。SQLite 新增的是两个可空追问列，旧服务回退后可继续使用现有库。
- 接口与背诵机器结果在同目录 integration-results.json。原始 Drive 下载、语义复演证据、Chrome DOM、动态 WAV、转写留在 work/20261206-g6x-source/。
