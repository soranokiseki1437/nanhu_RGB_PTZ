import json, os, time, requests, urllib3
urllib3.disable_warnings()

S = requests.Session()
S.headers.update({'User-Agent': 'Mozilla/5.0'})
API = "https://hf-mirror.com/api/datasets/GabrieleMagrini/FRED/tree/main/%s?recursive=1&expand=false"

def get_json(url, tries=6):
    for i in range(tries):
        try:
            r = S.get(url, timeout=30, verify=False)
            if r.status_code == 200:
                return r.json()
            print("  HTTP", r.status_code, "retry", i + 1)
        except Exception as e:
            print("  ", type(e).__name__, str(e)[:80], "retry", i + 1)
        time.sleep(15 * (i + 1))
    return None

out = {}
for split in ("train", "test"):
    url = API % split
    d = None
    for attempt in range(3):
        d = get_json(url)
        if d is not None:
            break
        print("split %s exhausted, sleep 60" % split)
        time.sleep(60)
    if d is None:
        print("FAILED", split)
        continue
    items = [x for x in d if x.get('type') == 'file' and x['path'].endswith('.zip')]
    items.sort(key=lambda x: x['size'])
    out[split] = [{'path': x['path'], 'size': x['size']} for x in items]
    print("%s: %d zips, %.2f GB" % (split, len(items), sum(x['size'] for x in items) / 1073741824))
    for x in items[:2]:
        print("   smallest:", x['path'], round(x['size'] / 1048576, 1), "MB")

p = r"D:\PyProjects\RGB_PTZ_Integrated\datasets\fred_filelist.json"
with open(p, 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
print("saved", p, "splits:", list(out), "counts:", {k: len(v) for k, v in out.items()})
