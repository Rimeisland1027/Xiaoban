# 小伴英语第一单元复习交接

更新日期 2026 年 11 月 24 日

## 当前进度

已在本地接入人教 PEP 三年级上册 Unit 1《Hello!》，包含 6 课、6 课时、11 个知识模块和 55 道题。家长选课页按学科展示课程，保存英语课后，机器人沿用现有的开机确认和逐模块复习流程。

英语题直接使用题库的口播稿，选项已包含在题干中。选择题支持选项字母和选项内容，开放题按预设的词句要点判定。机器人根据模块掌握度选题，答错后先给提示，再给讲解。题库中的图片和单词卡属于可选提示，本次英语流程以语音完成。

本地 4 项测试通过，覆盖语文回归、英语课程列表、保存与确认、出题、重试、判分及复习结束。家长页脚本通过语法检查，短音频补丁在项目归档的小智源码上通过 `git apply --check`。

**线上已部署（2026-11-24 21:52）**：英语题库已放到 `/opt/banxue/kb/`，8092 服务加载 12 课 / 180 题；ASR 两处 `tutor_answer_mode` 已同时接受 `reading, english`；家长页已更新并能按“语文 / 英语”分组显示。英文识别与播报仍待实机验证。

## 文件和部署位置

| 本地文件 | 线上位置或用途 |
| --- | --- |
| `knowledge_base/english-unit1-modules.md` | 题目来源 |
| `knowledge_base/yingyu_pep_g3s_unit1.json` | `/opt/banxue/kb/yingyu_pep_g3s_unit1.json` |
| `server/xiaoban_service.py` | `/opt/banxue/xiaoban_service.py` |
| `web/xiaoban/index.html` | 家长页服务器 `/home/ecs-user/website/public/xiaoban/index.html` |
| `patches/xiaozhi-reading-asr.patch` | 小智服务源码中的 `core/providers/asr/base.py` |

## 部署步骤

1. 备份线上服务代码和家长页。先上传英语 JSON，再更新 8092 服务代码，执行 `systemctl restart banxue-xiaoban`。查看 `/opt/banxue/xiaoban.log`，确认服务成功加载题库。现有选课和学习记录保留在 `/opt/banxue/xiaoban.db`。
2. 更新家长页。打开家长页，确认有英语第一单元的 6 课，同时能看到原来的语文课程。
3. 同步小智短音频补丁。如果服务器尚未应用旧版，在小智服务目录先执行 `git apply --check`，检查通过后应用新版补丁。如果旧版已应用，将 `core/providers/asr/base.py` 中两处 `tutor_answer_mode` 判断改为同时接受 `reading` 和 `english`。随后重启小智服务。

## 线上部署结果

| 项 | 结果 |
|---|---|
| `/opt/banxue/kb/yingyu_pep_g3s_unit1.json` | 已上传，服务启动日志 `12 lessons, 180 questions` |
| `/opt/banxue/xiaoban_service.py` | 已更新，备份 `xiaoban_service.py.bak.en`；`banxue-xiaoban` active |
| 家长页 | 已上传，备份 `index.html.bak.en`；截图可见“语文·第一单元 / 英语·第一单元” |
| ASR `base.py` | 两处已改为 `in ("reading", "english")`，备份 `base.py.bak.en`；小智服务已重启 |
| 接口自检 | 英语 `select/confirm_prompt/start` 正常；`judge_english`：`C→good`、`Hello→good`、`Goodbye→weak` |
| 语文回归 | 选回语文第 1 课第 1 课时，出题与字卡正常 |

家长页长英文课名已加自动换行，避免溢出。

## 实机验收

1. 在家长页保存英语第 1 课第 1 课时。开启机器人，听到英语课程确认后回答“对”。确认机器人能清楚播报英文题干。
2. 用英文单词或短句回答，检查答对后进入下一题。再测一次答错后的提示、重试和讲解，以及“再说一遍”“下一题”口令。
3. 测一题可用单字母回答的选择题，例如说“C”，确认短录音能够转写并判分。再用完整英文句子检查转写和判分。
4. 切回语文，确认仍能出题并显示生字卡。

本地回归命令

```powershell
python -B -m unittest discover -s server -p test_tutor_handoff.py -v
```
