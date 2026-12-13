# T10 / T05 中断交接｜2026-12-02

**接手状态：T10 已实现并通过数值测试。T05 服务端和模拟课时通过，独立复核发现设备鉴权阻塞。保持 XIAOBAN_KG_BINDINGS 未设置，暂勿启用真机桥接。**

## 已落盘

- 桌面项目 server/knowledge_mastery.py 实现 mastery_v1 定点评分、证据次数及等级。server/knowledge_review.py、knowledge_schema_v3.sql、knowledge_identity.py、knowledge_store.py 实现设备端 question / answer 接口、正式会话游标、重试收据、答题历史、知识事件及状态更新。server/xiaoban_service.py 提取共用判分入口并接入设备字卡。
- voice/knowledgeVoice.py 和 tutorFlow.py 接入可选语音桥。E:/xiaoban-dev/workspace 已同步后端及试点目录；E:/xiaoban-dev/src/xiaozhi-server/core/handle/ 已同步桥接并针对实际 tutorFlow.py 单独加钩子。不同版本的 tutorFlow.py 不可互相覆盖。
- 调试和旧复习默认继续原入口。正式启用开关为 XIAOBAN_KG_BINDINGS，本轮未配置或重启服务。正式库未迁移，未部署公网或刷机。现场库 SHA-256 为 71e32713f70c181ade44af7d903b55b92b90649f44d20a89abeb122c7d88fc28，与开工前一致。

## 验证

- 桌面使用 E:/xiaoban-dev/venvs/banxue/Scripts/python.exe -B -m unittest discover -s server -p 'test_*py' -v，完整回归当时 27 项通过。随后增加完整课时用例，单独运行 test_knowledge_review.py 共 7 项通过。最终版桌面全套及 E 盘全套仍需重跑。
- 独立复核在临时 SQLite 完成一课 20 道有效答题，每次重复投递，得到 20 条答题、23 条知识证据，外键检查通过。已验证空回答、跳题、取消、无映射、重复并发、故障回滚、响应丢失后重试、模拟重连、首题字卡与“我选C”。真机未验。

## 接手的第一件事

小智 core/api/ota_handler.py 的 OTA 签发路径使用请求提供的设备标识。当前 knowledgeVoice.device_token() 验证 WS 签名并匹配绑定文件中的设备标识后会取出长期 8096 设备凭据，该签名不能独立证明持有已授权实体设备。独立审查将其列为启用阻塞，先修此处，再做真机联调。

引入由操作员独立发放的设备持有证明或受保护本地代理，以真实连接身份限制桥接。检查小智现有请求头日志，确保凭据不落日志，并保护传输。补充“仅有 OTA 凭据被拒、错误设备被拒、合法独立证明成功”三类测试。复核设备字卡投影仅含公开题卡且满足现场局域网隐私要求。完成后重新进行独立审查，再运行桌面与运行工作区的完整测试。

## 回滚

开工备份在 docs/devlog/2026-12-02-t05-t10/。桌面 tutorFlow.py 的备份为 tutorFlow.py，小智实际运行副本的备份为 tutorFlow.runtime.before.py。8092 桌面和运行副本开工时哈希一致。默认关闭桥接即可保留原语音路径；本轮没有正式库迁移需要回滚。
