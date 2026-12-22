import json, requests, urllib3
urllib3.disable_warnings()
s = requests.Session()
s.headers.update({'User-Agent': 'Mozilla/5.0'})

print("=== GitHub 仓库内容 ===")
try:
    r = s.get("https://api.github.com/repos/QiuuuJY/VETD220/contents/", timeout=20, verify=False)
    for x in r.json():
        print("  %-30s %s %s" % (x['name'], x['type'], x.get('size')))
except Exception as e:
    print("  FAIL", type(e).__name__)

print("\n=== GitHub Releases ===")
try:
    r = s.get("https://api.github.com/repos/QiuuuJY/VETD220/releases", timeout=20, verify=False)
    d = r.json()
    print("  releases:", len(d) if isinstance(d, list) else d)
    for rel in (d if isinstance(d, list) else []):
        for a in rel.get('assets', []):
            print("   ", a['name'], round(a['size'] / 1073741824, 2), "GB")
except Exception as e:
    print("  FAIL", type(e).__name__)

print("\n=== ModelScope 搜索 ===")
for q in ("VETD220", "VETD", "anti-uav"):
    try:
        r = s.get("https://www.modelscope.cn/api/v1/dolphin/datasets", params={"PageSize": 10, "Query": q},
                  timeout=20, verify=False)
        j = r.json()
        items = (j.get('Data') or {}).get('Datasets') or []
        print("  %-10s -> %s" % (q, [(i.get('Name'), i.get('Path')) for i in items][:5]))
    except Exception as e:
        print("  %-10s FAIL %s" % (q, type(e).__name__))
