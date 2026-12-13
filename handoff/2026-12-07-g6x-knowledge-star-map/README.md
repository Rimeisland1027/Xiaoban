# 六下个人知识星图接入 · 2026-12-07

依据 Notion「01 · 当前状态与交接」中的待验项「六下个人知识星图」，以及本地
`xiaoban_knowledge_graph_implementation_guide_v1.0.md`，把六年级下册题库的知识点
映射写入知识星图目录，使正式/单题作答能生成个人节点。

## 做了什么

- `knowledge_curriculum.load_periods` 纳入六下三科（排除 excluded 题后共 541 题、43 课时）。
- 新增 `publish_g6x_curriculum.py`：按课时发布目录，题号一对一映射稳定 `kp_id`
  （如 `YW6X-K001` → `yw6x.k001`），共 226 个知识点、43 个 mapping release。
- `knowledge_catalog` 放宽六下课号与分类校验。
- `evaluate_answer` 对六下题走 `grade6_review` / 认读判分，正式记录不再误用三年级 judge。
- 单元测试 `test_publish_g6x_curriculum.py`：覆盖全量发布幂等，以及认读题
  `YW6X-L01-R1` 正答后星图出现 `yw6x.k001`。

## 本机验证（已跑）

```powershell
E:\xiaoban-dev\venvs\banxue\Scripts\python.exe -B -m unittest discover -s server -p test_publish_g6x_curriculum.py -v
E:\xiaoban-dev\venvs\banxue\Scripts\python.exe -B -m unittest discover -s server -p test_knowledge_catalog.py -v
E:\xiaoban-dev\venvs\banxue\Scripts\python.exe -B -m unittest discover -s server -p test_knowledge_graph.py -v
E:\xiaoban-dev\venvs\banxue\Scripts\python.exe -B -m unittest discover -s server -p test_tutor_handoff.py -v
```

结果：G6X 3/3、catalog 3/3、graph 3/3、tutor handoff 9/9。

隔离库发布证据：同目录 `demo.db` + `publish-result.json`
`{"periods":43,"questions":541,"points":226,"published":43}`。

## 写入运行库并端到端（已完成）

已备份到同目录 `knowledge-dev.before.db` / `knowledge-local.before.db`，并发布进：

- `E:\xiaoban-dev\data\knowledge-dev\knowledge.db` → 337 知识点（含六下 226）、717 mapping、88 release
- `E:\xiaoban-dev\data\knowledge-local.db`

代码已同步到 `E:\xiaoban-dev\workspace\server\`。8096 / 8092 / 8088 已拉起。

用 `data/knowledge-dev/creds.json` 对 `YW6X-L01-R1` 作答「眨眼 元宵」：

| 步骤 | 结果 |
| --- | --- |
| single-start / single-answer | `knowledge_status=mapped` |
| 星图节点数 | 2 → 3 |
| 新节点 | `yw6x.k001` 语文 · 第1课生字认读 · mastery 60 · consolidating |
| 8088 同源读图 | HTTP 200，可见同一节点 |

证据：`e2e-result.json`、`publish-knowledge-dev.json`。

家长页复验：http://127.0.0.1:8088/xiaoban/knowledge.html

## 星图画布（同日后续）

家长页去掉右下角缩略图。画布改为星系主题：科目是带星云的星系核，分类是行星，展开后的知识点是沿轨道的卫星。默认停在行星层；放大或点进科目后，只展开靠近画面中心的卫星。已同步 `E:\xiaoban-dev\workspace\web\xiaoban\`。桌面与 390×844 视口看过。未上公网。

## 星图间距与知识树（同日再后续）

星图页保留。三科中心距加大（行星层约 660，窄屏纵向约 520），行星轨道和卫星壳层也拉开；星系阈值从 0.58 降到 0.42，拉开后默认仍停在行星层。放大到卫星层时，分类到知识点的从属画成细线；知识点之间的先修/相关只在点中节点后画虚线。

另做卡通知识树页，不替换星图：

- 页面：`web/xiaoban/knowledge-tree.html`、`.css`、`.js`。导航从星图、家长选课、单题练习进入。
- 联动：一科一棵树；分类是主枝，超过 24 个知识点的分类做成树冠（当前是语文「阅读」92、数学「应用题」29）；每个知识点是稳定的小枝和叶子，颜色按掌握度。叶子按 `first_seen_at` 沿枝向外排，新点落在枝端。
- 动画：程序绘制，不用视频。首次打开约 3.6 秒从树苗长到当前节点。之后轮询若出现新知识点，该叶弹出，树干短暂鼓一下。
- 网关：`server/local_gateway.py` 的 `KNOWLEDGE_ASSETS` 增加这三份文件。桌面仓库与 `E:\xiaoban-dev\workspace\server\local_gateway.py` 都已改，静态文件已拷到 `E:\xiaoban-dev\workspace\web\xiaoban\`。8088 已用新进程拉起。

本机浏览器看过：桌面星图三科分开，点「语文」能看到拼音/阅读卫星和从属细线；知识树三棵长成，点叶子「背诵《马诗》」读出详情（语文 · 阅读，71/100）。390×844 视口知识树三棵竖排。未上公网，未上真机。本轮没有真实新增知识点，轮询生长只核对了代码路径。

## 未验证

- 真机口答后节点入库
- 公网部署
- 六下口答题依赖 LLM 判分路径的端到端星图写入（本轮用认读题闭环验证）

## 回滚

- 代码：还原 `server/knowledge_curriculum.py`、`knowledge_catalog.py`、
  `xiaoban_service.py`，删除 `publish_g6x_curriculum.py` 与测试。
- 数据库：用发布前备份覆盖 `knowledge.db`；或保留新 mapping version（幂等，不改历史事件）。
