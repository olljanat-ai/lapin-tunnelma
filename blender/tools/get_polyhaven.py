"""Download CC0 assets from Poly Haven to blender/shared/assets/<name>/. Files already there are kept.

python3 blender/tools/get_polyhaven.py 2k rock_07 birch_bark ...     models and textures (.blend), HDRIs (.hdr)
"""
import concurrent.futures as cf
import hashlib
import json
import os
import sys
import urllib.request

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "shared", "assets")


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "render-client"}), timeout=120).read()


def fetch(job):
    path, info = job
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        data = get(info["url"])
        if hashlib.md5(data).hexdigest() != info["md5"]:
            raise SystemExit("broken download: " + path)
        with open(path + ".part", "wb") as f:
            f.write(data)
        os.rename(path + ".part", path)
    return info["size"]


def main(size, names):
    jobs = []
    for name in names:
        files = json.loads(get("https://api.polyhaven.com/files/" + name))
        folder = os.path.realpath(os.path.join(ROOT, name))
        info = files["hdri"][size]["hdr"] if "hdri" in files else files["blend"][size]["blend"]
        wanted = {os.path.basename(info["url"]): info, **info.get("include", {})}
        for rel, i in wanted.items():
            path = os.path.realpath(os.path.join(folder, rel))
            if not path.startswith(folder + os.sep):
                raise SystemExit("bad path: " + rel)
            jobs.append((path, i))
    with cf.ThreadPoolExecutor(8) as pool:
        print(len(jobs), "files,", sum(pool.map(fetch, jobs)) // 2**20, "MB")


main(sys.argv[1], sys.argv[2:])
