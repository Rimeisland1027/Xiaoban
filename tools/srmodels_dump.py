#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
srmodels_dump.py —— ESP-SR 模型包（srmodels.bin / model 分区）逆向解析工具

用途：
    1. 列出一个 srmodels.bin（或从板子上 dump 出来的 model 分区）里到底打包了哪些模型；
    2. 打印每个模型的 _MODEL_INFO_ 原文，并按 esp-sr 真实解析规则（get_wake_words_from_info）
       还原出固件运行时上报的“唤醒词”字符串；
    3. 明确指出该唤醒词只是标签，声学目标由 wn9_data/wn9_index（量化 CNN 权重）决定。

包格式（来自 esp-sr/model/pack_model.py 的 pack_models 文档字符串）：
    struct model_pack_t {
        int           model_num;
        model_info_t  model_info[model_num];
        // 之后按 model_info 里的 start/len 依次排布各成员文件
    };
    struct model_info_t {
        char model_name[32];
        int  file_number;
        struct { char file_name[32]; int start; int len; } files[file_number];
    };

唤醒词解析规则（来自 esp-sr/src/model_path.c: get_wake_words_from_info）：
    _MODEL_INFO_ 按 '_' 切分，取第 3、7、11…（i % 4 == 3）个 token 作为唤醒词，
    多个之间用 ';' 拼接。所以
        wakenet9l_tts1h8_你好小智_3_0.631_0.635
    的第 3 个 token 就是 “你好小智”。

用法：
    python srmodels_dump.py <srmodels.bin>
    python srmodels_dump.py <model_part.bin> --raw      # 带垃圾/填充的整分区
"""
import argparse
import struct
import sys


def u32(b, off):
    return struct.unpack_from('<i', b, off)[0]


def cstr(b, off, n):
    raw = b[off:off + n]
    raw = raw.split(b'\x00', 1)[0]
    try:
        return raw.decode('utf-8')
    except UnicodeDecodeError:
        return raw.decode('utf-8', 'replace')


def wake_words_from_info(info: str) -> list:
    """完全复刻 esp-sr get_wake_words_from_info 的取词逻辑"""
    words = []
    tokens = info.split('_')
    # C 代码里 i 从 1 开始计数，i % 4 == 3 时取词 => Python 下标 2, 6, 10 ...
    for idx, tok in enumerate(tokens, start=1):
        if idx % 4 == 3:
            words.append(tok)
    return words


def parse_at(b, base):
    """在 base 处尝试解析一个 model_pack_t，失败返回 None"""
    if base + 4 > len(b):
        return None
    model_num = u32(b, base)
    if not (1 <= model_num <= 32):
        return None
    off = base + 4
    infos = []
    total_hdr = 4
    for _ in range(model_num):
        if off + 36 > len(b):
            return None
        name = cstr(b, off, 32)
        file_num = u32(b, off + 32)
        if not (0 <= file_num <= 16):
            return None
        off += 36
        files = []
        for _ in range(file_num):
            if off + 40 > len(b):
                return None
            fname = cstr(b, off, 32)
            start = u32(b, off + 32)
            length = u32(b, off + 36)
            off += 40
            files.append((fname, start, length))
        infos.append((name, files))
        total_hdr += 36 + 40 * file_num
    return {'model_num': model_num, 'infos': infos, 'header_len': total_hdr}


def try_parse(b, raw):
    candidates = [0] if not raw else list(range(0, min(len(b), 0x2000), 4))
    for base in candidates:
        r = parse_at(b, base)
        if not r:
            continue
        ok = True
        for name, files in r['infos']:
            if not name or '/' in name:
                ok = False
                break
            for fname, start, length in files:
                if start < 0 or length < 0 or start + length > len(b):
                    ok = False
                    break
            if not ok:
                break
        if ok:
            r['base'] = base
            return r
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('path')
    ap.add_argument('--raw', action='store_true', help='分区镜像（前面可能有其它内容）')
    args = ap.parse_args()

    with open(args.path, 'rb') as f:
        b = f.read()

    print('file      : %s' % args.path)
    print('size      : %d bytes (0x%X)' % (len(b), len(b)))

    r = try_parse(b, args.raw)
    if not r:
        print('\n[!] 未能在该文件中解析出 model_pack_t 结构。')
        print('    如果是整片 flash dump，请先用 esptool 按分区表切出 model 分区，或加 --raw 重试。')
        return 1

    print('pack base : 0x%X, model_num=%d, header_len=%d' % (r['base'], r['model_num'], r['header_len']))
    print('')
    for idx, (name, files) in enumerate(r['infos'], start=1):
        print('=== model #%d: %s ===' % (idx, name))
        info = None
        for fname, start, length in files:
            print('    %-16s off=0x%-8X len=%-9d' % (fname, start, length))
            if fname == '_MODEL_INFO_':
                info = b[start:start + length].decode('utf-8', 'replace').strip()
        if info:
            print('    _MODEL_INFO_   : %r' % info)
            words = wake_words_from_info(info)
            if words:
                print('    -> 上报唤醒词  : %s' % ' | '.join(words))
                if name.startswith('wn9'):
                    print('    -> 说明        : 该字符串仅用于显示/上报；声学目标固化在 %s 的权重里'
                          % name)
        print('')

    wn9 = [n for n, _ in r['infos'] if n.startswith('wn9')]
    print('小结: wn9 模型 %d 个 %s；esp-sr 运行时按 "wn9" 前缀扫描并按打包顺序取最后一个' % (len(wn9), wn9))
    return 0


if __name__ == '__main__':
    sys.exit(main())
