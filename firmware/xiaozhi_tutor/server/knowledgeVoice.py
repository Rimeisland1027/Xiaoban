"""Optional local formal review client for the Xiaozhi voice process."""
import asyncio
import base64
import hashlib
import hmac
import json
import os
import re
from pathlib import Path
import time
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8096/api/knowledge/v1/device"
OPEN = urllib.request.build_opener(urllib.request.ProxyHandler({}))
PROOF_HEADER = "x-xiaoban-proof"
PROOF_VERSION = "v1"
PROOF_CONTEXT = "xiaoban-kg-v1"
PROOF_WINDOW = 300
PROOF_MIN_BYTES = 16
PROOF_CACHE_LIMIT = 1024
# signature -> expiry; a proof opens one connection so a captured header cannot be replayed
_USED_PROOFS = {}


def _header(headers, name):
    if name in headers:
        return headers[name]
    return next((value for key, value in headers.items() if key.lower() == name), None)


def _proof_key(secret):
    key = base64.urlsafe_b64decode(secret + "=" * (-len(secret) % 4))
    if len(key) < PROOF_MIN_BYTES:
        raise ValueError("device proof is too short")
    return key


def proof_signature(secret, device, client, issued):
    """Wire form of the operator-issued device proof; the firmware computes the same."""
    message = f"{PROOF_CONTEXT}|{device}|{client}|{issued}".encode("utf-8")
    signature = hmac.new(_proof_key(secret), message, "sha256").digest()
    return base64.urlsafe_b64encode(signature).decode("utf-8").rstrip("=")


def verify_proof(binding, headers, device, client, now=None, clock_offset=0):
    """Return (signature, issued) for a valid proof, or None when it does not hold."""
    secret = binding.get("proof") if isinstance(binding, dict) else None
    value = _header(headers, PROOF_HEADER)
    if not isinstance(secret, str) or not secret or not isinstance(value, str):
        return None
    try:
        version, issued, signature = value.split(".")
        issued = int(issued)
        if version != PROOF_VERSION or len(signature) != 43:
            return None
        current = time.time() if now is None else now
        # Legacy firmware adds the OTA timezone to Unix time. Verify the
        # signature over the wire value and use UTC for expiry/replay tracking.
        normalized = min((issued, issued - clock_offset), key=lambda stamp: abs(current - stamp))
        if abs(current - normalized) > PROOF_WINDOW:
            return None
        expected = proof_signature(secret, device, client, issued)
        # compare_digest rejects non-ASCII strings by raising, so keep it guarded.
        if not hmac.compare_digest(signature.encode("ascii"), expected.encode("ascii")):
            return None
    except (TypeError, ValueError, UnicodeError):
        return None
    return signature, normalized


def _claim_proof(signature, issued):
    """Spend a proof once; the validity window bounds how long the spend matters."""
    now = time.time()
    for key, expiry in list(_USED_PROOFS.items()):
        if expiry < now:
            del _USED_PROOFS[key]
    if signature in _USED_PROOFS:
        return False
    if len(_USED_PROOFS) >= PROOF_CACHE_LIMIT:
        return False  # never evict a still-valid spend; refuse instead
    _USED_PROOFS[signature] = issued + PROOF_WINDOW
    return True


def _entry_digest(binding):
    return hashlib.sha256(
        json.dumps(binding, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def device_token(conn, path, now=None):
    """Borrow the trusted 8096 credential only for a connection that proves possession.

    The OTA signature cannot identify a device on its own: the OTA endpoint mints it
    for whatever device-id/client-id the requester claims. The operator-issued proof
    is therefore the real gate, and the WebSocket token is checked on top when the
    server actually enforces it. The result is cached per connection and carries a
    digest of this device's entry, so editing an entry revokes it on the next turn.
    """
    headers = conn.headers or {}
    device = _header(headers, "device-id")
    client = _header(headers, "client-id")
    bearer = _header(headers, "authorization") or ""
    if not device or not client:
        return None
    try:
        binding = json.loads(Path(path).read_text(encoding="utf-8")).get(device)
    except (OSError, ValueError, AttributeError):
        return None
    identity = (device, client, str(path))
    digest = _entry_digest(binding) if isinstance(binding, dict) else None
    proven = getattr(conn, "kg_proven", None)
    if digest and proven and proven[0] == identity and proven[2] == digest:
        return proven[1]
    if getattr(conn.server, "auth_enable", True):
        auth = getattr(conn.server, "auth", None)
        if auth is None or not bearer.startswith("Bearer "):
            return None
        if not auth.verify_token(bearer[7:], client, device):
            return None
    if (not isinstance(binding, dict) or binding.get("client_id") != client
            or not isinstance(binding.get("token"), str) or not binding["token"]):
        return None
    config = getattr(conn, "config", {})
    offset = config.get("server", {}).get("timezone_offset", 8) * 3600
    proof = verify_proof(binding, headers, device, client, now, offset)
    if proof is None:
        supplied = _header(headers, PROOF_HEADER)
        detail = "proof missing or malformed"
        if isinstance(supplied, str):
            fields = supplied.split(".")
            if len(fields) == 3 and fields[1].isdigit():
                current = time.time() if now is None else now
                raw_skew = current - int(fields[1])
                skew = round(min((raw_skew, raw_skew + offset), key=abs))
                detail = (f"clock skew {skew}s" if abs(skew) > PROOF_WINDOW else
                          "proof signature or format mismatch")
        logger = getattr(conn, "logger", None)
        if logger:
            logger.bind(tag=__name__).warning(f"Knowledge device authorization: {detail}")
        return None
    # This connection may re-verify after its entry changed without spending a second time.
    if getattr(conn, "kg_proof_claim", None) != proof[0] and not _claim_proof(*proof):
        logger = getattr(conn, "logger", None)
        if logger:
            logger.bind(tag=__name__).warning("Knowledge device authorization: proof already used")
        return None
    conn.kg_proof_claim = proof[0]
    conn.kg_proven = identity, binding["token"], _entry_digest(binding)
    return binding["token"]


def request(token, route, data=None):
    body = json.dumps(data, ensure_ascii=False).encode() if data is not None else None
    req = urllib.request.Request(BASE + route, data=body, headers={
        "Content-Type": "application/json", "Authorization": "Bearer " + token})
    with OPEN.open(req, timeout=15 if route=="/answer" else 4) as response:
        return json.load(response)


_remind_after = {}


async def _badge(conn, caption):
    if getattr(conn, "websocket", None):
        await conn.websocket.send(json.dumps({"type":"tutor", "state":"daily:"+caption},
                                             ensure_ascii=False))


async def _invite(conn, path, flow):
    """Read only. Do not interrupt normal greetings if the planner is offline."""
    token = device_token(conn, path)
    if not token or time.monotonic() < _remind_after.get(token, 0):
        return False
    try:
        plan = await asyncio.wait_for(asyncio.to_thread(request, token, "/course",
                                                       {"mode":"preview"}), 1.5)
        if plan.get("unselected"):
            plan = await asyncio.wait_for(asyncio.to_thread(request, token, "/daily",
                                                           {"action":"preview"}), 1.5)
        if not plan.get("offer"):
            return False
        for _ in range(30):
            if getattr(conn, "tts", None):
                break
            await asyncio.sleep(.1)
        if not getattr(conn, "tts", None):
            return False
        await _badge(conn, "继续复习" if plan.get("resume") else
                     (f"待复习 {plan['due']} 项" if plan['due'] else "今日新课"))
        if not await flow._speak(conn, "你好！"+plan["invite"], plan["invite"]):
            await _badge(conn, "")
            return False
        now = time.monotonic()
        conn.daily_offer = (plan["offer"], now + 45)
        _remind_after[token] = now + 1800
        return True
    except (OSError, ValueError, asyncio.TimeoutError):
        return False


async def handle(conn, text, flow):
    config_path = os.environ.get("XIAOBAN_KG_BINDINGS")
    stage = getattr(conn, "tutor_stage", None)
    bound = getattr(conn, "kg_active", False) and stage in ("confirm", "review")
    phrase = flow.re.sub(r"[\s，。、？！,.?!]", "", text or "")
    command = phrase.removesuffix("吧")
    offer = None
    restart = False
    checking = False
    pending = getattr(conn,'daily_offer',None) if not stage else None
    confirm = getattr(conn,'restart_offer',None)
    again = bool(re.fullmatch(r'(?:我想|我要|我们|那就|那|请)?(?:这节课|这课|复习)?(?:从头开始|从头来|从头|重头开始|从第一题开始|重新开始|重新来|重来|重新)(?:复习|练习|练|做|来)?(?:一遍|一次)?',command))
    explicit = again and ('复习' in command or '第一题' in command or '这课' in command or '这节课' in command)
    daily = command in ("开始今日复习","今日复习","开始今天的复习","今天复习什么","今天我要复习什么","今天要复习什么")
    mode = {"只学新课":"new","复习错题":"wrong","开始复习":"mixed","继续复习":"mixed"}.get(command)
    yes = command in ("好","好的","好啊","好呀","可以","开始","是","是的","对","对的","确认","行","来","嗯","要")
    no = command in ("不了","不要","不","不用","不用了","不想","等会儿","等一下","等会","稍后","晚点","先不复习","不复习","下次","取消","结束复习","退出复习","暂停复习")
    resume = command in ("继续","接着练","接着来","继续练","继续复习","从上次开始","接着复习","开始复习")
    now=time.monotonic()
    if bound and stage=="review" and not confirm and resume:
        await flow._speak(conn,'好，继续刚才这道题。')
        return True
    if bound and stage=="confirm" and again:
        await flow._speak(conn,'先确认当前课时，再说从头开始。')
        return True
    if confirm:
        conn.restart_offer=None
        if now>confirm[1]:
            await flow._speak(conn,"确认已经过期，进度没变。请再说一次开始复习。")
            return True
        if command in ('确认重来','确认重新开始','确定重来','确认','确定'):
            offer=confirm[0]
            restart=True
        elif resume:
            mode='mixed'
            offer=confirm[0]
        elif no:
            if not bound or command not in ('退出复习','暂停复习','结束复习'):
                await flow._speak(conn,'好，不重来，原来的进度保留。')
                return True
        else:
            conn.restart_offer=confirm
            await flow._speak(conn,'请说确认重来、继续复习，或者取消。')
            return True
    elif config_path and (bound or not stage):
        if pending:
            conn.daily_offer=None
            await _badge(conn,"")
        if again and (bound or pending or explicit):
            if pending and now>pending[1]:
                await flow._speak(conn,'刚才的邀请过期了，请再说开始复习。')
                return True
            if (pending and not pending[0].startswith('course:')) or (bound and
                    not conn.kg_sid.startswith('course-')):
                await flow._speak(conn,'当前练习不能整课重来。可以说继续复习，或先暂停。')
                return True
            checking=True
            offer=pending[0] if pending else None
        elif pending and now<=pending[1]:
            if yes or resume:
                offer=pending[0]
            elif no:
                message = ("好，进度留着。想练时说开始复习。" if pending[0].startswith(("resume-","course:"))
                           else "好，想练的时候，跟我说开始今日复习。")
                await flow._speak(conn,message)
                return True
            elif not daily and not mode and command not in flow.TUTOR_WORDS and command!='结束上次复习':
                if re.search('讲.*故事|听.*故事|聊聊天|聊天|天气|听歌|音乐|几点|笑话',command):
                    return False
                conn.daily_offer=pending
                await flow._speak(conn,'要继续复习吗？可以说继续、从头开始，或者先不复习。' if pending[0].startswith('course:') else '可以说继续，或者先不复习。')
                return True
        elif not stage and phrase in flow.WAKE_WORDS:
            return await _invite(conn, config_path, flow)
    daily = daily or bool(offer) or command == "结束上次复习"
    if not bound and (stage or not config_path or (not checking and not daily and not mode and command not in flow.TUTOR_WORDS)):
        return False
    lock = getattr(conn, "kg_lock", None)
    if lock is None:
        lock = conn.kg_lock = asyncio.Lock()
    # A second callback for the same listening window must not answer the next turn.
    observed = getattr(conn, "kg_turn", None), stage
    async with lock:
        if observed != (getattr(conn, "kg_turn", None), getattr(conn, "tutor_stage", None)):
            return True
        try:
            token = device_token(conn, config_path) if config_path else None
            if not token:
                if not bound and not (pending or confirm or checking):
                    return False
                await flow._speak(conn, "设备授权已失效，请重新连接。")
                return True
            async def call(route, data=None):
                return await asyncio.to_thread(request, token, route, data)

            if checking:
                data={'mode':'restart_check'}
                if bound:
                    data.update(session_id=conn.kg_sid,attempt_id=conn.kg_turn)
                if offer:
                    data['offer']=offer
                result=await call('/course',data)
                await flow._speak(conn,result.get('say') or '请先在网页上选择课时。')
                if result.get('offer'):
                    conn.restart_offer=(result['offer'],time.monotonic()+45)
                return True
            info = None
            if mode=="mixed" and not bound and not offer:
                info = await call("/session")
                if not info.get("web_course"):
                    mode = None
            course_offer = offer and offer.startswith("course:")
            if (mode and not offer and stage != "confirm") or course_offer:
                data = {"mode":"restart" if restart else "mixed","offer":offer} if course_offer else {"mode":mode}
                out = await call("/course", data)
                if out.get("unselected") and (restart or course_offer):
                    await flow._speak(conn,"选课已变化，请先在网页上选择课时。")
                    return True
                if out.get("unselected"):
                    active = (await call("/session"))["session"]
                    if not active:
                        await flow._speak(conn, "请先在网页上选择课时。")
                        return True
                    out = await call("/question", {"session_id":active["session_id"]})
                if not out.get("session_id"):
                    await flow._speak(conn, out["say"])
                    return True
                conn.kg_sid = out["session_id"]
            elif not bound and daily:
                if command == "结束上次复习":
                    active = (await call("/session"))["session"]
                    if active:
                        await call("/cancel", {"session_id":active["session_id"]})
                    await flow._speak(conn, "现在可以说开始今日复习了。")
                    return True
                data = {"action":"preview" if "什么" in command else "start"}
                if offer:
                    data["offer"] = offer
                if data["action"]=="preview":
                    out = await call("/course", {"mode":"preview"})
                    if out.get("unselected"):
                        out = await call("/daily",data)
                    if out.get("offer"):
                        conn.daily_offer = (out["offer"],time.monotonic()+45)
                else:
                    out = await call("/daily", data)
                if not out.get("session_id"):
                    await flow._speak(conn,out["say"])
                    return True
                conn.kg_sid = out["session_id"]
                await flow._speak_review_start(conn)
            elif not bound:
                active = (info or await call("/session"))["session"]
                if active:
                    conn.kg_sid = active["session_id"]
                    out = await call("/question", {"session_id": conn.kg_sid})
                else:
                    try:
                        pending = await call("/selection")
                    except urllib.error.HTTPError as exc:
                        if exc.code == 404:
                            return False
                        raise
                    conn.kg_selection = pending["selection_id"]
                    conn.kg_active = True
                    await flow._speak_review_start(conn)
                    await flow._ask_confirm(conn, f"今天复习{pending.get('lesson_title', pending['lesson_id'])}第{pending['period_no']}课时，对吗？")
                    return True
            elif phrase in flow.WAKE_WORDS or command in ("结束复习","退出复习","退出","暂停复习","停止复习","结束上次复习","不想背了","我不想背了","先不背了") or (stage == "confirm" and phrase in flow.NO_WORDS):
                if stage == "review":
                    route = "/cancel" if command=="结束上次复习" else "/pause"
                    await call(route, {"session_id": conn.kg_sid})
                    await _badge(conn, "")
                conn.kg_active = False
                conn.kg_pending = conn.kg_turn = conn.tutor_stage = None
                conn.tutor_qid = conn.tutor_book = conn.tutor_answer_mode = conn.listen_policy = None
                conn.single_reading = False
                await flow._speak(conn, "好，进度已保存。" if stage=="review" and command!="结束上次复习"
                                  else "好，这次复习先到这里。")
                return True
            elif stage == "confirm":
                if phrase not in flow.CONFIRM_YES:
                    await flow._speak(conn, "确认开始这节课吗？")
                    return True
                active = await call("/start", {"selection_id": conn.kg_selection})
                conn.kg_sid = active["session_id"]
                out = await call("/question", {"session_id": conn.kg_sid})
            else:
                if not getattr(conn, "kg_pending", None):
                    answer = text or ""
                    if command == "重复":
                        answer = "再说一遍"
                    elif command == "好难":
                        answer = "我不会"
                    conn.kg_pending = {"session_id": conn.kg_sid, "qid": conn.tutor_qid,
                                       "attempt_id": conn.kg_turn, "text": answer}
                turn_at = asyncio.get_running_loop().time()
                out = await call("/answer", conn.kg_pending)
                if getattr(conn, "turn_logger", None):
                    turn_log = conn.turn_logger
                    turn_log(conn, grade_ms=round((asyncio.get_running_loop().time()-turn_at)*1000))
            previous = getattr(conn, "tutor_qid", None)
            conn.kg_pending = None
            conn.kg_active = not out.get("done")
            conn.tutor_stage = "review" if conn.kg_active else None
            conn.kg_turn = out.get("attempt_id")
            conn.tutor_qid = out.get("qid")
            conn.tutor_book = out.get("book")
            conn.tutor_answer_mode = out.get("answer_mode")
            conn.listen_policy = out.get("listen_policy")
            shown = out.get("display_text") or out.get("card_chars") or out["say"]
            if conn.kg_sid.startswith("course-"):
                await _badge(conn, "本轮完成" if out.get("done") else f"复习 {out['index']}/{out['total']}")
            elif conn.kg_sid.startswith("daily-"):
                await _badge(conn, "本轮完成" if out.get("done") else f"今日复习 {out['index']}/{out['total']}")
            await flow._speak(conn, out["say"], shown,
                              split_feedback=bool(previous and previous != conn.tutor_qid))
            if out.get("done"):
                await conn.close()
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403, 404, 409):
                conn.kg_active = False
                conn.kg_pending = conn.kg_turn = conn.tutor_stage = None
                message = "复习状态已变化，请重新说开始复习。"
            else:
                message = "复习服务暂时没有响应，请再说一次。"
            await flow._speak(conn, message)
        except (OSError, ValueError):
            await flow._speak(conn, "复习服务暂时没有响应，请再说一次。")
        return True
