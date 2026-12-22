import sys, os, zlib, struct
sys.path.insert(0, r"D:\PyProjects\RGB_PTZ_Integrated\scripts")
from fred_fetch import session, list_zip, range_get, BASE
from PIL import Image

s = session()
url = BASE + "test/21.zip"
n, ents = list_zip(s, url)
co = [e for e in ents if e['name'].endswith('coordinates_rgb.txt')][0]
buf = range_get(s, url, co['lho'], co['lho'] + 30 + 512 + co['csize'])
nlen, elen = struct.unpack('<HH', buf[26:30])
data = zlib.decompressobj(-15).decompress(buf[30 + nlen + elen:30 + nlen + elen + co['csize']])
txt = data.decode('utf-8', 'replace').splitlines()
print("coordinates_rgb.txt 行数:", len(txt))
for l in txt[:6]:
    print("   ", l)

for p in os.listdir(r"E:\Datasets_AntiUAV_RGB\FRED\_sample\21\RGB"):
    fp = os.path.join(r"E:\Datasets_AntiUAV_RGB\FRED\_sample\21\RGB", p)
    im = Image.open(fp)
    print("jpg ok:", p, im.size, im.mode)
