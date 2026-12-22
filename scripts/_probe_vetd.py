import re, json, requests, urllib3, time
urllib3.disable_warnings()
s = requests.Session()
s.headers.update({'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36'})

SHARE = "https://pan.baidu.com/s/1-d7QWWP78XauCHS5_KfXYg"
PWD = "qwer"

r = s.get(SHARE + "?pwd=" + PWD, timeout=(8, 25), verify=False, allow_redirects=False)
print("step1", r.status_code, r.headers.get('Location', '')[:120])
loc = r.headers.get('Location', '')
surl = None
m = re.search(r'surl=([A-Za-z0-9_-]+)', loc)
if m:
    surl = m.group(1)
else:
    r2 = s.get(SHARE + "?pwd=" + PWD, timeout=(8, 25), verify=False)
    m = re.search(r'surl=([A-Za-z0-9_-]+)', r2.url + r2.text)
    surl = m.group(1) if m else None
print("surl:", surl)

if surl:
    v = s.post("https://pan.baidu.com/share/verify",
               params={"surl": surl, "t": int(time.time() * 1000),
                       "channel": "chunlei", "web": "1", "app_id": "250528", "clienttype": "0"},
               data={"pwd": PWD, "vcode": "", "vcode_str": ""},
               timeout=(8, 25), verify=False)
    print("verify", v.status_code, v.text[:200])

    r3 = s.get(SHARE + "?pwd=" + PWD, timeout=(8, 25), verify=False)
    html = r3.text
    print("page", r3.status_code, len(html))
    m = re.search(r'yunData\.setData\((\{.*?\})\);', html, re.S)
    if m:
        d = json.loads(m.group(1))
        fl = d.get('file_list', [])
        print("文件条目:", len(fl))
        tot = 0
        for f in fl[:20]:
            sz = f.get('size', 0)
            tot += sz
            print("   %-50s %.2f GB  dir=%s" % (f.get('server_filename'), sz / 1073741824, f.get('isdir')))
        print("前若干项合计 %.2f GB" % (tot / 1073741824))
    else:
        for kw in ("验证码", "输入提取", "文件列表", "share/verify"):
            if kw in html:
                print("页面含关键词:", kw)
        open(r"D:\PyProjects\RGB_PTZ_Integrated\datasets\_vetd_page.html", "w", encoding="utf-8").write(html)
        print("已保存页面用于排查")
