#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""FRED 拉取守护进程：等上一个实例退出 -> 循环调用 fred_fetch.py fetch -> 直到无待取包或出现 STOP。

用法:
  python fred_supervisor.py --wait-pid 29380 --workers 4
"""
import argparse
import json
import os
import subprocess
import sys
import time

ROOT = r"E:\Datasets_AntiUAV_RGB\FRED"
STATE = os.path.join(ROOT, "_state")
LOG = os.path.join(STATE, "supervisor.log")
LIST = r"D:\PyProjects\RGB_PTZ_Integrated\datasets\fred_filelist.json"
SCRIPT = r"D:\PyProjects\RGB_PTZ_Integrated\scripts\fred_fetch.py"
PY = sys.executable


def log(msg):
    line = time.strftime("[%Y-%m-%d %H:%M:%S] ") + msg
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    print(line, flush=True)


def pid_alive(pid):
    """用 Win32 API 判断进程是否存活，避免 tasklist 的中文编码问题。"""
    if not pid:
        return False
    import ctypes
    QUERY_LIMITED = 0x1000
    STILL_ACTIVE = 259
    h = ctypes.windll.kernel32.OpenProcess(QUERY_LIMITED, False, pid)
    if not h:
        return False
    code = ctypes.c_ulong(0)
    ok = ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
    ctypes.windll.kernel32.CloseHandle(h)
    return bool(ok) and code.value == STILL_ACTIVE


def pending_count():
    with open(LIST, encoding="utf-8") as f:
        flist = json.load(f)
    total = sum(len(v) for v in flist.values())
    try:
        with open(os.path.join(STATE, "state.json"), encoding="utf-8") as f:
            done = json.load(f).get("done", {})
    except Exception:
        done = {}
    return total, total - len(done)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wait-pid", type=int, default=0)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--passes", type=int, default=200)
    args = ap.parse_args()

    os.makedirs(STATE, exist_ok=True)
    stop = os.path.join(STATE, "STOP")
    log("守护启动 wait_pid=%d workers=%d" % (args.wait_pid, args.workers))

    if args.wait_pid:
        t0 = time.time()
        while pid_alive(args.wait_pid) and not os.path.exists(stop):
            time.sleep(15)
        log("上一实例已退出，等待 %.0f 秒后接管" % (time.time() - t0))

    for p in range(1, args.passes + 1):
        if os.path.exists(stop):
            log("检测到 STOP，守护退出")
            return 0
        total, pend = pending_count()
        if pend <= 0:
            log("全部完成：%d/%d 包" % (total, total))
            return 0
        log("第 %d 轮开始，待取 %d/%d 包" % (p, pend, total))
        t0 = time.time()
        with open(os.path.join(STATE, "stdout.log"), "a", encoding="utf-8") as out, \
                open(os.path.join(STATE, "stderr.log"), "a", encoding="utf-8") as err:
            rc = subprocess.call([PY, SCRIPT, "fetch", "--root", ROOT,
                                  "--workers", str(args.workers)], stdout=out, stderr=err)
        total, pend = pending_count()
        log("第 %d 轮结束 rc=%d 用时 %.1f 分，剩余 %d 包" % (p, rc, (time.time() - t0) / 60, pend))
        if pend <= 0:
            log("全部完成：%d/%d 包" % (total, total))
            return 0
        time.sleep(90)
    log("达到最大轮数，守护退出")
    return 0


if __name__ == "__main__":
    sys.exit(main())
