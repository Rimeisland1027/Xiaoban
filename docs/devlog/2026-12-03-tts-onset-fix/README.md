# 2026-12-03 CosyVoice3 开头伪音修复

## 现象

旧缓存语音开头常出现“yii、yuu”等短促错误声音，随后才进入正文。

## 诊断

- 旧参考音为完整的 `reset_1.wav`，但提示词与其内容不完全一致。
- 旧提示词较长，合成短句时会先产生一个孤立语音片段和停顿。
- 对照测试生成了原参考、精确提示词、官方参考和不同参考长度的小样。
- 使用同一音色前 2.1 秒干净参考句“回答正确，你真棒。”后，开头变成稳定静音，正文起始连续。

## 修复

- 新参考音：`E:\CosyVoice3\CosyVoice3\xiaoban_ref_clean.wav`
- 提示词：`回答正确，你真棒。`
- 中文和英文响应均增加 120 ms 数字静音前导。
- 服务文件：`E:\CosyVoice3\CosyVoice3\xiaoban_tts_v2.py`
- 修改前备份：本目录 `xiaoban_tts_v2.py.before`

## 验证

- 短句、带引号诗句、较长比较题三组小样均完整转写，正文前无孤立伪音。
- 全册 407 题：缺失 0、文案哈希不匹配 0、损坏 WAV 0；除指定保留的 C023 外，新语音前导静音异常 0。
- `YW3S-V2-C023` 按用户要求保留原语音，是唯一未使用新参考音的全册条目。
- 其余 406 条使用新参考音和静音前导。

## 产物

- 最终 manifest：`E:\CosyVoice3\CosyVoice3\xiaoban_question_audio_v1\manifest.json`
- 人工检查页：`E:\CosyVoice3\CosyVoice3\xiaoban_question_audio_v1\review.html`
- 音频目录：`E:\CosyVoice3\CosyVoice3\xiaoban_question_audio_v1\audio\`
- 索引：`E:\CosyVoice3\CosyVoice3\xiaoban_question_audio_v1\review_index.tsv`
- manifest 条目：632（原 225 + 全册 407；C023 按题号替换为保留语音，不重复计数）
- 全册唯一 WAV：160；audio 目录总计 377 个 WAV。

## 回滚

恢复 `xiaoban_tts_v2.py.before`、`reset_1.wav.before` 和 `manifest.after.json` 之前的原 manifest，然后重启 8095 和小智语音服务。旧生成语音保存在本目录 `old-generated/`。
