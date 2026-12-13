# 小伴网页位置索引

核对日期 2026-12-03。范围为挑战杯小伴项目的用户页面、桌面入口及本地知识体系工具。地址状态是本次实测。

| 页面 | 打开地址 | 修改位置 | 页面职责 | 本次状态 |
| --- | --- | --- | --- | --- |
| 家长选课 | [本机](http://127.0.0.1:8088/xiaoban/) · [局域网](http://192.168.62.237:8088/xiaoban/) | [index.html](../../web/xiaoban/index.html) | 按学科和课时选课，进入知识体系。样式和脚本内联。 | 本机 HTTP 200 |
| 单题调试 | [本机](http://127.0.0.1:8088/xiaoban/debug.html) | [debug.html](../../web/xiaoban/debug.html) | 搜索题库、下发真机、查看答题反馈。样式和脚本内联。 | HTTP 200 |
| 个人知识体系 | [本机](http://127.0.0.1:8088/xiaoban/knowledge.html) | [HTML](../../web/xiaoban/knowledge.html) · [CSS](../../web/xiaoban/knowledge.css) · [JS](../../web/xiaoban/knowledge.js) | 学生切换、筛选、画布、知识点详情。JS 控制画布配色、形状、布局和拖动。 | HTTP 200 |
| 知识体系演示 | [演示地址](http://127.0.0.1:8098/xiaoban/knowledge.html?demo=1) | 复用知识体系 HTML、CSS、JS；[演示入口](../../server/local_gateway.py)、[演示库生成](../../server/knowledge_web.py) | 用隔离演示数据显示同一套界面。 | HTTP 200 |
| 知识库只读概览 | `http://127.0.0.1:8097/` | [knowledge_web.py](../../server/knowledge_web.py) 的 `dashboard()` 和 `page()` | 较早的本地诊断页，汇总学生、映射及复习数据。 | 当前未监听 |
| 知识库只读学生详情 | `http://127.0.0.1:8097/student/{student_id}` | [knowledge_web.py](../../server/knowledge_web.py) 的 `student_view()` | 较早的本地诊断页，含掌握度和复习历史。 | 当前未监听 |
| 知识库只读目录 | `http://127.0.0.1:8097/points` | [knowledge_web.py](../../server/knowledge_web.py) 的 `points_view()` | 较早的知识点目录页。 | 当前未监听 |
| 桌面本地调试导航 | 双击桌面的 `本地调试.html` | `C:/Users/Administrator/Desktop/本地调试.html` | 桌面文件，收纳家长页、单题调试、本机图谱和题库语音试听链接。保留其现有字符编码（gb18030）。 | 文件存在 |
| 题库语音试听 | [本机](http://127.0.0.1:8088/xiaoban/audio-review/) · [局域网](http://192.168.62.237:8088/xiaoban/audio-review/) | 页面文件 `E:/CosyVoice3/CosyVoice3/xiaoban_question_audio_v1/review.html`（构建产物，随缓存重建自动更新）；网关路由 [local_gateway.py](../../server/local_gateway.py) 的 `/xiaoban/audio-review/` | 619 题缓存音频按题号、学科、版本筛选试听；音频支持 HTTP Range。 | 本机 HTTP 200；局域网待真机验证 |

## 源码和运行目录

- 编辑源码的位置为 `C:/Users/Administrator/Desktop/挑战杯/web/xiaoban/`。8088 直接读取 `E:/xiaoban-dev/workspace/web/xiaoban/` 中的对应文件，测试前同步编辑过的文件。
- 网关路由在 [local_gateway.py](../../server/local_gateway.py)，运行副本为 `E:/xiaoban-dev/workspace/server/local_gateway.py`。增加或改名页面、CSS、JS 文件时要检查显式静态路由。
- 家长页和单题调试的业务接口由 [xiaoban_service.py](../../server/xiaoban_service.py) 提供，监听 8092。知识体系读取由 [knowledge_identity.py](../../server/knowledge_identity.py) 提供，监听本机 8096。图谱页面本机入口通过 8088 转发。
- 8097 三个诊断视图共用 Python 内联模板。8098 演示复用正式图谱页面，图谱改版时两处一起更新。
- 公网历史入口是 `https://rimeisland.club/xiaoban/` 和 `https://rimeisland.club/xiaoban/debug.html`。本次只核对本地运行地址，公网部署版本待核实。部署相关反代源文件为 [xiaoban-api-new.conf](../../deploy/xiaoban-api-new.conf)。

## 重设计范围

先统一三张日常使用的页面，共用页面标题、导航、表单、加载、空状态和错误提示。再决定是否一并重做 8097 诊断视图及桌面导航。演示页跟随图谱页改版，无独立视觉稿。

