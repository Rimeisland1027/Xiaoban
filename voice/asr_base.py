import os
import io
import wave
import uuid
import json
import time
import queue
import shutil
import asyncio
import tempfile
import traceback
import threading

from abc import ABC, abstractmethod
from config.logger import setup_logging
from core.providers.asr.dto.dto import InterfaceType
from core.handle.receiveAudioHandle import startToChat
from core.providers.asr.completeness import answer_looks_complete, silence_deadline, strip_command, turn_complete
from core.handle.reportHandle import enqueue_asr_report
from core.utils.util import remove_punctuation_and_length
from core.utils.voiceprint_provider import SpeakerIdentification
from core.handle.receiveAudioHandle import handleAudioMessage
from typing import Optional, Tuple, List, NamedTuple, TYPE_CHECKING


if TYPE_CHECKING:
    from core.connection import ConnectionHandler

TAG = __name__
logger = setup_logging()
PCM_BYTES_PER_MS = 32  # 16 kHz, mono, signed 16-bit PCM
MIN_AUTO_TURN_MS = 100


async def turn_state(conn, state):
    try:
        await conn.websocket.send(json.dumps(dict(type="tutor", state=state)))
    except Exception:
        pass


def turn_log(conn, **data):
    from pathlib import Path
    try:
        with Path("tmp/smart-turn.jsonl").open("a", encoding="utf8") as f:
            print(json.dumps(dict(qid=conn.tutor_qid, at=time.time(), **data),ensure_ascii=False),file=f)
    except OSError:
        logger.bind(tag=TAG).warning("turn log unavailable")


class ASRProviderBase(ABC):
    def __init__(self):
        pass

    # 打开音频通道
    async def open_audio_channels(self, conn: "ConnectionHandler"):
        conn.asr_priority_thread = threading.Thread(
            target=self.asr_text_priority_thread, args=(conn,), daemon=True
        )
        conn.asr_priority_thread.start()

    # 有序处理ASR音频
    def asr_text_priority_thread(self, conn: "ConnectionHandler"):
        while not conn.stop_event.is_set():
            try:
                message = conn.asr_audio_queue.get(timeout=1)
                future = asyncio.run_coroutine_threadsafe(
                    handleAudioMessage(conn, message),
                    conn.loop,
                )
                future.result()
            except queue.Empty:
                continue
            except Exception as e:
                logger.bind(tag=TAG).error(
                    f"处理ASR文本失败: {str(e)}, 类型: {type(e).__name__}, 堆栈: {traceback.format_exc()}"
                )
                continue

    # 接收音频
    async def receive_audio(self, conn: "ConnectionHandler", pcm_frame, audio_have_voice):
        if conn.client_listen_mode == "manual":
            # 手动模式：缓存音频用于ASR识别
            conn.asr_audio.append(pcm_frame)
        else:
            # 自动/实时模式：使用VAD检测
            conn.asr_audio.append(pcm_frame)

            # 如果没有语音，且之前也没有声音，缓存部分音频
            policy = getattr(conn,'listen_policy',None) if conn.client_listen_mode=='auto' and getattr(conn,'tutor_stage',None) in ('review','debug') else None
            if policy and getattr(conn,'turn_reason','')=='first_timeout':
                conn.reset_audio_states()
                turn_log(conn, reason='first_timeout', duration=policy['first'])
                if getattr(conn,'idle_reminded',None)!=conn.tutor_qid:
                    conn.idle_reminded=conn.tutor_qid
                    from core.handle.tutorFlow import _speak
                    await _speak(conn, "慢慢想，准备好了再说。", getattr(conn,'last_prompt',None))
                return
            if not audio_have_voice and not conn.client_have_voice:
                conn.asr_audio = conn.asr_audio[-10:]
                return

            # Snapshot the audio before yielding. Later frames may already contain
            # the next word by the time the recognizer acquires its lock.
            if getattr(conn, "vad_probe_due", False):
                conn.vad_probe_due = False
                pending_audio = b"".join(conn.asr_audio)
                if len(pending_audio) >= PCM_BYTES_PER_MS * 400:
                    epoch = getattr(conn, "vad_probe_epoch", 0)
                    conn.vad_probe_task = asyncio.create_task(
                        self._probe_turn_end(conn, pending_audio, epoch)
                    )
                else:
                    # 音频太短不值得探测：本轮直接按原阈值收尾
                    conn.vad_probe_pending = False

            # 自动模式下通过VAD检测到语音停止时触发识别
            if conn.asr.interface_type != InterfaceType.STREAM and conn.client_voice_stop:
                pcm_bytes = b"".join(conn.asr_audio)
                cache = getattr(conn,'turn_cached',None) if policy else None
                end = cache[0] if cache else 0
                if policy:
                    conn.turn_logger=turn_log
                    conn.idle_reminded=None
                    stats=dict(duration=conn.turn_samples//16, silence=conn.vad_silence_samples//16,
                               reason=conn.turn_reason or 'silence', kind=policy['kind'])
                    if cache and cache[2] == conn.vad_probe_epoch: end=len(pcm_bytes)
                    await turn_state(conn,'thinking')
                conn.reset_audio_states()
                pcm_ms = len(pcm_bytes) // PCM_BYTES_PER_MS
                if pcm_ms >= MIN_AUTO_TURN_MS:
                    logger.bind(tag=TAG).debug(f"ASR endpoint: {pcm_ms}ms PCM")
                    if policy:
                        await self.handle_voice_stop(conn,[pcm_bytes],(policy,cache,end,stats))
                    else:
                        await self.handle_voice_stop(conn,[pcm_bytes])

    async def _probe_turn_end(
        self,
        conn: "ConnectionHandler",
        pcm_bytes: bytes,
        epoch: int,
    ):
        policy = getattr(conn,'listen_policy',None)
        old = getattr(conn,'turn_cached',None)
        started = time.monotonic()
        try:
            if epoch != conn.vad_probe_epoch:
                return
            if policy and policy['check']>=800:
                await turn_state(conn,'checking')
            # A brief pause may split a single word. Re-read short utterances
            # together rather than irrevocably committing a phoneme or number.
            if policy and policy['kind'] in ('single','reading','choice','math','english') and len(pcm_bytes)<=8000*PCM_BYTES_PER_MS:
                old = None
            offset = old[0] if old else 0
            hint = 'en' if not policy or policy['kind']=='english' else 'zh'
            if policy and policy['kind'] in ('choice','math','aloud') and getattr(conn,'tutor_answer_mode',None)!='chinese_character_choice':
                hint = None
            # Remove only confirmed trailing silence. Do not trim either end of
            # the original utterance used for reports or speaker verification.
            trim_ms = max(0, policy['check']-240) if policy else 0
            end = max(offset+400*PCM_BYTES_PER_MS, len(pcm_bytes)-trim_ms*PCM_BYTES_PER_MS)
            async with self._turn_lock():
                if epoch != conn.vad_probe_epoch:
                    return
                result,_ = await self.speech_to_text_wrapper([pcm_bytes[offset:end]],conn.session_id,language_hint=hint)
            if epoch != conn.vad_probe_epoch or result is None: return
            text = result.get('content','') if isinstance(result,dict) else result
            if old and policy and strip_command(text,policy)[1] and not strip_command(text,policy)[0]:
                text = old[1] + '我说完了'
            elif old:
                text = old[1].rstrip('。！？!，,. ') + (' ' if hint=='en' else '，') + text
            if policy:
                done,why=turn_complete(text,policy)
                conn.turn_cached=(len(pcm_bytes),text,epoch,(old[3] if old else 0)+round((time.monotonic()-started)*1000))
                conn.turn_deadline=silence_deadline(policy,done,why)
                conn.turn_reason=why if done else 'extended_'+why
                if conn.vad_silence_samples < conn.turn_deadline*16 and (not done or policy['check']>=800):
                    await turn_state(conn,'listening')
            else:
                done,_=answer_looks_complete(text,'english')
                conn.vad_probe_extend=not done
                conn.client_voice_stop=done
        except Exception as exc:
            logger.bind(tag=TAG).warning(f"Probe failed: {exc}")
        finally:
            if epoch==conn.vad_probe_epoch:
                conn.vad_probe_pending=False

    def _turn_lock(self):
        if not hasattr(self,'turn_lock'):
            self.turn_lock=asyncio.Lock()
        return self.turn_lock

    # 处理语音停止
    async def handle_voice_stop(self, conn: "ConnectionHandler", asr_audio_task: List[bytes], turn=None):
        """并行处理ASR和声纹识别"""
        try:
            total_start_time = time.monotonic()

            # 数据已经是PCM直接使用
            pcm_data = asr_audio_task
            combined_pcm_data = b"".join(pcm_data)

            # 预先准备WAV数据
            wav_data = None
            if conn.voiceprint_provider and combined_pcm_data:
                wav_data = self._pcm_to_wav(combined_pcm_data)

            # 生字读音题和汉字选项题使用本轮中文提示，不修改共享识别器配置。
            chinese_character_answer = (
                getattr(conn, "tutor_stage", None) in ("review", "debug")
                and getattr(conn, "tutor_answer_mode", None) in ("reading", "chinese_character_choice")
            )
            async def recognize():
                if not turn:
                    return await self.speech_to_text_wrapper(asr_audio_task,conn.session_id,language_hint="zh" if chinese_character_answer else None)
                policy, cache, offset, stats = turn
                merged = cache[1] if cache else ''
                if offset<len(combined_pcm_data):
                    async with self._turn_lock():
                        last,_=await self.speech_to_text_wrapper([combined_pcm_data[offset:]],conn.session_id,
                            language_hint="zh" if chinese_character_answer else None)
                    tail=last.get('content','') if isinstance(last,dict) else last or ''
                    if cache and strip_command(tail,policy)[1] and not strip_command(tail,policy)[0]:
                        stats['reason']='submit'
                    elif tail:
                        merged = merged.rstrip('。！？!，,. ') + (' ' if policy['kind']=='english' else '，') + tail if merged else tail
                merged,submit=strip_command(merged,policy)
                if submit: stats['reason']='submit'
                turn_log(conn,**stats,text=merged,asr_ms=round((time.monotonic()-total_start_time)*1000)+(cache[3] if cache else 0))
                return merged,None
            asr_task = recognize()

            if conn.voiceprint_provider and wav_data:
                voiceprint_task = conn.voiceprint_provider.identify_speaker_detail(
                    wav_data, conn.session_id
                )
                # 并发等待两个结果
                asr_result, voiceprint_result = await asyncio.gather(
                    asr_task, voiceprint_task, return_exceptions=True
                )
            else:
                asr_result = await asr_task
                voiceprint_result = None

            # 记录识别结果 - 检查是否为异常
            if isinstance(asr_result, Exception):
                logger.bind(tag=TAG).error(f"ASR识别失败: {asr_result}")
                raw_text = ""
            else:
                raw_text, _ = asr_result

            speaker_name = ""
            if isinstance(voiceprint_result, Exception):
                logger.bind(tag=TAG).error(f"声纹识别失败: {voiceprint_result}")
            elif voiceprint_result is not None:
                speaker_name = voiceprint_result.name or ""

            # 判断 ASR 结果类型
            if isinstance(raw_text, dict):
                # FunASR 返回的 dict 格式
                if speaker_name:
                    raw_text["speaker"] = speaker_name

                # 记录识别结果
                if raw_text.get("language"):
                    logger.bind(tag=TAG).info(f"识别语言: {raw_text['language']}")
                if raw_text.get("emotion"):
                    logger.bind(tag=TAG).info(f"识别情绪: {raw_text['emotion']}")
                if raw_text.get("content"):
                    logger.bind(tag=TAG).info(f"识别文本: {raw_text['content']}")
                if speaker_name:
                    logger.bind(tag=TAG).info(f"识别说话人: {speaker_name}")

                # 转换为 JSON 字符串用于下游
                enhanced_text = json.dumps(raw_text, ensure_ascii=False)
                content_for_length_check = raw_text.get("content", "")
            else:
                # 其他 ASR 返回的纯文本
                if raw_text:
                    logger.bind(tag=TAG).info(f"识别文本: {raw_text}")
                if speaker_name:
                    logger.bind(tag=TAG).info(f"识别说话人: {speaker_name}")

                # 构建包含说话人信息的JSON字符串
                enhanced_text = self._build_enhanced_text(raw_text, speaker_name)
                content_for_length_check = raw_text

            # 性能监控
            total_time = time.monotonic() - total_start_time
            logger.bind(tag=TAG).debug(f"总处理耗时: {total_time:.3f}s")

            # 检查文本长度
            text_len, _ = remove_punctuation_and_length(content_for_length_check or "")
            self.stop_ws_connection()

            if not text_len and getattr(conn, "tutor_stage", None) in ("review", "debug"):
                from core.handle.tutorFlow import tutor_handle

                await tutor_handle(conn, "")
                return

            if text_len > 0:
                # 本轮声纹身份快照，随调用链供 MCP 接入点工具使用
                speaker = (
                    voiceprint_result
                    if isinstance(voiceprint_result, SpeakerIdentification)
                    else None
                )
                audio_snapshot = asr_audio_task.copy()
                enqueue_asr_report(conn, enhanced_text, audio_snapshot)
                # 使用自定义模块进行上报
                await startToChat(conn, enhanced_text, speaker=speaker)
        except Exception as e:
            logger.bind(tag=TAG).error(f"处理语音停止失败: {e}")
            import traceback

            logger.bind(tag=TAG).debug(f"异常详情: {traceback.format_exc()}")

    def _build_enhanced_text(self, text: str, speaker_name: Optional[str]) -> str:
        """构建包含说话人信息的文本（仅用于纯文本ASR）"""
        if speaker_name and speaker_name.strip():
            return json.dumps(
                {"speaker": speaker_name, "content": text}, ensure_ascii=False
            )
        else:
            return text

    def _pcm_to_wav(self, pcm_data: bytes) -> bytes:
        """将PCM数据转换为WAV格式"""
        if len(pcm_data) == 0:
            logger.bind(tag=TAG).warning("PCM数据为空，无法转换WAV")
            return b""

        # 确保数据长度是偶数（16位音频）
        if len(pcm_data) % 2 != 0:
            pcm_data = pcm_data[:-1]

        # 创建WAV文件头
        wav_buffer = io.BytesIO()
        try:
            with wave.open(wav_buffer, "wb") as wav_file:
                wav_file.setnchannels(1)  # 单声道
                wav_file.setsampwidth(2)  # 16位
                wav_file.setframerate(16000)  # 16kHz采样率
                wav_file.writeframes(pcm_data)

            wav_buffer.seek(0)
            wav_data = wav_buffer.read()

            return wav_data
        except Exception as e:
            logger.bind(tag=TAG).error(f"WAV转换失败: {e}")
            return b""

    def stop_ws_connection(self):
        pass

    async def close(self):
        pass

    class AudioArtifacts(NamedTuple):
        pcm_frames: List[bytes]
        """PCM音频帧列表"""
        pcm_bytes: bytes
        """合并后的PCM音频字节数据"""
        file_path: Optional[str]
        """WAV文件路径"""
        temp_path: Optional[str]
        """临时WAV文件路径"""
        language_hint: Optional[str] = None
        """当前答题轮次的语种提示"""

    def get_current_artifacts(self) -> Optional["ASRProviderBase.AudioArtifacts"]:
        return self._current_artifacts

    def requires_file(self) -> bool:
        """是否需要文件输入"""
        return False

    def prefers_temp_file(self) -> bool:
        """是否优先使用临时文件"""
        return False

    def build_temp_file(self, pcm_bytes: bytes) -> Optional[str]:
        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
                temp_path = temp_file.name
            with wave.open(temp_path, "wb") as wav_file:
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)
                wav_file.setframerate(16000)
                wav_file.writeframes(pcm_bytes)
            return temp_path
        except Exception as e:
            logger.bind(tag=TAG).error(f"临时音频文件生成失败: {e}")
            return None

    def save_audio_to_file(self, pcm_data: List[bytes], session_id: str) -> str:
        """PCM数据保存为WAV文件"""
        module_name = __name__.split(".")[-1]
        file_name = f"asr_{module_name}_{session_id}_{uuid.uuid4()}.wav"
        file_path = os.path.join(self.output_dir, file_name)

        with wave.open(file_path, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)  # 2 bytes = 16-bit
            wf.setframerate(16000)
            wf.writeframes(b"".join(pcm_data))

        return file_path

    async def speech_to_text_wrapper(
        self, pcm_data: List[bytes], session_id: str, *, language_hint: Optional[str] = None
    ) -> Tuple[Optional[str], Optional[str]]:
        file_path = None
        temp_path = None
        try:
            combined_pcm_data = b"".join(pcm_data)

            free_space = shutil.disk_usage(self.output_dir).free
            if free_space < len(combined_pcm_data) * 2:
                raise OSError("磁盘空间不足")

            if self.requires_file() and self.prefers_temp_file():
                temp_path = self.build_temp_file(combined_pcm_data)

            if (hasattr(self, "delete_audio_file") and not self.delete_audio_file) or (
                self.requires_file() and not self.prefers_temp_file()
            ):
                file_path = self.save_audio_to_file(pcm_data, session_id)

            if len(combined_pcm_data) == 0:
                artifacts = None
            else:
                artifacts = ASRProviderBase.AudioArtifacts(
                    pcm_frames=pcm_data,
                    pcm_bytes=combined_pcm_data,
                    file_path=file_path,
                    temp_path=temp_path,
                    language_hint=language_hint,
                )

            text, _ = await self.speech_to_text(
                pcm_data, session_id, artifacts
            )
            return text, file_path
        except OSError as e:
            logger.bind(tag=TAG).error(f"文件操作错误: {e}")
            return None, None
        except Exception as e:
            logger.bind(tag=TAG).error(f"语音识别失败: {e}")
            return None, None
        finally:
            try:
                if temp_path and os.path.exists(temp_path):
                    os.unlink(temp_path)
                if (
                    hasattr(self, "delete_audio_file")
                    and self.delete_audio_file
                    and file_path
                    and os.path.exists(file_path)
                ):
                    os.remove(file_path)
            except Exception as e:
                logger.bind(tag=TAG).error(f"文件清理失败: {e}")

    @abstractmethod
    async def speech_to_text(
        self,
        opus_data: List[bytes],
        session_id: str,
        artifacts: Optional[AudioArtifacts] = None,
    ) -> Tuple[Optional[str], Optional[str]]:
        """将语音数据转换为文本

        :param opus_data: 输入的Opus音频数据
        :param session_id: 会话ID
        :param artifacts: 音频工件，包含PCM数据、文件路径等
        :return: 识别结果文本和文件路径（如果有）
        """
        pass
