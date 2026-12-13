#!/usr/bin/env bash
# 小伴 8092 判题服务的环境变量示例（Git Bash）
# 复制为 server/env-8092.sh 后按本机路径修改。真实口令不要提交。

DEV_ROOT="E:/xiaoban-dev"          # 本机运行根目录
DEV_ROOT_SH="/e/xiaoban-dev"
VENV_PY="$DEV_ROOT_SH/venvs/banxue/Scripts/python.exe"
APP_PY="$DEV_ROOT/workspace/server/xiaoban_service.py"

# --- 题库 ---
export XIAOBAN_KB="$DEV_ROOT/workspace/knowledge_base/yuwen_g3s_unit1.json"
export XIAOBAN_ENGLISH_KB="$DEV_ROOT/workspace/knowledge_base/yingyu_pep_g3s_unit1.json"
export XIAOBAN_MATH_KB="$DEV_ROOT/workspace/knowledge_base/shuxue_rj_g3s_unit1.json"
export XIAOBAN_YUWEN_FULL_KB="$DEV_ROOT/workspace/knowledge_base/yuwen_g3s_full.json"
export XIAOBAN_PINYIN="$DEV_ROOT/workspace/server/pinyin_map.json"
export XIAOBAN_LLM_CONFIG="$DEV_ROOT/data/llm.json"

# --- 运行数据（独立测试库，不要指向正式库）---
export XIAOBAN_DB="$DEV_ROOT/data/xiaoban-dev.db"
export XIAOBAN_CARDS="$DEV_ROOT/data/cards"

# --- 单题真机调试（自行生成，勿用真实值提交）---
export XIAOBAN_DEBUG_TOKEN="<set-a-random-token>"
export XIAOBAN_DEBUG_DEVICE="<device-uuid>"

# --- 端口与编码 ---
export XIAOBAN_PORT="8092"
export XIAOBAN_KG_BINDINGS="$DEV_ROOT/data/knowledge-dev/bindings.json"
export PYTHONIOENCODING="utf-8"
export PYTHONUTF8="1"

# --- 局域网地址（字卡/调试出题 URL 前缀）---
export XIAOBAN_PUBLIC_BASE_URL="http://<lan-ip>:8088"
