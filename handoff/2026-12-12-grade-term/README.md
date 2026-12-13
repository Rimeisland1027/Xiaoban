## 年级学期分开：选课、单题、星图、知识树和复习排课 · 12 月 12 日

- 四个网页都有「年级」「学期」两个下拉框，只显示当前一册（现有三年级上册 g3s、六年级下册 g6x）。选择存在浏览器本机，切换页面保持同一册，网址 `?book=g6x` 优先。新浏览器默认跟随已选课时所在册，选课页「当前已选」仍显示真实所选课，不受筛选影响。
- 后端统一用 `server/curriculum_book.py` 从课本名、课时号、题号、知识点号推出册号。核对 126 个课时、1385 道题（运行配置下三上 844、六下 541）、337 个知识点、714 条映射，无遗漏或错分。
- 8092：`/api/lessons`、`/api/debug/questions`（含 local-debug）返回 `book_id/grade/term` 和 `books`，支持 `?book=`；`/api/selection` 返回 `book_id`。
- 8096：星图 `/graph?book=`（统计也按册）、知识树 `/outline?book=`（单册时去掉「六下 ·」「三上 ·」前缀）、`/memory?book=`。设备「今日复习」按设备选课或网页选课所在册排题；「开始复习」热身旧题、「复习错题」只取所选课同一册，错题进度按册分开保存（wrong-g3s、wrong-g6x）。单题「再练一道」原本已限同册。
- 8088 网关白名单加 `book-filter.js`。

### 验证（本地通过 ≠ 线上 ≠ 真机）
- 112 项服务端回归通过（tests.log，须用 banxue 虚拟环境），新增 test_grade_term.py 6 项，改了 test_memory_plan 一项：原用例记六下答题却选三上课，现按设计不再出六下题，改为选六下课，另加跨册不混排用例。
- 本机服务已同步重启 8092、8096、8088，五端口正常（live.log）。Chrome 无头实测四页切换和跨页保持（browser.log、shots/）：选课 六下→三上 只剩三上三科；单题 三上 844 道→六下 541 道；星图请求带 `?book=` 并重读今日复习；知识树 六下 226 点→三上 111 点。
- 发现并修复：运行配置下 100 道三上单元题的课时记录没有 book 字段，改为先读题目自带课本名。
- 已知旧问题，未改：knowledge.css 第 1373 行 `:root[data-page="knowledge"] {` 未闭合，之后规则都只作用于星图页（星图依赖此行为）。通用样式须写在「Full-window knowledge map」之前。星图页原有内联 style 触发 CSP 报错，与本次无关。
- 未部署公网，未刷机（固件和语音服务未改）。手机窄屏布局、真机语音按册排题待验。

### 回退
before/ 下同名文件恢复到工作区和 E:/xiaoban-dev/workspace 的 server/、web/xiaoban/；删除 server/curriculum_book.py、server/test_grade_term.py、web/xiaoban/book-filter.js；knowledge_review.py、test_memory_plan.py 的改前版本在 before/ 中由改后文件反推生成（内容与改前一致，仅换行统一为 CRLF，字节哈希与 progress 交接记录不同）。重启 8092、8096、8088。无数据库结构变更。已暂停的旧错题会话（lesson_id=wrong）仍可用，选课后新错题会话按册新建。
