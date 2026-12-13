# 小伴知识图谱 T01 工程审计｜2026-12-02

## 结论和门禁

T01 完成。已从启动脚本、运行目录源码以及 SQLite 文件确认 8092、8088、小智服务、现有数据库和唯一业务判分汇合点。T02 可在临时库中设计对现有 SQLite 的加法迁移。正式学习事件启用前，T03/T05 必须解决服务端身份、固定会话、答题幂等与事务；目前不能把已有数据归入任何个人图谱。数据契约尚未定版。

本轮使用当前 Codex 会话，未显式切换或验证模型档位。按指南执行只读工程审计和隔离回归。交接资料依据 [01 · 当前状态与交接](https://app.notion.com/p/4242eafc9ddc8195a3e8c5f9f03cf79c)、[11 月 29 日开发日志](https://app.notion.com/p/4272eafc9ddc81f48869eb68e909fab0) 及 `docs/devlog/2026-11-29-log.md`。以下现场证据来自本轮直接检查。

## 源码与启动入口

| 对象 | 已核实入口及同步关系 |
| --- | --- |
| 桌面工作区 | `C:/Users/Administrator/Desktop/挑战杯`，有 AGENTS.md 和 handoff。对该目录、E:/xiaoban-dev 和小智源码根执行 git status 均报告非 Git 仓库。无可引用的 HEAD，无法通过 Git 判定未提交内容。 |
| 8092 | `E:/xiaoban-dev/scripts/start-8092.sh` 读取 `env-8092.sh`，通过 banxue venv 启动 `E:/xiaoban-dev/workspace/server/xiaoban_service.py`；题库、拼音表、卡片和数据库由环境指定。运行副本与桌面主文件 SHA-256 相同（e0ed43d8c05a…5ed94）。 |
| 8088 | `scripts/start-gateway.sh` 启动同一开发目录的 `workspace/server/local_gateway.py`（529cac63c0de…a1），监听 0.0.0.0，固定路由提供 `web/xiaoban/index.html`、`debug.html`，将 `/xiaoban/api/*` 转发至 127.0.0.1:8092 的 `/api/*`。 |
| 小智 8000/8003 | `scripts/start-xiaozhi.sh` 在 `E:/xiaoban-dev/src/xiaozhi-server` 用 xiaozhi venv 启动 `app.py`。运行入口为该目录 `core/handle/tutorFlow.py`（6da113a07cf4…7254b5a），与桌面及 E 盘两个项目中的业务/固件交接副本均不同。同步前须审查差异；不能从某个交接副本直接覆盖。 |
| 家长与调试页 | 两个 HTML 在桌面和 E 盘均逐文件哈希相同，内联原生 JS/CSS，通过相对 URL 访问同源 API。此页面目录未发现包清单、构建步骤或外部 JS；页脚有外链。8088 对静态文件使用显式路由，因此新增图谱子页或本地 JS 资源时需要同步注册路由。 |

历史启动方式为桌面 `start-xiaoban.cmd` 菜单 0 / 1 / 2 对应启动、停止、监控，或在 E 盘开发根用 Git Bash 的 `bash scripts/start-all.sh --monitor`。本次未启动这些常驻服务。

## SQLite 现状

运行配置 `XIAOBAN_DB=E:/xiaoban-dev/data/xiaoban-dev.db`，源码中 Linux 默认值为 `/opt/banxue/xiaoban.db`。用 `mode=ro` 读取现场 schema，文件 36,864 字节，`journal_mode=delete`、`user_version=0`，无 WAL 文件。连接源码设置 10 秒超时，未启用外键；现场 schema 无外键、用户定义索引、视图或触发器。存在主键自动索引和 `sqlite_sequence`。初始化由 `init_db()` 执行，已有兼容迁移仅为检查后补 `selection.auto_done`，未见专用版本迁移机制。

| 表 | 列、键及职责 |
| --- | --- |
| selection | id（PK，限制为 1）、lesson_id、period_no、updated_at、updated_by、auto_done。全局选课。 |
| session | student（PK）、lesson_id、period_no、modules、idx、qid、attempt、asked_n、good_n、stage、updated。当前复习快照；modules 在全量模式存 qid 队列，attempt 是当前题重答状态。 |
| mastery | student + module_id（复合 PK）、level、good、bad、last_seen。模块级旧聚合，level 为 0–3。 |
| asked | id（自增 PK）、student、qid、verdict、at。旧判分日志，缺会话外键、幂等键、结果版本和映射快照。 |
| display | id（PK，限制为 1）、rev、card、card_url、text、updated。全局屏显快照。 |

库中无学生/家长授权、设备归属和知识目录表。保留五张旧表的语义；用同一 SQLite 文件的加法迁移承载新数据是 T02 的优先方案，先在临时库验证。旧 mastery/asked 无法准确还原每次有效作答和真实学生，不能作为图谱回填来源。

## 题库与试点

三个运行 JSON 与桌面文件逐字节相同。结构为 `unit → lessons → periods → modules → questions`；运行加载兼容题目 `qid/id`、课目 `lesson_id/id`、课时 `period_id/id`、题型 `type/qtype`。选课使用 `lesson_id + period_no`。逐题遍历原始 JSON，225 个题号、225 个唯一值、0 个缺失。

| 科目 | 课目 | 课时 | 模块 | 题目 |
| --- | ---: | ---: | ---: | ---: |
| 语文 | 6 | 10 | 25 | 125 |
| 数学 | 4 | 4 | 9 | 45 |
| 英语 | 6 | 6 | 11 | 55 |

T04 建议试点为《大青树下的小学》第一课时（`YW-G3S-U1-L01`，`period_no=1`，`YW-G3S-U1-L01-P1`，20 题）。第二课时 15 题。模块存在 `knowledge_points/knowledge` 自然语言条目，可作分类依据，尚无经过核实可复用的稳定知识点 ID 或正式映射。英语含一道 action，届时明确它是否产生有效评估。教学内容尚未逐题人工审校。

## API、身份和正式判分

| 8092 路由 | 职责和约束 |
| --- | --- |
| GET /api/health、/api/、/api/lessons | 健康与公开题库目录。 |
| GET /api/selection、/api/confirm_prompt、/api/next_start | 选课状态、确认播报及起始题；confirm_prompt 的 consume 参数可消耗自动提示。 |
| GET /api/card.bin、/api/display.json、/api/status | 字卡、屏显、当前会话状态；显示路径可携带调试设备标识。 |
| POST /api/select、/api/start、/api/confirm | 保存课时、直接启动、PCM 确认后启动。select 的 by 是普通输入，仅用于旧字段。 |
| POST /api/answer_text、/api/answer | 接受文本或 PCM，均进入 `xiaoban_service.answer(text)`。PCM 路由的 qid 不一致仅记录；文本路由不检查客户端 qid。 |
| POST /api/set_start、/api/reset | 旧跳题调试入口及清理会话/屏显。set_start 仍走正常 start/answer，不能只按路由名划分正式与调试。 |
| GET /api/debug/questions、/api/debug/run；POST /api/debug/run、/api/debug/device | 网页 Bearer 校验，设备通过预配置 debug device 标识匹配，run_id 约束单题流程；进程内调试记录，独立 debug_answer 判分，不写正式 mastery 或 asked。 |

8092 的 `STUDENT` 来自进程环境 `XIAOBAN_STUDENT`（默认 default），缺少请求级身份。当前普通选课、启动、判分等路由无业务鉴权；8088 同源代理不是身份边界，仅转发有限头部，默认没有 Cookie/Set-Cookie 贯通。小智源码支持 WebSocket 身份检查，现场本地覆盖文件的 server.auth.enabled 为 false，且 WebSocket 凭据与正式答题的学生绑定是两件事。调试 Bearer 和设备标识不具备家长/学生授权语义。

正式小智链路由 intentHandler 接入 `core/handle/tutorFlow.tutor_handle()`；确认后调用 `POST /api/start`，复习提交文本到 `POST /api/answer_text`，服务器按当前会话的 qid 判。运行版请求只有文本，没有稳定 session_id/attempt_id；HTTP 10 秒超时或异常会转成空结果，可能在已经写入后提示重答。没有可恢复的投递或幂等响应。触控当前运行路径只做静态定位，本轮未采集实机触控请求。

`answer()` 是唯一业务判分汇合点，仍需在它前面建立可信请求边界。重播不计分，跳题直接推进，明确不会会写 weak；unclear 走重试，首次普通 weak 更新 mastery 但不写 asked，后续 weak 才记日志，good 立即记分并推进；判分异常当前会转为 weak。旧 mastery、asked、session、display 存在分别提交，HTTP 使用线程服务器，不能用旧表的计数变化推断新事件。

## 风险与拟改文件

| 任务 | 变更建议及门禁 |
| --- | --- |
| T02 | 在 `server/` 设计版本化迁移及存储模块，`xiaoban_service.py` 仅负责接入；在隔离库验证可重复迁移、备份恢复与旧业务。现有表只能作为兼容对象；新增会话标识、评估事件与知识点状态由 T02 定稿。 |
| T03 | `server/xiaoban_service.py` 与 8088 网关，必要时修改家长页。明确受限本地身份、学生归属和选课/会话绑定，封住会写入个人档案的请求入口。Cookie 或 Bearer 的选择须明确网关透传和授权语义。 |
| T05 | `server/xiaoban_service.py` 及新存储模块内集中判分、幂等与事务，必要时改实际小智 `core/handle/tutorFlow.py` 并逐差异同步交接副本。以稳定会话、题目和 attempt 绑定处理迟到/重试；需覆盖换题、并发、断线；显式排除调试、空语音、系统异常和取消。禁止在小智再记一次。兼容的旧请求在身份不可信时不得写个人档案。 |
| T04/T06/T07 | `knowledge_base/` 单独目录/映射文件，`server/` 读取路由，`web/xiaoban/` 图谱子页和同源资源。保留题库、选课、调试页与固件协议。 |

资料足以进入 T02 隔离设计。启用个人事件前必须验收旧跳题入口的隔离、可信身份、请求幂等和事务一致性；真实触控复用方式在 T05/T09 补证。公网无本轮现场证据。后续变更按手册先备份对应源及运行副本。

## 基线回归与交接

执行命令（在桌面工作区和 E 盘运行工作区分别执行）：

```powershell
& E:/xiaoban-dev/venvs/banxue/Scripts/python.exe -B -m unittest discover -s server -p test_tutor_handoff.py -v
```

- 本地：两份测试各 9 项通过。测试代码哈希不同，分别运行取证。历史命令直接用 PATH 的 `python` 在导入阶段缺 numpy，0 项业务测试实际执行；使用现有 venv 解决调用环境差异。venv 有 `funasr_onnx` 缺失警告，回归未覆盖真实 ASR。
- 模拟：现有测试使用临时 SQLite、临时卡片目录、回环 HTTP 和模拟语音对象，覆盖选课、三科判分、并发确认、225 题调试下发及正式状态隔离。模拟测试载入交接副本，不代表 E 盘实际小智进程联调。
- 真机和公网：均未执行。四项本地常驻服务亦未启动。
- 正式库复核：前后 SHA-256 一致（`71e32713f70c181ade44af7d903b55b92b90649f44d20a89abeb122c7d88fc28`）。
- 变更与回滚：仅新增本审计文件，无业务代码、配置、固件、Notion 或数据变更。撤回时删除本文件即可，无需数据库回滚。
- 工时与模型：T01 沿用 Sol 档日常审计建议。T02 建议 Astra High，3–5h；T03 建议 Sol High、关键隔离 Astra 审查，由 3–5h 修订为 5–8h；T05 建议 Astra High，由 4–6h 修订为 6–9h。增量来自从零建立身份绑定及收敛幂等、并发、事务，并计入对副本差异的审查。其余暂沿用指导书，总计约 34–57 等效工程小时，单课约 30–50h。实际真机排期未计。

