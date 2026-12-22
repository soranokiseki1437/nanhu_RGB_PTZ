import sys
sys.path.insert(0, r"D:\PyProjects\RGB_PTZ_Integrated\scripts")
from fred_structure import list_zip, BASE

for name in ["test/21.zip"]:
    n, ents = list_zip(BASE + name)
    rgb = [e for e in ents if '/RGB/' in e['name'] and not e['name'].endswith('/')]
    print(name, "RGB files:", len(rgb))
    for e in rgb[:6]:
        print("   ", e['name'], "method", e['method'], "csize", e['csize'], "usize", e['usize'], "lho", e['lho'])
    print("ext set:", sorted({e['name'].rsplit('.', 1)[-1] for e in rgb}))
    co = [e for e in ents if e['name'].endswith('coordinates_rgb.txt') or e['name'].endswith('coordinates.txt')]
    for e in co:
        print("   coord:", e['name'], e['usize'])
