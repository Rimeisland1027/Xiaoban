# T02 · 小伴个人知识图谱 SQLite 数据契约 v1

2026-12-02，执行模型 GPT-6.2 Astra，实际推理档位未核实。基线见同目录 T01 工程审计。交付范围为桌面源码工作区的独立存储层、SQL、自动测试和本交接。运行环境的 SQLite 为 3.53.1，DDL 使用 STRICT 表，需要 SQLite 3.37 或更新版本。

## 存储和版本

复用伴学数据库文件。旧 selection、session、mastery、asked、display 继续由原服务维护。图谱使用 kg_ 命名空间，迁移保留旧表、数据和 PRAGMA user_version。历史数据缺少可验证的学生与答题标识，v1 从空图谱开始。服务启动与旧答题路由尚未接入此模块。

| 逻辑对象 | 物理表和约定 |
| --- | --- |
| 迁移记录 | kg_schema_history 保存版本与 SQL 文本 SHA-256。BEGIN IMMEDIATE 串行化迁移；DDL 与版本标记一起提交。相同版本重跑无操作，版本或校验和冲突时报错。后续演进须追加迁移。 |
| 学生 | kg_student 以 student_id 为主键。display_name 可用昵称，grade 可空，active 支持停用。T03 负责授权主体及设备凭据。 |
| 公共目录 | kg_point 存稳定 kp_id、科目、类别、类型、名称、摘要、来源、修订号与启用状态。kg_edge 用两端和关系组成主键；related 按端点升序，先修与组成各自禁止环。 |
| 发布映射 | kg_mapping_version 标识已发布的完整批次。kg_mapping 主键为 (version,qid,kp_id)。每题正整数权重之和 10000。import_mapping 在一个事务中校验写入；调用者传入从真实题库提取的 known_qids，重复导入相同内容无操作，同版本不同内容拒绝。T04 负责内容审核和试点覆盖，变更须发布新版本。 |
| 复习会话 | kg_review_session 的 session_id 固定绑定 student_id、device_id、lesson_id、period_no、mode 和开始时间，只有结束时间和状态可变。T03 依据授权创建；旧 session.student 单例无法作为历史会话 ID。 |
| 有效答题 | kg_review_record 的 attempt_id 全局唯一，只接受绑定正确学生的 formal 会话。result 为 correct/incorrect，发生、入库时间分别保存；mapping_version 为空表示 unmapped。scoring_version 标识当时评分规则。 |
| 历史证据 | kg_review_event 以 (attempt_id,kp_id) 去重。复合外键绑定答题的 qid、映射版本与已发布权重，保存更新前后分数。学生与评分版本通过 attempt_id 查父记录。无映射的记录不能产生事件。 |
| 当前状态 | kg_user_knowledge 主键为 (student_id,kp_id)，保存掌握分、有效和正确次数、首次及最近复习和最近答对时间、评分版本。分类检索、按学生和时间、按会话、按知识点找映射的索引见 SQL。 |

时间字段统一为 UTC Unix 毫秒。权重 6000 表示 0.6；分数整数 600000 表示 60.0000 分。T10 在每次写入时将结果舍入至万分之一分，建议正数四舍五入，展示层独立取整。每个写连接经 knowledge_store.connect 打开，启用外键和 10 秒等待；v1 沿用既有 journal_mode。

## 后续调用契约

1. T03 服务端校验家长、设备与学生授权。会话一经创建不随网页切换学生而改变。
2. T05 在可信的有效判分处使用稳定的 attempt_id，并通过 transaction(db) 开启单次写事务。先查已处理请求；同一 ID 的不可变字段冲突时拒绝，重复交付时读取已提交结果。应用层仍须实现重复响应、断线恢复和旧会话进度的原子推进。
3. 同一连接写一条答题记录、每个知识点一条历史证据及对应状态；异常统一回滚。已发布版本保留以便重建。分数约束由数据库执行；证据与聚合数值相等由 T05 的事务写入和对账测试保证。统计答题数按记录计算，一题可产生多条证据。
4. 调试题、无回答、识别失败、取消和系统异常不产生有效答题记录。正式会话和故障语义的真实接入属 T03/T05。T04/T10 可在契约获确认后使用独立 fixture 开发。

## 隔离迁移、恢复和验证

在桌面项目根执行。示例中三个路径变量分别指向已存在的隔离测试库、尚不存在的备份文件和恢复文件。快照使用 SQLite backup API，以只读方式打开源并检查副本完整性和外键；恢复同样写入新文件。

```powershell
$py = 'E:/xiaoban-dev/venvs/banxue/Scripts/python.exe'
& $py -B server/knowledge_store.py backup $testDb $backupDb
& $py -B server/knowledge_store.py migrate $testDb
& $py -B server/knowledge_store.py migrate $testDb
& $py -B server/knowledge_store.py restore $backupDb $restoredDb
& $py -B -m unittest discover -s server -p 'test_*py' -v
```

本地旧回归 9 项、新增 6 项，合计 15 项通过。覆盖并发与重复迁移、DDL 中断回滚、未知版本、导入重放和冲突、外键/唯一键/分值范围相关约束、会话身份隔离、历史与状态事务回滚、关系环，以及含未提交写入的 WAL 快照恢复。另将现场库只读备份到临时目录，对副本连续执行两次 CLI 迁移，逐行比较五张旧表，并从迁移前快照恢复出原 schema。现场库前后 SHA-256 均为 71e32713f70c181ade44af7d903b55b92b90649f44d20a89abeb122c7d88fc28。

模拟覆盖来自本地回环与 fixture。真实设备、公网部署、本地常驻服务启动均未执行。真实 ASR 尚未验收，旧测试环境仍提示缺少 funasr_onnx。第一次临时核验未显式关闭连接，Windows 未清理临时文件；改为显式关闭后复跑通过。首次残留位于系统临时目录 tmpaa9djqd6，自动清理被执行策略拒绝。

## 变更与回滚

新增 server/knowledge_store.py、server/schema/knowledge_schema_v1.sql、server/test_knowledge_store.py 和本报告。四个目标在写入前均不存在，原文件无需覆盖备份。撤回本阶段代码可移除这四个新增文件。隔离库回滚使用迁移前快照恢复到新路径，核验后在测试环境切换。若将来正式启用后已有新事件，恢复旧快照会丢失之后的写入，需先备份最新状态再制定恢复方案。T02 交付供契约确认，未进行正式迁移或 T03 接入。
