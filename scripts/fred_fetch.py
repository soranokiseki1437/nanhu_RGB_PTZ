#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""FRED RGB 支路定向拉取工具。

只通过 HTTP Range 读取每个 zip 中央目录，按 (卷内偏移) 直接命中 RGB 帧与标注的
压缩字节区间，就地解压写成文件；不下载整包、不落地归档。

子命令:
  probe   打印指定 zip 的包内目录统计
  test    小样本试跑（抽取若干个 RGB 成员并校验）
  fetch   全量拉取（可断点续传）
  verify  统计落盘结果

用法:
  python fred_fetch.py fetch --root E:\\Datasets_AntiUAV_RGB\\FRED --workers 4
"""
import argparse
import json
import os
import struct
import sys
import threading
import time
import zlib
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED

import requests
import urllib3

urllib3.disable_warnings()

BASE = "https://hf-mirror.com/datasets/GabrieleMagrini/FRED/resolve/main/"
UA = {'User-Agent': 'Mozilla/5.0'}
RUN_MAX = 48 * 1024 * 1024      # 单次 Range 请求覆盖的最大压缩区段
GAP_MAX = 4 * 1024 * 1024       # 允许的成员间空洞上限，超过则断开成两段
DISK_MIN = 15 * 1024 ** 3       # 磁盘守卫：剩余低于此值暂停

_lock = threading.Lock()


def session():
    s = requests.Session()
    s.headers.update(UA)
    s.verify = False
    return s


def range_get(s, url, start, end, tries=6, label=""):
    last = None
    for i in range(tries):
        try:
            r = s.get(url, headers={'Range': 'bytes=%d-%d' % (start, end)},
                      timeout=(20, 180), verify=False)
            if r.status_code in (200, 206):
                body = r.content
                if len(body) == end - start + 1:
                    return body
                last = "短读 %d/%d" % (len(body), end - start + 1)
            elif r.status_code == 429:
                last = "429"
            else:
                last = "HTTP %d" % r.status_code
        except Exception as e:
            last = "%s %s" % (type(e).__name__, str(e)[:60])
        time.sleep(min(30, 3 * (i + 1)))
    raise RuntimeError("range_get 失败 %s %d-%d: %s" % (label, start, end, last))


def file_size(s, url):
    for i in range(5):
        try:
            r = s.head(url, timeout=25, verify=False, allow_redirects=True)
            if r.status_code == 200 and 'content-length' in r.headers:
                return int(r.headers['content-length'])
        except Exception:
            pass
        time.sleep(3 * (i + 1))
    r = s.get(url, headers={'Range': 'bytes=0-0'}, timeout=30, verify=False)
    cr = r.headers.get('content-range', '')
    if '/' in cr:
        return int(cr.split('/')[-1])
    raise RuntimeError("无法取得文件大小: " + url)


def list_zip(s, url, size=None):
    """解析 zip 中央目录，返回 (总大小, 条目列表)。"""
    n = size or file_size(s, url)
    tail_len = min(n, 1 << 20)
    tail = range_get(s, url, n - tail_len, n - 1, label="tail")
    i = tail.rfind(b'PK\x05\x06')
    if i < 0:
        raise RuntimeError("未找到 EOCD")
    cd_size, cd_off = struct.unpack('<II', tail[i + 12:i + 20])
    if cd_off == 0xFFFFFFFF or cd_size == 0xFFFFFFFF:
        j = tail.rfind(b'PK\x06\x07', 0, i)
        z64_off = struct.unpack('<Q', tail[j + 8:j + 16])[0]
        rec = range_get(s, url, z64_off, z64_off + 55, label="zip64eocd")
        if rec[:4] != b'PK\x06\x06':
            raise RuntimeError("zip64 EOCD 签名异常")
        cd_size, cd_off = struct.unpack('<QQ', rec[40:56])
    cd = range_get(s, url, cd_off, cd_off + cd_size - 1, label="cd")
    if cd[:4] != b'PK\x01\x02':
        raise RuntimeError("中央目录签名异常")
    entries, p = [], 0
    while p + 46 <= len(cd) and cd[p:p + 4] == b'PK\x01\x02':
        flags, method = struct.unpack('<HH', cd[p + 8:p + 12])
        crc, csize, usize = struct.unpack('<III', cd[p + 16:p + 28])
        nlen, elen, clen = struct.unpack('<HHH', cd[p + 28:p + 34])
        lho = struct.unpack('<I', cd[p + 42:p + 46])[0]
        name = cd[p + 46:p + 46 + nlen].decode('utf-8', 'replace')
        entries.append({'name': name, 'method': method, 'crc': crc,
                        'csize': csize, 'usize': usize, 'lho': lho})
        p += 46 + nlen + elen + clen
    entries.sort(key=lambda e: e['lho'])
    return n, entries


def wanted(e):
    nm = e['name']
    if nm.endswith('/'):
        return False
    if '/RGB/' in nm:
        return True
    return nm.endswith('coordinates_rgb.txt') or nm.endswith('coordinates.txt')


def build_runs(n, entries):
    """把待取条目合并成若干连续 Range 区段。"""
    runs, cur = [], None
    for idx, e in enumerate(entries):
        if not wanted(e):
            continue
        nxt = entries[idx + 1]['lho'] if idx + 1 < len(entries) else n
        start, end = e['lho'], nxt - 1
        if end < start:
            end = start
        if cur and start - cur['end'] <= GAP_MAX and end - cur['start'] <= RUN_MAX:
            cur['end'] = max(cur['end'], end)
            cur['items'].append((e, start, end))
        else:
            cur = {'start': start, 'end': end, 'items': [(e, start, end)]}
            runs.append(cur)
    return runs


def extract(s, url, entries, root, seq_rel, log, total_size):
    """按区段取字节、就地解压写盘，返回写入字节数与文件数。"""
    written = files = 0
    for run in build_runs(total_size, entries):
        for attempt in range(4):
            try:
                buf = range_get(s, url, run['start'], run['end'],
                                label="run %d-%d" % (run['start'], run['end']))
                break
            except Exception as ex:
                if attempt == 3:
                    raise
                log("  重试区段 %d-%d: %s" % (run['start'], run['end'], ex))
                time.sleep(10)
        for e, start, end in run['items']:
            off = start - run['start']
            hdr = buf[off:off + 30]
            if hdr[:4] != b'PK\x03\x04':
                raise RuntimeError("本地头签名异常: %s" % e['name'])
            nlen, elen = struct.unpack('<HH', hdr[26:30])
            data_off = off + 30 + nlen + elen
            raw = buf[data_off:data_off + e['csize']]
            if len(raw) != e['csize']:
                raise RuntimeError("成员字节不足: %s" % e['name'])
            if e['method'] == 8:
                data = zlib.decompressobj(-15).decompress(raw)
            elif e['method'] == 0:
                data = raw
            else:
                raise RuntimeError("不支持的压缩方式 %d: %s" % (e['method'], e['name']))
            if e['usize'] and len(data) != e['usize']:
                raise RuntimeError("解压长度不符 %s %d/%d" % (e['name'], len(data), e['usize']))
            if e['crc'] and (zlib.crc32(data) & 0xFFFFFFFF) != e['crc']:
                raise RuntimeError("CRC 校验失败: %s" % e['name'])
            rel = e['name']
            dst = os.path.join(root, seq_rel, rel.replace('/', os.sep))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, 'wb') as f:
                f.write(data)
            written += e['usize']
            files += 1
    return written, files


_last_size = [0]


def disk_free(path):
    import shutil
    return shutil.disk_usage(path).free


class State(object):
    def __init__(self, path):
        self.path = path
        self.data = {'done': {}, 'bytes': 0, 'files': 0, 'traffic': 0,
                     'failed': [], 'updated': ''}
        if os.path.exists(path):
            try:
                with open(path, encoding='utf-8') as f:
                    self.data.update(json.load(f))
            except Exception:
                pass

    def save(self):
        self.data['updated'] = time.strftime('%Y-%m-%d %H:%M:%S')
        tmp = self.path + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)


def run_one(split, item, root, state, log, stop_path):
    s = session()
    url = BASE + item['path']
    seq = item['path'].split('/')[-1].replace('.zip', '')
    seq_rel = os.path.join(split, seq)
    key = item['path']
    _last_size[0] = item['size']
    n, entries = list_zip(s, url, item['size'])
    wr, fl = extract(s, url, entries, root, seq_rel, log, n)
    with _lock:
        state.data['done'][key] = {'files': fl, 'bytes': wr, 'zip': item['size']}
        state.data['bytes'] += wr
        state.data['files'] += fl
        state.data['traffic'] += item['size']
        state.save()
    log("完成 %-14s %5.1f MB -> %d 文件 %.1f MB（累计成品 %.1f GB / 流量 %.1f GB）"
        % (key, item['size'] / 1048576, fl, wr / 1048576,
           state.data['bytes'] / 1073741824, state.data['traffic'] / 1073741824))


def cmd_fetch(args):
    root = args.root
    state_dir = os.path.join(root, '_state')
    os.makedirs(state_dir, exist_ok=True)
    stop_path = os.path.join(state_dir, 'STOP')
    logf = open(os.path.join(state_dir, 'fetch.log'), 'a', encoding='utf-8')

    def log(msg):
        line = time.strftime('[%Y-%m-%d %H:%M:%S] ') + msg
        with _lock:
            print(line, flush=True)
            logf.write(line + '\n')
            logf.flush()

    if os.path.exists(stop_path):
        log("检测到 STOP 标记，未启动。删除 %s 后可继续。" % stop_path)
        return 0

    with open(args.list, encoding='utf-8') as f:
        flist = json.load(f)
    order = [x for x in args.order.split(',') if x in flist]
    jobs = []
    for split in order:
        for item in flist[split]:
            jobs.append((split, item))

    state = State(os.path.join(state_dir, 'state.json'))
    if args.limit:
        jobs = jobs[:args.limit]

    pending = [(sp, it) for sp, it in jobs if it['path'] not in state.data['done']]
    log("计划 %d 个 zip，待取 %d 个，已完成 %d 个。磁盘剩余 %.1f GB"
        % (len(jobs), len(pending), len(jobs) - len(pending), disk_free(root) / 1073741824))

    # 防休眠
    try:
        import ctypes
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
    except Exception:
        pass

    q = list(pending)
    q.reverse()
    inflight = {}
    ok = fail = 0
    with ThreadPoolExecutor(args.workers) as ex:
        while q or inflight:
            if os.path.exists(stop_path):
                log("检测到 STOP 标记，收尾退出。")
                break
            while q and len(inflight) < args.workers:
                sp, it = q.pop()
                if disk_free(root) < DISK_MIN:
                    log("磁盘剩余 %.1f GB 低于阈值，暂停。" % (disk_free(root) / 1073741824))
                    q.append((sp, it))
                    break
                fut = ex.submit(run_one, sp, it, root, state, log, stop_path)
                inflight[fut] = it
                log("开始 %s (%d/%d)" % (it['path'], len(jobs) - len(q) - len(inflight) + 1, len(jobs)))
            if not inflight:
                break
            done, _ = wait(list(inflight), timeout=60, return_when=FIRST_COMPLETED)
            for fut in done:
                it = inflight.pop(fut)
                try:
                    fut.result()
                    ok += 1
                except Exception as ex_:
                    fail += 1
                    msg = "%s 失败: %s: %s" % (it['path'], type(ex_).__name__, str(ex_)[:160])
                    log(msg)
                    with _lock:
                        state.data['failed'].append({'zip': it['path'], 'err': str(ex_)[:200]})
                        state.save()
            if q and not done:
                log("等待中，已完成 %d，失败 %d，队列剩 %d" % (ok, fail, len(q)))

    log("本轮结束：成功 %d，失败 %d。累计 %.1f GB 文件 / 流量 %.1f GB"
        % (ok, fail, state.data['bytes'] / 1073741824, state.data['traffic'] / 1073741824))
    return 0


def cmd_probe(args):
    s = session()
    for name in args.zip:
        url = BASE + name
        n, entries = list_zip(s, url)
        tot = {}
        for e in entries:
            k = '/'.join(e['name'].split('/')[:2])
            tot.setdefault(k, [0, 0])
            tot[k][0] += 1
            tot[k][1] += e['usize']
        print("=== %s %.1f MB %d 条目" % (name, n / 1048576, len(entries)))
        for k, v in sorted(tot.items(), key=lambda x: -x[1][1])[:10]:
            print("   %-24s %6d 文件 %8.1f MB" % (k, v[0], v[1] / 1048576))
    return 0


def cmd_test(args):
    """小样本：只取第一个待取 zip 的前 N 个 RGB 成员。"""
    s = session()
    with open(args.list, encoding='utf-8') as f:
        flist = json.load(f)
    item = flist['test'][0]
    url = BASE + item['path']
    _last_size[0] = item['size']
    n, entries = list_zip(s, url, item['size'])
    pick = [e for e in entries if '/RGB/' in e['name'] and not e['name'].endswith('/')][:args.n]
    print("zip", item['path'], "取前", len(pick), "个 RGB 成员")

    def log(m):
        print(m, flush=True)

    out = args.root
    saved = 0
    for e in pick:
        buf = range_get(s, url, e['lho'], e['lho'] + 30 + 512 + e['csize'], label=e['name'])
        nlen, elen = struct.unpack('<HH', buf[26:30])
        raw = buf[30 + nlen + elen: 30 + nlen + elen + e['csize']]
        data = zlib.decompressobj(-15).decompress(raw) if e['method'] == 8 else raw
        assert (zlib.crc32(data) & 0xFFFFFFFF) == e['crc'], "CRC 失败"
        dst = os.path.join(out, e['name'].replace('/', os.sep))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, 'wb') as f:
            f.write(data)
        saved += e['usize']
        print("   ok %-52s %6d B" % (e['name'], len(data)))
    print("样本落盘 %.2f MB -> %s" % (saved / 1048576, out))
    return 0


def cmd_verify(args):
    root = args.root
    files = total = 0
    for dp, _, fns in os.walk(root):
        if '_state' in dp:
            continue
        for fn in fns:
            files += 1
            try:
                total += os.path.getsize(os.path.join(dp, fn))
            except OSError:
                pass
    print("文件 %d 个，合计 %.2f GB" % (files, total / 1073741824))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['probe', 'test', 'fetch', 'verify'])
    ap.add_argument('--root', default=r'E:\Datasets_AntiUAV_RGB\FRED')
    ap.add_argument('--list', default=r'D:\PyProjects\RGB_PTZ_Integrated\datasets\fred_filelist.json')
    ap.add_argument('--zip', nargs='*', default=['test/21.zip'])
    ap.add_argument('--n', type=int, default=5)
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--order', default='test,train')
    args = ap.parse_args()
    return {'probe': cmd_probe, 'test': cmd_test,
            'fetch': cmd_fetch, 'verify': cmd_verify}[args.cmd](args)


if __name__ == '__main__':
    sys.exit(main())
