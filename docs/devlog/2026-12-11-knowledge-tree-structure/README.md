# 知识树：把知识点之间的从属、并列、先后、相关关系画清楚（2026-12-11）

## 为什么改

12 月 10 日版知识树是「树木隐喻」画法：叶子没有文字，层级要一层层点进去才看得到，
知识点之间没有任何连线。查库发现六下 226 个知识点在 `kg_edge` 里一条关系都没有，
单元 / 课时目录又硬编码在前端 `CURRICULUM` 里。所以这次前后端一起改。

## 后端（已在本地通过测试，未部署）

- `server/build_g6x_outline.py`（新）：从六下三科题库生成教学目录
  `knowledge_base/g6x_knowledge_outline.json`：学科 → 18 个单元 → 74 个小节 / 课文 → 226 个知识点，
  外加 127 条关系（`prerequisite` 先学 → 后学、`related` 相关，每条带一句理由）和前册基础 `earlier`。
  数学的先修来自题库 `requires`；语文、英语的关系是按单元内容逐条审过后手写在脚本里的。
- `server/knowledge_outline.py`（新）：读目录（按文件修改时间缓存）；
  `python server/knowledge_outline.py publish <knowledge.db>` 可把关系写进 `kg_edge`（幂等）。**本次没有对任何库执行 publish。**
- `server/knowledge_graph.py`：图谱接口多返回一个 `outline` 字段。旧前端不读它，不受影响；文件不在时返回 null。
- `server/test_knowledge_outline.py`：目录与关系的完整性测试。

## 前端：`web/xiaoban/knowledge-tree.html/.css/.js` 整体重写

从左往右长的横向树：根 → 学科 → 单元 → 小节 → 知识点。

| 关系 | 怎么画 |
| --- | --- |
| 从属 | 枝条，选中知识点时它往上到根的整条枝变深 |
| 并列 | 同一小节的知识点铺在同一条浅色带里；详情里列出「同一小节并列」 |
| 先学 → 后学 | 右侧实线弧线带箭头 |
| 相关 | 右侧虚线弧线 |

- 收起的单元 / 小节后面跟一串掌握程度小圆点，关系弧线会汇到收起的那一行（加粗表示多条），悬停看每一条和理由。
- 顶部「单元 / 小节 / 知识点」一键展开到哪一层；点单元 / 小节展开收起，枝条平滑长出、缩回。
- 点知识点：无关的部分淡下去，自动展开有关系的知识点，右侧详情写明「从属于哪个单元哪个小节，和几个知识点并列」，
  以及要先学会的、学会后接着学的、相关的、同小节并列的、前册基础；没练过的显示「还没练到」。
- 图例里点掌握程度可只看这一档；点「先学 → 后学」「相关」可开关两类弧线。
- 搜索（`/`）可搜单元、课文、知识点；回看生长按第一次练习先后让树长出来；
  上次打开以来新学 / 进步 / 复习了哪些，顶部提示，点开直接展开定位；页面开着时每 15 秒读一次。
- 窄屏：控件变小，详情变成底部抽屉。`?demo=1` 演示（不写库），`?still` 或系统减少动态时不播动画。
- localStorage 键改为 `xiaoban.knowledge-tree.v2.<学生编号>`（旧 v1 快照不再读）。

## 验证

- `python -B -m unittest discover -s server -p "test_knowledge_*.py"`：35 个用例中，图谱 / 目录相关的全部通过；
  `test_knowledge_review` 的 1 个失败和 `test_tutor_handoff.py` 的 3 个失败都与本次无关：
  这两个测试文件不引用改动的模块，它们和所测代码最近一次修改都在 12 月 2–7 日。
- 页面只在**本机假接口**上验过：`work/20261211-tree-js/mock_server.py` 用 12 月 10 日的图谱快照
  `tmp/graph-20261210.json` + 新目录文件模拟 8096 的返回。没有连真实 8088 / 8096。
- Chrome 无头 1440×900 与 390×844：单元 / 小节 / 知识点三层、选中、展开单元、搜索、回看、演示新学与定位，
  截图在 `screens/`；页面脚本无报错（唯一一条 404 是 favicon）。截图脚本 `work/20261211-tree-js/shots.js`。

## 没做的

- 没同步到 `E:/xiaoban-dev/workspace/`（web 和 server 都没同步），本机 8088 / 8096 服务没重启，所以**线上和本机服务都还是旧页面**。
- 没对任何 knowledge.db 执行 `publish`；不执行也能用（关系随 `outline` 下发）。
- 没在 Safari / Firefox / 实体手机上看，没有真机联调。

## 上线步骤（需要时）

1. `server/knowledge_graph.py`、`knowledge_outline.py` 和 `knowledge_base/g6x_knowledge_outline.json` 同步到运行目录，重启 8096。
2. `web/xiaoban/knowledge-tree.*` 同步到 `E:/xiaoban-dev/workspace/web/xiaoban/`。
3. 打开 `http://<本机>:8088/knowledge-tree.html` 核对。

## 回退

`before/` 里的文件覆盖回原位置，删除 `server/knowledge_outline.py`、`server/build_g6x_outline.py`、
`server/test_knowledge_outline.py`、`knowledge_base/g6x_knowledge_outline.json`。

## 改代码时

前端脚本由 `work/20261211-tree-js/` 下 4 个分段拼成（因为单文件一次写出接口会断）。
以后直接改 `web/xiaoban/knowledge-tree.js` 即可，分段文件只作留底。

## 2026-12-12 已同步到本机运行目录

- 同步前核对：`E:/xiaoban-dev/workspace` 里的 `server/knowledge_graph.py` 和 `web/xiaoban/knowledge-tree.*` 与 `before/` 逐字节一致。
- 已复制：`server/` 4 个文件、`knowledge_base/g6x_knowledge_outline.json`、`web/xiaoban/knowledge-tree.*`。
  用 `scripts/knowledge-service.ps1 stop/start` 重启了 8096。8088 网关每次请求都从磁盘读页面，所以没有重启。
- 真实服务核对：图谱接口返回 226 个已学知识点，`outline` 含 3 个学科、127 条关系。
  Chrome 打开 `http://127.0.0.1:8088/xiaoban/knowledge-tree.html`，画出 127 条关系弧线，页面脚本无报错。
  截图见 `screens/real-*.png`。
- 桌面 `start-xiaoban.cmd` 加了一行知识树网址，原文件在 `before/start-xiaoban.cmd`。`E:/xiaoban-dev/start-xiaoban.cmd` 是另一份，没动。
- 仍未做：公网部署、`publish` 写库、真机。
