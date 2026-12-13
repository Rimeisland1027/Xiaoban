# 小伴知识体系 T06 与 T07｜2026-12-03

## T06 授权图谱接口

T06 接入现有 8096 家长 Bearer 授权与 SQLite 只读快照。学生读取、家长授权和可见节点在同一读事务中完成。未认证返回 401，越权或不可见资源返回 404。8088 仅转发来自本机回环、Host 为 127.0.0.1 或 localhost 的以下家长读取路由。返回头为 Cache-Control: no-store。手机访问新入口时会说明应在服务电脑打开；正式局域网访问留待安全传输方案。旧选课和单题调试继续通过原 8092 入口。

| 相对于 /api/knowledge/v1 的 GET 路由 | 结果 |
| --- | --- |
| /students | 现有家长授权学生列表 |
| /students/{student_id}/graph | 节点、边、全档案统计和当前可见知识点数 |
| /students/{student_id}/points/{kp_id} | 可见知识点详情及其他可见节点之间的关系 |
| /students/{student_id}/summary | 全档案统计 |

图谱筛选参数为 subject、kind、level，组合按交集匹配。未知值、空值、重复参数返回 400。过滤保留必要科目和分类祖先，去除端点不齐全的边。时间为 UTC ISO 8601，mastery_score 为 0–100。attempt_count 读唯一正式有效答题记录，knowledge_evidence_count 为知识点证据数。图谱的 stats 在筛选前计算，前端以 visible_knowledge_count 显示筛选后数量。

示例是已授权且还没有有效复习的档案。

```json
{
  "schema_version": 1,
  "student_id": "example-student",
  "generated_at": "2026-12-03T05:00:00.000Z",
  "nodes": [],
  "edges": [],
  "stats": {
    "knowledge_count": 0,
    "attempt_count": 0,
    "knowledge_evidence_count": 0,
    "last_reviewed_at": null,
    "by_subject": {},
    "by_level": {}
  },
  "visible_knowledge_count": 0
}
```

## T07 前端与演示

新增家长页图谱入口、独立 HTML/CSS/JavaScript。使用浏览器原生 Canvas 和 HTML 控件，无第三方依赖、外网资源或新许可证。支持筛选、知识点详情、鼠标拖动、平移、滚轮或双指缩放、适应画布、重置，以及可键盘访问的节点列表。令牌只存在页内存，刷新页面后重新输入。切换学生清空旧数据并取消旧请求。前台每 15 秒刷新；新增或次数变化的节点短暂标出。关闭或离开标签页时暂停轮询。

在桌面项目根运行以下命令可使用临时演示库。浏览器打开命令输出的本机地址，输入同时打印的临时演示令牌。演示库包括一名复习过试点课的学生和一名空档案，退出服务后清理。电脑现有 8088 无需停机。

```powershell
& E:/xiaoban-dev/venvs/banxue/Scripts/python.exe -B -X utf8 server/local_gateway.py --knowledge-demo --port 8098
```

正常运行使用同步后的 8088 网关以及已迁移、已建立学生授权的 8096。家长页入口是 http://127.0.0.1:8088/xiaoban/knowledge.html。T05 的真实学习数据及上线条件沿用对应交接。原 8088 进程仍在运行，本轮未重启；已有家长选课 URL 抽查返回 200。正式数据库不作迁移。

## 验证和回滚

- 桌面、E 盘运行工作区各 63 项全套测试通过。新增 3 项覆盖两个家庭、设备凭据不能读取家长数据、空档案、筛选、隐藏关系、正确统计和网关转发策略。
- Headless Chrome 对接真实隔离 SQLite、实际 8096 和同源网关，检查登录、桌面与 390px 窄屏、键盘打开节点详情、缩放、平移、模拟双指、筛选无结果、切换学生、空档案、离线提示和退出清空。截图在同目录。触摸使用浏览器仿真，未测实体手机及小伴设备；公网未部署。
- 文件包括 server/knowledge_graph.py、knowledge_identity.py、knowledge_web.py、local_gateway.py、test_knowledge_graph.py、web/xiaoban/index.html 与 knowledge.html/css/js。相同改动已同步到 E:/xiaoban-dev/workspace。回滚时恢复同目录备份的原四个文件，移除新增图谱模块、测试和静态页。桌面 server/local_gateway.py 是从运行副本引入的，撤回桌面新增文件即可。无数据库迁移。
