# 2026-11-28 本机迁移备份与证据

本目录保存 2026-11-28 本机开发环境搭建期间的**工作区侧**备份与真机基线；运行数据、模型和完整验收证据在 `E:\xiaoban-dev\`。

| 文件 | 说明 |
| --- | --- |
| `xiaoban_service.py.orig-5664db1e` | `server/xiaoban_service.py` 打补丁前原文件，sha256 `5664db1e…b76a759d` |
| `xiaoban-service-public-base.patch` | 新增 `XIAOBAN_PUBLIC_BASE_URL` 的 26 行 diff（默认值与线上一致） |
| `device-serial-reset.log` | COM8 复位后 28 秒串口基线（111 行）：App 1.4.5、编译时间、UUID、`wifi:config NVS flash: disabled` 等 |

## 回滚方法

```bash
cd /c/Users/Administrator/Desktop/挑战杯
cp docs/devlog/2026-11-28-local-migration/xiaoban_service.py.orig-5664db1e server/xiaoban_service.py
python -B -m unittest discover -s server -p test_tutor_handoff.py   # 应 9/9 OK
```

## 说明

- 补丁只影响“生成绝对字卡 URL”的前缀，不改判题、题库或线上默认行为。
- 真机本次**未刷机**，设备镜像未改动，无需回滚镜像。
- 完整交付记录：`docs/devlog/2026-11-28-local-environment.md`；当日日志：`docs/devlog/notion-snapshots-20261128/02-devlog/2026-11-28.md`。
