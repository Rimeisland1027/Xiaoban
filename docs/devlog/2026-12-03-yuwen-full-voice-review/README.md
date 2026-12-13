# 2026-12-03 语文全册播报文案复审

## 范围

- 全量审阅 407 条保留题目。
- 修改 142 条：第一至三单元 56 条、第四至六单元 46 条、第七至八单元 40 条。
- 所有题目保持口头回答，播报不超过两个小问。
- 较长背景、选项和比较信息移到屏幕文案，播报只保留核心问题。
- 清除“人物线索、情节整理、材料、依据、概括、表达效果、甲/乙”等书面或评测式表达。

## 当前题库

- 结构化题库：`knowledge_base/source/yuwen_g3s/question_bank.json`
- 口语改写覆盖：`knowledge_base/source/yuwen_g3s/voice_copy_overrides.json`
- 运行题库：`knowledge_base/yuwen_g3s_full.json`
- 完整文案清单：`copy-list-01.tsv`
- 分单元审阅记录：`work/yuwen-voice-review/units_1_3.json`、`units_4_6.json`、`units_7_8.json`

## 服务端

`server/xiaoban_service.py` 的 `question_payload` 将 `presentation.screen_text` 作为 `display_text` 下发，并将 `presentation.spoken_text` 作为 `say` 下发。孩子看到背景文字，机器人只播简短问题。现有认读字词继续使用 `/api/card.bin` 图片卡，不需要新增图片资产。

## 语音处理

- 修改前活动缓存中的全册新增语音共 54 个。
- 与文案变化相关的 47 个旧 WAV 已移入 `audio-before/`，并从活动缓存删除。
- 修正 CosyVoice3 开头伪音后，按最终文案生成全部 160 条唯一播报。
- 406 道题使用新参考音和静音前导；`YW3S-V2-C023` 按用户要求保留旧语音。
- manifest 共 632 条；audio 目录共 377 个 WAV。
- 8095、8092 和小智语音 8000/8003 已重启，Provider 缓存命中和逐题文件映射已验证。

## 验证

- 407 条题目均有可播报文案。
- 所有播报不超过两个问号。
- 142 条改写均不存在“甲/乙”、材料标签或评测式提示。
- 全部保留题目的 `response_mode` 为 `audio`。
- 407 道题均有有效 WAV；缺失、文案不匹配、损坏文件和前导静音异常均为 0。
- 服务端回归 71 项通过。

## 回滚

- 修改前题库和草稿：本目录下 `question_bank.json`、`core.tsv`、`supplement.tsv`、`build.py`。
- 修改前运行题库：本目录下 `yuwen_g3s_full.json`。
- 修改前文案清单：本目录下 `copy-list-01.tsv`。
- 删除的旧语音保存在本目录 `audio-before/`，清单见 `removed_audio.json`。
- 回滚时恢复上述文件，并重新生成 `knowledge_base/source/yuwen_g3s/question_bank.json` 与 `knowledge_base/yuwen_g3s_full.json`。
