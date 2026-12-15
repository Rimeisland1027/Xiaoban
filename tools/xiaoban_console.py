"""Windows local menu. Install as scripts/xiaoban-console.py alongside the PS helper."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import hashlib
import hmac
from http.client import HTTPConnection, HTTPException
import json
from pathlib import Path
import re
import runpy
import secrets
import socket
import subprocess
import sys
import time


SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
LOCAL = "127.0.0.1"
STUDENTS = "/api/knowledge/v1/local/students"


def get(port, path):
    # Never send a local check through the OS proxy or follow redirects.
    with closing(HTTPConnection(LOCAL, port, timeout=2)) as conn:
        conn.request("GET", path)
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f"HTTP {response.status}")
        return response.read(2**20).decode("utf-8")


def check_json(port, path, field, expected):
    data = json.loads(get(port, path))
    return isinstance(data, dict) and data.get(field) == expected


def check_gateway():
    lessons = json.loads(get(8088, "/xiaoban/api/lessons"))
    return (isinstance(lessons, dict) and lessons.get("ok") is True
            and isinstance(lessons.get("lessons"), list) and bool(lessons["lessons"])
            and "<title>" in get(8088, "/xiaoban/"))


def check_knowledge():
    for port, prefix in ((8096, ""), (8088, "/xiaoban")):
        data = json.loads(get(port, prefix + STUDENTS))
        if not isinstance(data, dict) or not isinstance(data.get("students"), list):
            return False
    return True


def check_tts():
    data = json.loads(get(8095, "/health"))
    return (isinstance(data, dict) and data.get("status") == "ready"
            and data.get("model") == "CosyVoice3" and data.get("format") == "pcm_s16le")


def check_discovery():
    # Exercise the same challenge/response as the board, over loopback only.
    bindings = json.loads((ROOT / "data/knowledge-dev/bindings.json").read_text("utf8"))
    if not isinstance(bindings, dict):
        return False
    for mac, entry in bindings.items():
        key = entry.get("proof") if isinstance(entry, dict) else None
        if not (isinstance(key, str) and key and re.fullmatch(r"(?:[a-f0-9]{2}:){5}[a-f0-9]{2}", mac)):
            continue
        packet = f"XB1 {mac} {secrets.token_hex(16)}".encode()
        prefix = packet + b" " + LOCAL.encode()
        expected = prefix + b" " + hmac.new(key.encode(), prefix, hashlib.sha256).hexdigest().encode()
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(1.5)
            sock.connect((LOCAL, 38088))
            sock.send(packet)
            return hmac.compare_digest(sock.recv(512), expected)
    return False


CHECKS = {
    "伴学判题 8092": (lambda: check_json(8092, "/api/health", "service", "xiaoban"), "svc-8092.log"),
    "家长页与课程 8088": (check_gateway, "svc-8088.log"),
    "学习记录 8096 和网页转发": (check_knowledge, "svc-8096.log / svc-8088.log"),
    "语音合成 8095": (check_tts, "cosyvoice3.log"),
    "语音服务 8000": (lambda: get(8000, "/").strip() == "Server is running", "svc-8000.log"),
    "设备地址 8003": (lambda: "ws://127.0.0.1:8000/xiaozhi/v1/" in get(8003, "/xiaozhi/ota/"), "svc-8000.log"),
    "本机发现签名 UDP 38088": (check_discovery, "svc-8088.log 和设备绑定"),
}


def probe(check):
    try:
        return check()
    except (HTTPException, OSError, ValueError):
        return False


def diagnose(wait=0):
    deadline = time.monotonic() + wait
    with ThreadPoolExecutor(max_workers=len(CHECKS)) as pool:
        while True:
            results = dict(zip(CHECKS, pool.map(probe, (c for c, _ in CHECKS.values()))))
            if all(results.values()) or time.monotonic() >= deadline:
                break
            time.sleep(2)
    for name, ok in results.items():
        print(f"[正常] {name}" if ok else f"[异常] {name}，请检查 {CHECKS[name][1]}")
    if all(results.values()):
        print("本机检查通过。请让设备和电脑连接同一热点，下拉查看连接延迟，再呼叫小伴。")
        print("家长选课  http://127.0.0.1:8088/xiaoban/")
        return 0
    print(f"日志目录 {ROOT / 'logs'}")
    return 1


def control(action):
    if action == "check":
        return diagnose()
    if action not in ("start", "stop"):
        return 2
    print("正在开启服务，首次加载语音模型可能需要两分钟。" if action == "start" else "正在关闭小伴服务。", flush=True)
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "RemoteSigned", "-File",
         str(SCRIPTS / "xiaoban_services.ps1"), action], cwd=ROOT,
    )
    if action == "start":
        status = diagnose(0 if result.returncode else 60)
        return result.returncode or status
    return result.returncode


def main():
    if len(sys.argv) > 1:
        return control(sys.argv[1])
    print("小伴本地后端")
    choices = {"0": "start", "1": "stop", "3": "check"}
    while True:
        print("\n0  开启或补齐服务\n1  关闭后端\n2  查看实时监视\n3  检查演示环境\nQ  退出菜单")
        try:
            choice = input("请输入选项：").strip().lower()
        except (EOFError, KeyboardInterrupt):
            return 0
        if choice == "q":
            return 0
        try:
            if choice == "2":
                runpy.run_path(str(SCRIPTS / "xiaoban-monitor.py"), run_name="__main__")
            elif choice in choices:
                if control(choices[choice]):
                    print("未全部完成，请查看上方提示。")
            else:
                print("请输入 0、1、2、3 或 Q。")
        except (KeyboardInterrupt, OSError) as exc:
            print(f"操作中断。{exc}")


if __name__ == "__main__":
    raise SystemExit(main())
