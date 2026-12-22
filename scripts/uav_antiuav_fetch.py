#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""UAV-Anti-UAV 稳健下载：Google Drive 直连、分块并发、断点续传、解压后删包。

用法:
  python uav_antiuav_fetch.py fetch --root E:\\Datasets_AntiUAV_RGB\\UAV-Anti-UAV
"""
import argparse
import json
import os
import shutil
import sys
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
import urllib3

urllib3.disable_warnings()

FILES = [
    {"name": "Train.zip", "id": "1PsS1nuxMY1dX3ryiFo3IB2WdJY04Lt1E"},
    {"name": "Test.zip", "id": "1j9sH4I2vdOCqP8iQXmTRZ9K_emW-FJN7"},
]
CHUNK = 16 * 1024 * 1024
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0 Safari/537.36'}
_lock = threading.Lock()


def probe_size(fid):
    s = requests.Session()
    s.headers.update(UA)
    s.verify = False
    r = s.get(url_of(fid), headers={'Range': 'bytes=0-0'}, timeout=(15, 40), verify=False)
    cr = r.headers.get('content-range', '')
    if '/' in cr:
        return int(cr.split('/')[-1])
    return int(r.headers['content-length'])


def url_of(fid):
    return "https://drive.usercontent.google.com/download?id=%s&export=download&confirm=t" % fid


def log(msg, path=None):
    line = time.strftime("[%Y-%m-%d %H:%M:%S] ") + msg
    with _lock:
        print(line, flush=True)
        if path:
            with open(path, 'a', encoding='utf-8') as f:
                f.write(line + "\n")


def get_slice(s, url, start, end, tries=6):
    for i in range(tries):
        try:
            r = s.get(url, headers={'Range': 'bytes=%d-%d' % (start, end)},
                      timeout=(20, 120), verify=False)
            if r.status_code in (200, 206):
                b = r.content
                if len(b) == end - start + 1:
                    return b
            elif r.status_code in (429, 403):
                time.sleep(10 * (i + 1))
                continue
        except Exception:
            pass
        time.sleep(4 * (i + 1))
    raise RuntimeError("分片失败 %d-%d" % (start, end))


def download(fitem, root, conns, state_path, logpath):
    name = fitem['name']
    size = fitem.get('size') or probe_size(fitem['id'])
    fitem['size'] = size
    dst = os.path.join(root, '_archives', name)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    parts = os.path.join(root, '_archives', name + '.parts.json')
    done = set()
    if os.path.exists(parts):
        try:
            done = set(json.load(open(parts)))
        except Exception:
            done = set()

    nchunk = (size + CHUNK - 1) // CHUNK
    todo = [i for i in range(nchunk) if i not in done]
    log("%s 共 %d 片，已完成 %d 片，待取 %d 片" % (name, nchunk, len(done), len(todo)), logpath)

    if not os.path.exists(dst) or os.path.getsize(dst) != size:
        with open(dst, 'wb') as f:
            f.truncate(size)

    url = url_of(fitem['id'])
    fd = open(dst, 'r+b')
    t0 = time.time()
    base = len(done) * CHUNK

    def worker(i):
        s = requests.Session()
        s.headers.update(UA)
        s.verify = False
        st = i * CHUNK
        en = min(size, st + CHUNK) - 1
        b = get_slice(s, url, st, en)
        with _lock:
            fd.seek(st)
            fd.write(b)
            fd.flush()
            done.add(i)
            if len(done) % 8 == 0 or len(done) == nchunk:
                json.dump(sorted(done), open(parts, 'w'))
        return len(b)

    got = 0
    with ThreadPoolExecutor(conns) as ex:
        futs = {ex.submit(worker, i): i for i in todo}
        last = time.time()
        for fu in as_completed(futs):
            got += fu.result()
            if time.time() - last > 60:
                el = time.time() - t0
                log("  %s 进度 %.2f/%.2f GB  %.2f MB/s" % (
                    name, (base + got) / 1073741824, size / 1073741824,
                    (base + got) / 1048576 / max(el, 1)), logpath)
                last = time.time()
    fd.close()

    el = time.time() - t0
    log("%s 下载完成，本段 %.2f GB，用时 %.1f 分，平均 %.2f MB/s" % (
        name, got / 1073741824, el / 60, got / 1048576 / max(el, 1)), logpath)

    if os.path.getsize(dst) != size:
        raise RuntimeError("%s 体积不符 %d/%d" % (name, os.path.getsize(dst), size))
    if os.path.exists(parts):
        os.remove(parts)
    return dst


def extract(zpath, root, logpath):
    base = os.path.basename(zpath).replace('.zip', '')
    out = os.path.join(root, 'raw')
    n = 0
    t0 = time.time()
    with zipfile.ZipFile(zpath) as z:
        names = [i for i in z.infolist() if not i.is_dir()]
        for info in names:
            z.extract(info, out)
            n += 1
            if n % 500 == 0:
                log("  解压 %s: %d/%d 文件" % (base, n, len(names)), logpath)
    log("%s 解压完成：%d 个文件，用时 %.1f 分 -> %s" % (
        base, n, (time.time() - t0) / 60, out), logpath)
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['fetch', 'verify', 'stat'])
    ap.add_argument('--root', default=r'E:\Datasets_AntiUAV_RGB\UAV-Anti-UAV')
    ap.add_argument('--conns', type=int, default=6)
    ap.add_argument('--no-extract', action='store_true')
    args = ap.parse_args()

    root = args.root
    st_dir = os.path.join(root, '_state')
    os.makedirs(st_dir, exist_ok=True)
    logpath = os.path.join(st_dir, 'fetch.log')

    if args.cmd == 'stat':
        raw = os.path.join(root, 'raw')
        if not os.path.isdir(raw):
            print("raw 目录不存在")
            return 0
        for split in sorted(os.listdir(raw)):
            p = os.path.join(raw, split)
            if not os.path.isdir(p):
                continue
            seqs = [d for d in os.listdir(p) if os.path.isdir(os.path.join(p, d))]
            mp4 = sum(1 for d in seqs if any(f.endswith('.mp4') for f in os.listdir(os.path.join(p, d))))
            print("%-8s 序列 %4d（含 mp4 的 %d）" % (split, len(seqs), mp4))
        files = total = 0
        for dp, _, fns in os.walk(raw):
            for fn in fns:
                files += 1
                total += os.path.getsize(os.path.join(dp, fn))
        print("文件 %d 个，合计 %.2f GB" % (files, total / 1073741824))
        return 0

    if args.cmd == 'verify':
        for f in FILES:
            p = os.path.join(root, '_archives', f['name'])
            if os.path.exists(p):
                print(f['name'], os.path.getsize(p), "expect", f['size'])
        return 0

    try:
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
    except Exception:
        pass

    for f in FILES:
        z = download(f, root, args.conns, None, logpath)
        if not args.no_extract:
            extract(z, root, logpath)
            os.remove(z)
            log("%s 已删除归档，释放空间" % f['name'], logpath)
    log("全部完成", logpath)
    return 0


if __name__ == '__main__':
    sys.exit(main())
