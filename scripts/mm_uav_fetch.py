# -*- coding: utf-8 -*-
"""MM-UAV (ModelScope: JinjieGu/MM-UAV) RGB 支路定向拉取工具.

远端是 36 卷 7-Zip 归档 (合计 356.71 GiB), 内部按序列交错存放 RGB / IR / Event 帧.
本工具不落地归档, 只按目标条目的字节区间 ranged 拉取, 解压后直接写成图像与标注文件:

  probe    解析远端中央目录, 输出条目统计
  plan     生成 RGB 子集与分块计划, 输出预估体积
  fetch    分块并发拉取 + 流式解压 + CRC32 校验 + 断点续传
  verify   核对落盘结果与归档索引

落盘结构: <root>/raw/MMMUAV/{train,test}/<seq>/{rgb_frame,gt_rgb,sot_groundtruth,seqinfo-rgb.ini}
"""

from __future__ import annotations

import argparse
import collections
import ctypes
import json
import os
import shutil
import struct
import sys
import threading
import time
import zlib
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

import requests

REPO = "JinjieGu/MM-UAV"
API_TREE = "https://www.modelscope.cn/api/v1/datasets/{repo}/repo/tree"
API_FILE = "https://www.modelscope.cn/api/v1/datasets/{repo}/repo"
SIG_CD = b"PK\x01\x02"
SIG_LOCAL = b"PK\x03\x04"
SIG_EOCD = b"PK\x05\x06"
SIG_EOCD64 = b"PK\x06\x06"
SIG_EOCD64_LOC = b"PK\x06\x07"

EXCLUDED_ROLES = {"ir_frame", "event_frame", "gt_ir"}
DEFAULT_ROOT = r"E:\Datasets_AntiUAV_RGB\MM-UAV"
MIN_FREE = 8 << 30

_local = threading.local()


def session():
    sess = getattr(_local, "sess", None)
    if sess is None:
        sess = requests.Session()
        sess.headers["User-Agent"] = "mm-uav-fetcher/1.0"
        adapter = requests.adapters.HTTPAdapter(pool_connections=8, pool_maxsize=8, max_retries=0)
        sess.mount("https://", adapter)
        _local.sess = sess
    return sess


def file_url(name):
    return API_FILE.format(repo=REPO) + f"?Revision=master&FilePath={name}"


def read_range(name, start, length, size_limit=None, retries=8, log=None):
    end = start + length - 1
    if size_limit is not None:
        end = min(end, size_limit - 1)
    if end < start:
        return b""
    last = None
    for attempt in range(retries):
        try:
            resp = session().get(file_url(name), headers={"Range": f"bytes={start}-{end}"},
                                 timeout=(20, 180))
            if resp.status_code == 206:
                return resp.content
            if resp.status_code == 200:
                return resp.content[start:end + 1]
            last = f"HTTP {resp.status_code}"
        except Exception as exc:  # noqa: BLE001
            last = repr(exc)
        time.sleep(min(1.5 * (attempt + 1) ** 2, 30))
    if length > (1 << 19):
        mid = start + length // 2
        if log:
            log(f"[split] {name} @{start} len={length} 失败, 拆半重试 ({last})")
        return (read_range(name, start, mid - start, size_limit, retries, log) +
                read_range(name, mid, end - mid + 1, size_limit, retries, log))
    raise RuntimeError(f"range read failed {name} {start}-{end}: {last}")


# --------------------------------------------------------------------------- #
# 分卷与中央目录
# --------------------------------------------------------------------------- #
def list_repo():
    resp = session().get(API_TREE.format(repo=REPO),
                         params={"Revision": "master", "Path": "", "PageSize": 200, "PageNumber": 1},
                         timeout=30).json()
    blobs = [(f["Name"], f["Size"], f["Sha256"]) for f in resp["Data"]["Files"] if f["Type"] == "blob"]
    vols = [b for b in blobs if ".z" in b[0].lower() and not b[0].lower().endswith(".zip")]
    vols.sort(key=lambda x: x[0])
    tail = [b for b in blobs if b[0].lower().endswith(".zip")]
    return [(n, s) for n, s, _ in vols + tail]


class VolumeSet:
    """分卷集合: 全局偏移 <-> (分卷, 卷内偏移), 支持跨卷读取."""

    def __init__(self, volumes):
        self.volumes = volumes
        self.starts, self.ends = [], []
        total = 0
        for _, size in volumes:
            self.starts.append(total)
            self.ends.append(total + size)
            total += size
        self.size = total

    def locate(self, offset):
        for idx in range(len(self.volumes) - 1, -1, -1):
            if offset >= self.starts[idx]:
                return idx, offset - self.starts[idx]
        return 0, offset

    def read(self, offset, length, block=32 << 20):
        out = bytearray()
        pos, remain = offset, length
        while remain > 0:
            idx, off = self.locate(pos)
            name, vsize = self.volumes[idx]
            chunk = min(remain, vsize - off, block)
            out.extend(read_range(name, off, chunk, vsize))
            pos += chunk
            remain -= chunk
        return bytes(out)


def _u16(buf, off):
    return struct.unpack_from("<H", buf, off)[0]


def _u32(buf, off):
    return struct.unpack_from("<I", buf, off)[0]


def _u64(buf, off):
    return struct.unpack_from("<Q", buf, off)[0]


def parse_central_directory(vs):
    tail_len = min(vs.size, 2 << 20)
    tail = vs.read(vs.size - tail_len, tail_len)
    eocd_rel = tail.rfind(SIG_EOCD)
    if eocd_rel < 0:
        raise RuntimeError("EOCD not found")
    loc_rel = tail.rfind(SIG_EOCD64_LOC, 0, eocd_rel)
    if loc_rel < 0:
        raise RuntimeError("zip64 locator not found")
    eocd64_field = _u64(tail, loc_rel + 8)
    last_start = vs.starts[-1]

    eocd64_global = None
    for cand in (eocd64_field, last_start + eocd64_field):
        if 0 <= cand <= vs.size - 56 and vs.read(cand, 4) == SIG_EOCD64:
            eocd64_global = cand
            break
    if eocd64_global is None:
        raise RuntimeError("zip64 EOCD not located")

    hdr = vs.read(eocd64_global, 56)
    entries_total, cd_size, cd_field = _u64(hdr, 32), _u64(hdr, 40), _u64(hdr, 48)

    cd_global = None
    for cand in (cd_field, last_start + cd_field):
        if 0 <= cand <= vs.size - 4 and vs.read(cand, 4) == SIG_CD:
            cd_global = cand
            break
    if cd_global is None:
        raise RuntimeError("central directory not located")

    cd = vs.read(cd_global, cd_size)
    entries, pos, total = [], 0, len(cd)
    while pos + 46 <= total and cd[pos:pos + 4] == SIG_CD:
        method = _u16(cd, pos + 10)
        crc = _u32(cd, pos + 16)
        csize, usize = _u32(cd, pos + 20), _u32(cd, pos + 24)
        name_len, extra_len, comm_len = _u16(cd, pos + 28), _u16(cd, pos + 30), _u16(cd, pos + 32)
        disk, local_off = _u16(cd, pos + 34), _u32(cd, pos + 42)
        name = cd[pos + 46:pos + 46 + name_len].decode("utf-8", "replace")
        extra = cd[pos + 46 + name_len:pos + 46 + name_len + extra_len]

        if 0xFFFFFFFF in (usize, csize, local_off) or disk == 0xFFFF:
            epos = 0
            while epos + 4 <= len(extra):
                tag, sz = _u16(extra, epos), _u16(extra, epos + 2)
                if tag == 0x0001:
                    body, k = extra[epos + 4:epos + 4 + sz], 0
                    if usize == 0xFFFFFFFF and k + 8 <= len(body):
                        usize = _u64(body, k); k += 8
                    if csize == 0xFFFFFFFF and k + 8 <= len(body):
                        csize = _u64(body, k); k += 8
                    if local_off == 0xFFFFFFFF and k + 8 <= len(body):
                        local_off = _u64(body, k); k += 8
                    if disk == 0xFFFF and k + 4 <= len(body):
                        disk = _u32(body, k); k += 4
                    break
                epos += 4 + sz

        entries.append({"name": name, "method": method, "crc": crc, "csize": csize,
                        "usize": usize, "disk": disk, "offset": local_off})
        pos += 46 + name_len + extra_len + comm_len

    if len(entries) != entries_total:
        print(f"[warn] parsed {len(entries)}, declared {entries_total}")
    for e in entries:
        if e["disk"] >= len(vs.starts):
            raise RuntimeError(f"bad disk index: {e['name']}")
        e["gstart"] = vs.starts[e["disk"]] + e["offset"]

    sample = entries[:3] + entries[len(entries) // 2:len(entries) // 2 + 3] + entries[-3:]
    bad = sum(1 for e in sample if vs.read(e["gstart"], 4) != SIG_LOCAL)
    if bad:
        raise RuntimeError(f"local header check failed {bad}/{len(sample)}")
    return entries


# --------------------------------------------------------------------------- #
# 目标筛选与分块
# --------------------------------------------------------------------------- #
def is_target(name):
    p = name.rstrip("/").split("/")
    if p[0] != "MMMUAV" or len(p) < 3:
        return False
    if p[1] == "annotations":
        return name.lower().endswith(".json") and "-ir" not in p[-1].lower()
    if p[1] not in ("train", "test") or len(p) < 4:
        return False
    role = p[3]
    if role in EXCLUDED_ROLES or role == "seqinfo-ir.ini":
        return False
    if role == "sot_groundtruth":
        return len(p) > 4 and p[4] == "rgb_frame"
    return True


def build_blocks(targets, gap_bytes, max_block):
    ordered = sorted(targets, key=lambda e: e["gstart"])
    blocks, cur = [], None
    for e in ordered:
        span = e["csize"] + 30 + len(e["name"].encode("utf-8")) + 512
        end = e["gstart"] + span
        if cur and e["gstart"] - cur["end"] <= gap_bytes and end - cur["start"] <= max_block:
            cur["end"] = max(cur["end"], end)
            cur["entries"].append(e)
        else:
            cur = {"start": e["gstart"], "end": end, "entries": [e]}
            blocks.append(cur)
    for b in blocks:
        b["id"] = f"{b['start']:012x}"
        b["bytes"] = b["end"] - b["start"]
    return blocks


def save_index(path, vols, entries):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"volumes": [{"name": n, "size": s} for n, s in vols],
                   "entries": [{k: e[k] for k in ("name", "method", "crc", "csize", "usize", "disk", "offset", "gstart")}
                               for e in entries]}, fh)


def load_index(path, log):
    if not os.path.exists(path):
        log(f"[index] 解析远端中央目录 -> {path}")
        vols = list_repo()
        entries = parse_central_directory(VolumeSet(vols))
        save_index(path, vols, entries)
        return vols, entries
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    return [(v["name"], v["size"]) for v in data["volumes"]], data["entries"]


# --------------------------------------------------------------------------- #
# 运行状态
# --------------------------------------------------------------------------- #
class RunState:
    def __init__(self, root):
        self.dir = os.path.join(root, "_state")
        os.makedirs(self.dir, exist_ok=True)
        self.path = os.path.join(self.dir, "state.json")
        self.log_path = os.path.join(self.dir, "fetch.log")
        self.status_path = os.path.join(self.dir, "status.json")
        self.lock = threading.Lock()
        data = {}
        if os.path.exists(self.path):
            with open(self.path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        self.done_blocks = set(data.get("done_blocks", []))
        self.done_bytes = data.get("done_bytes", 0)
        self.done_files = data.get("done_files", 0)

    def __call__(self, msg):
        line = f"[{time.strftime('%m-%d %H:%M:%S')}] {msg}"
        print(line, flush=True)
        with self.lock:
            with open(self.log_path, "a", encoding="utf-8") as fh:
                fh.write(line + "\n")

    def mark(self, block_id, nbytes, nfiles):
        with self.lock:
            self.done_blocks.add(block_id)
            self.done_bytes += nbytes
            self.done_files += nfiles

    def save(self):
        with self.lock:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({"done_blocks": sorted(self.done_blocks), "done_bytes": self.done_bytes,
                           "done_files": self.done_files}, fh)
            os.replace(tmp, self.path)

    def status(self, payload):
        with self.lock:
            tmp = self.status_path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, ensure_ascii=False, indent=1)
            os.replace(tmp, self.status_path)


def keep_awake():
    ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
    while True:
        try:
            ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
        except Exception:  # noqa: BLE001
            return
        time.sleep(25)


# --------------------------------------------------------------------------- #
# 拉取与解压
# --------------------------------------------------------------------------- #
VS = None


def read_at(offset, length, log=None):
    idx, off = VS.locate(offset)
    name, vsize = VS.volumes[idx]
    return read_range(name, off, min(length, vsize - off), vsize, log=log)


def fetch_block(block, workers, log):
    total, base = block["bytes"], block["start"]
    chunk = max(1 << 20, min(8 << 20, total // workers or 1))
    spans, off = [], base
    while off < block["end"]:
        n = min(chunk, block["end"] - off)
        spans.append((off, n))
        off += n
    buf = bytearray(total)

    def pull(span):
        start, n = span
        got = 0
        while got < n:
            data = read_at(start + got, n - got, log)
            if not data:
                raise RuntimeError(f"empty read @{start + got}")
            buf[start - base + got:start - base + got + len(data)] = data
            got += len(data)

    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(pull, spans))
    return buf


def extract_entry(e, raw_root, buf=None, base=0, log=None):
    need = e["csize"] + 30 + len(e["name"].encode("utf-8")) + 512
    if buf is not None and e["gstart"] + need <= base + len(buf):
        blob = bytes(buf[e["gstart"] - base:e["gstart"] - base + need])
    else:
        blob = read_at(e["gstart"], need, log)
    if blob[:4] != SIG_LOCAL:
        raise RuntimeError(f"bad local header: {e['name']}")

    data_off = 30 + _u16(blob, 26) + _u16(blob, 28)
    raw = blob[data_off:data_off + e["csize"]]
    if len(raw) != e["csize"]:
        raise RuntimeError(f"truncated payload: {e['name']}")
    if e["method"] == 0:
        payload = raw
    elif e["method"] == 8:
        payload = zlib.decompress(raw, -15)
    else:
        raise RuntimeError(f"unsupported method {e['method']}: {e['name']}")
    if len(payload) != e["usize"]:
        raise RuntimeError(f"size mismatch {e['name']}: {len(payload)} != {e['usize']}")
    if zlib.crc32(payload) & 0xFFFFFFFF != e["crc"]:
        raise RuntimeError(f"crc mismatch: {e['name']}")

    dest = os.path.join(raw_root, *e["name"].split("/"))
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "wb") as fh:
        fh.write(payload)
    return 1


def make_plan(root, index_path, gap_mb, log):
    global VS
    vols, entries = load_index(index_path, log)
    VS = VolumeSet(vols)
    targets = [e for e in entries if e["usize"] > 0 and not e["name"].endswith("/") and is_target(e["name"])]
    blocks = build_blocks(targets, gap_mb << 20, 256 << 20)
    train = {e["name"].split("/")[2] for e in targets if e["name"].startswith("MMMUAV/train/")}
    test = {e["name"].split("/")[2] for e in targets if e["name"].startswith("MMMUAV/test/")}
    plan = {"targets": len(targets),
            "payload_gib": sum(e["usize"] for e in targets) / 2**30,
            "fetch_gib": sum(b["bytes"] for b in blocks) / 2**30,
            "blocks": len(blocks), "train_seqs": len(train), "test_seqs": len(test)}
    if log:
        log(f"[plan] 条目 {plan['targets']} 有效负载 {plan['payload_gib']:.2f} GiB "
            f"实拉 {plan['fetch_gib']:.2f} GiB 分块 {plan['blocks']} "
            f"序列 train/test {plan['train_seqs']}/{plan['test_seqs']}")
    return blocks, plan


def cmd_probe(args):
    vols = list_repo()
    vs = VolumeSet(vols)
    t0 = time.time()
    entries = parse_central_directory(vs)
    print(f"[repo] 卷 {len(vols)} 归档 {vs.size/2**30:.2f} GiB 条目 {len(entries)} 用时 {time.time()-t0:.0f}s")
    roles = collections.Counter()
    for e in entries:
        p = e["name"].split("/")
        if len(p) > 3:
            roles[f"{p[1]}/{p[3]}"] += 1
    for k, v in roles.most_common(12):
        print(f"  {k:<28}{v}")
    if args.out:
        save_index(args.out, vols, entries)
        print(f"[saved] {args.out}")


def cmd_plan(args):
    root = os.path.abspath(args.root)
    _, plan = make_plan(root, args.index, args.gap_mb, print)
    print(json.dumps(plan, ensure_ascii=False, indent=1))
    return 0


def cmd_fetch(args):
    root = os.path.abspath(args.root)
    raw_root = os.path.join(root, "raw")
    state = RunState(root)
    state("=" * 72)
    state(f"MM-UAV RGB 支路拉取 root={root} workers={args.workers} gap={args.gap_mb}MiB")

    blocks, plan = make_plan(root, args.index, args.gap_mb, state)
    need_space = plan["payload_gib"] * 2**30 * 1.05
    free = shutil.disk_usage(root).free
    state(f"[disk] 可用 {free/2**30:.1f} GiB 预计占用 {need_space/2**30:.1f} GiB")
    if free < need_space + MIN_FREE:
        state("[abort] 磁盘余量不足")
        return 3
    if args.dry_run:
        state("[dry-run] 计划生成完成")
        return 0

    threading.Thread(target=keep_awake, daemon=True).start()
    remaining = [b for b in blocks if b["id"] not in state.done_blocks]
    pending = remaining[:args.limit] if args.limit else remaining
    state(f"[resume] 总块 {len(blocks)} 已完成 {len(blocks)-len(remaining)} 本轮处理 {len(pending)}")

    stop = os.path.join(root, "_state", "STOP")
    total_fetch = plan["fetch_gib"] * 2**30
    base_bytes, base_files = state.done_bytes, state.done_files
    t0 = time.time()
    last_report = 0.0
    writer = ThreadPoolExecutor(max(2, min(6, args.workers // 2)))

    def handle(block):
        for attempt in range(1, 4):
            try:
                buf = fetch_block(block, args.workers, state)
                futures = [writer.submit(extract_entry, e, raw_root, buf, block["start"], state)
                           for e in block["entries"]]
                done_files = sum(f.result() for f in futures)
                state.mark(block["id"], block["bytes"], done_files)
                return True
            except Exception as exc:  # noqa: BLE001
                state(f"[fail] 块 {block['id']} 第 {attempt} 次: {exc}")
                time.sleep(2 * attempt)
        state(f"[fail] 块 {block['id']} 三次失败, 留待重试轮")
        return False

    def progress(i, total, failed):
        done_bytes = state.done_bytes - base_bytes
        elapsed = max(time.time() - t0, 1)
        rate = done_bytes / elapsed / 2**20
        eta = (total_fetch - state.done_bytes) / max(rate, 0.01) / 2**20 / 3600
        free_gib = shutil.disk_usage(root).free / 2**30
        state(f"[prog] {i}/{total} 拉取 {done_bytes/2**30:.2f} GiB 文件 {state.done_files - base_files} "
              f"{rate:.2f} MiB/s ETA {eta:.1f} h 剩余空间 {free_gib:.0f} GiB")
        state.status({"phase": "fetch", "block": i, "block_total": total,
                      "blocks_done": len(state.done_blocks), "blocks_all": len(blocks),
                      "payload_bytes": state.done_bytes, "files": state.done_files,
                      "rate_mib_s": round(rate, 2), "eta_hours": round(eta, 2),
                      "free_gib": round(free_gib, 1), "failed": len(failed),
                      "updated": time.strftime("%F %T")})

    failed = []
    aborted = False
    for i, block in enumerate(pending, 1):
        if os.path.exists(stop):
            state("[stop] 检测到 STOP 文件, 退出")
            break
        if shutil.disk_usage(root).free < MIN_FREE:
            state("[abort] 磁盘余量低于安全阈值")
            aborted = True
            break
        if not handle(block):
            failed.append(block["id"])
        state.save()
        now = time.time()
        if now - last_report >= 30 or i == len(pending):
            last_report = now
            progress(i, len(pending), failed)

    by_id = {b["id"]: b for b in blocks}
    for round_no in range(1, 3):
        if not failed or aborted:
            break
        retry = [by_id[bid] for bid in failed if bid in by_id]
        state(f"[retry] 第 {round_no} 轮补拉 {len(retry)} 块")
        failed = []
        for block in retry:
            if not handle(block):
                failed.append(block["id"])
        state.save()

    writer.shutdown(wait=True)
    state.save()
    if failed:
        state(f"[warn] 最终未完成块 {len(failed)}: {failed[:6]}")
    state(f"[done] 文件 {state.done_files} 累计 {state.done_bytes/2**30:.2f} GiB")
    state.status({"phase": "idle", "blocks_done": len(state.done_blocks), "blocks_all": len(blocks),
                  "payload_bytes": state.done_bytes, "files": state.done_files,
                  "failed": len(failed), "updated": time.strftime("%F %T")})
    return 0 if not failed else 2


def cmd_verify(args):
    root = os.path.abspath(args.root)
    state = RunState(root)
    blocks, plan = make_plan(root, args.index, args.gap_mb, state)
    missing, bad = [], []
    total = 0
    for block in blocks:
        for e in block["entries"]:
            dest = os.path.join(root, "raw", *e["name"].split("/"))
            if not os.path.exists(dest):
                missing.append(e["name"])
                continue
            got = os.path.getsize(dest)
            total += got
            if got != e["usize"]:
                bad.append((e["name"], got, e["usize"]))
    state(f"[verify] 目标 {plan['targets']} 落盘 {total/2**30:.2f} GiB 缺失 {len(missing)} 尺寸异常 {len(bad)}")
    if missing:
        state(f"[verify] 缺失样例 {missing[:5]}")
    if bad:
        state(f"[verify] 异常样例 {bad[:3]}")
    return 0 if not missing and not bad else 1


def main():
    ap = argparse.ArgumentParser(description="MM-UAV RGB 支路定向拉取")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("probe")
    p.add_argument("--out", default=None)

    for name in ("plan", "fetch", "verify"):
        q = sub.add_parser(name)
        q.add_argument("--root", default=DEFAULT_ROOT)
        q.add_argument("--index", default=None)
        q.add_argument("--gap-mb", type=int, default=4, dest="gap_mb")
        if name == "fetch":
            q.add_argument("--workers", type=int, default=8)
            q.add_argument("--limit", type=int, default=0)
            q.add_argument("--dry-run", action="store_true")

    args = ap.parse_args()
    if args.cmd != "probe" and not args.index:
        args.index = os.path.join(args.root, "_state", "archive_index.json")
    return {"probe": cmd_probe, "plan": cmd_plan, "fetch": cmd_fetch, "verify": cmd_verify}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
