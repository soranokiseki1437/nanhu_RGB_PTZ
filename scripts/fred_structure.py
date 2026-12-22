import struct, requests, urllib3, sys, re
urllib3.disable_warnings()

S = requests.Session()
S.headers.update({'User-Agent': 'Mozilla/5.0'})
BASE = "https://hf-mirror.com/datasets/GabrieleMagrini/FRED/resolve/main/"

def range_get(url, start, end):
    r = S.get(url, headers={'Range': 'bytes=%d-%d' % (start, end)}, timeout=(15, 120), verify=False)
    r.raise_for_status()
    return r.content

def total_size(url):
    r = S.head(url, timeout=20, verify=False, allow_redirects=True)
    return int(r.headers['content-length'])

def list_zip(url):
    n = total_size(url)
    tail_len = min(n, 1 << 20)
    tail = range_get(url, n - tail_len, n - 1)
    base = n - tail_len
    i = tail.rfind(b'PK\x05\x06')
    if i < 0:
        raise RuntimeError("no EOCD")
    cd_size, cd_off = struct.unpack('<II', tail[i + 12:i + 20])
    if cd_off == 0xFFFFFFFF or cd_size == 0xFFFFFFFF:
        j = tail.rfind(b'PK\x06\x07', 0, i)
        z64_off = struct.unpack('<Q', tail[j + 8:j + 16])[0]
        rec = range_get(url, z64_off, z64_off + 55)
        assert rec[:4] == b'PK\x06\x06', rec[:4]
        cd_size, cd_off = struct.unpack('<QQ', rec[40:56])
    cd = range_get(url, cd_off, cd_off + cd_size - 1)
    assert cd[:4] == b'PK\x01\x02', cd[:4]
    entries, p = [], 0
    while p + 46 <= len(cd) and cd[p:p + 4] == b'PK\x01\x02':
        (method,) = struct.unpack('<H', cd[p + 10:p + 12])
        csize, usize = struct.unpack('<II', cd[p + 20:p + 28])
        nlen, elen, clen = struct.unpack('<HHH', cd[p + 28:p + 34])
        lho = struct.unpack('<I', cd[p + 42:p + 46])[0]
        name = cd[p + 46:p + 46 + nlen].decode('utf-8', 'replace')
        entries.append({'name': name, 'method': method, 'csize': csize, 'usize': usize, 'lho': lho})
        p += 46 + nlen + elen + clen
    return n, entries

for name in ["test/21.zip", "train/36.zip"]:
    url = BASE + name
    try:
        n, ents = list_zip(url)
        print("=== %s  %.1f MB  %d entries" % (name, n / 1048576, len(ents)))
        top = {}
        for e in ents:
            parts = e['name'].split('/')
            key = '/'.join(parts[:2]) if len(parts) > 1 else parts[0]
            top.setdefault(key, [0, 0])
            top[key][0] += 1
            top[key][1] += e['usize']
        for k, v in sorted(top.items(), key=lambda x: -x[1][1])[:12]:
            print("   %-40s %6d files %8.1f MB" % (k, v[0], v[1] / 1048576))
        print("   sample names:")
        for e in ents[:8]:
            print("      ", e['name'], e['method'], e['usize'])
    except Exception as ex:
        print(name, "FAIL", type(ex).__name__, str(ex)[:150])
