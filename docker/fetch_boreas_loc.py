#!/usr/bin/env python3
"""Fetch the public Boreas data needed by yeti's metric localization experiment.

The RA-L 2021 paper (Table II) evaluates radar-to-radar metric localization on the
Boreas sequence 2020-11-26-13-58 (forward and reverse traversal of the same road).
That sequence is now public on S3 (no account needed). This script downloads the
authors' ground truth file (applanix/radar_loc_gt.csv) and the radar scans it
references, and lays them out the way src/localization.cpp expects:

    <out>/applanix/radar_loc_gt.csv   (optionally truncated to --max-pairs rows)
    <out>/radar/<ns timestamp>.png    (symlink to the public <us timestamp>.png)

In the public release the radar files are named by the mid-scan time in
microseconds, while radar_loc_gt.csv still uses the pre-release names (end-of-scan
time in nanoseconds, i.e. 125 ms later). Each ground-truth time is mapped to the
public scan whose name is 125 ms earlier; the mapping is checked against the
per-azimuth timestamps stored inside the PNG (last azimuth within 2 ms).
"""
import argparse
import bisect
import concurrent.futures
import os
import struct
import sys
import urllib.request
import zlib

BASE = "https://boreas.s3.amazonaws.com/boreas-2020-11-26-13-58/"
HALF_SCAN_US = 125000
TOL_US = 20000


def download(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return
    tmp = path + ".part"
    with urllib.request.urlopen(url, timeout=120) as r, open(tmp, "wb") as f:  # nosec B310 (fixed https URL)
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
    os.replace(tmp, path)


def last_azimuth_time_us(png_path):
    """Return the int64 timestamp stored in the first 8 bytes of the last image row."""
    with open(png_path, "rb") as f:
        data = f.read()
    pos = 8
    width = height = 0
    idat = b""
    while pos < len(data):
        length, ctype = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + length]
        if ctype == b"IHDR":
            width, height = struct.unpack(">II", body[:8])
        elif ctype == b"IDAT":
            idat += body
        pos += 12 + length
    raw = zlib.decompress(idat)
    stride = width + 1  # 8-bit grayscale, one filter byte per row
    prev = bytearray(width)
    row = prev
    for y in range(height):
        ftype = raw[y * stride]
        cur = bytearray(raw[y * stride + 1:(y + 1) * stride])
        for x in range(width):
            a = cur[x - 1] if x > 0 else 0
            b = prev[x]
            c = prev[x - 1] if x > 0 else 0
            if ftype == 1:
                cur[x] = (cur[x] + a) & 0xFF
            elif ftype == 2:
                cur[x] = (cur[x] + b) & 0xFF
            elif ftype == 3:
                cur[x] = (cur[x] + ((a + b) >> 1)) & 0xFF
            elif ftype == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pred = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                cur[x] = (cur[x] + pred) & 0xFF
            if x >= 12 and y < height - 1:
                break  # only the first bytes of earlier rows are needed as "prev"
        prev = cur
        row = cur
    return struct.unpack("<q", bytes(row[:8]))[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", required=True, help="output root (passed to localization --root)")
    parser.add_argument("--max-pairs", type=int, default=0, help="use only the first N pairs (0 = all 428)")
    args = parser.parse_args()

    app = os.path.join(args.out, "applanix")
    rad = os.path.join(args.out, "radar")
    cache = os.path.join(args.out, "radar_public")
    for d in (app, rad, cache):
        os.makedirs(d, exist_ok=True)

    full_gt = os.path.join(app, "radar_loc_gt_full.csv")
    poses = os.path.join(app, "radar_poses.csv")
    download(BASE + "applanix/radar_loc_gt.csv", full_gt)
    download(BASE + "applanix/radar_poses.csv", poses)

    with open(poses) as f:
        f.readline()
        public = sorted(int(line.split(",", 1)[0]) for line in f if line.strip())

    with open(full_gt) as f:
        header = f.readline()
        rows = [line for line in f if line.strip()]
    if args.max_pairs > 0:
        rows = rows[:args.max_pairs]

    needed = {}
    for line in rows:
        for ns in line.split(",")[:2]:
            target = int(ns) // 1000 - HALF_SCAN_US
            k = bisect.bisect_left(public, target)
            best = min((c for c in public[max(0, k - 1):k + 1]), key=lambda c: abs(c - target))
            if abs(best - target) > TOL_US:
                sys.exit("[fetch] no public radar scan for ground-truth time %s" % ns)
            needed[ns] = best

    print("[fetch] %d pairs, %d unique radar scans" % (len(rows), len(set(needed.values()))), flush=True)
    def fetch(us):
        download(BASE + "radar/%d.png" % us, os.path.join(cache, "%d.png" % us))

    scans = sorted(set(needed.values()))
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for i, _ in enumerate(pool.map(fetch, scans)):
            if (i + 1) % 100 == 0:
                print("[fetch] %d/%d scans" % (i + 1, len(scans)), flush=True)
    for ns, us in needed.items():
        link = os.path.join(rad, ns + ".png")
        if not os.path.lexists(link):
            os.symlink(os.path.relpath(os.path.join(cache, "%d.png" % us), rad), link)

    # Spot-check the timestamp convention on the first scan.
    first_ns = rows[0].split(",")[0]
    t_last = last_azimuth_time_us(os.path.join(cache, "%d.png" % needed[first_ns]))
    diff = abs(t_last - int(first_ns) // 1000)
    print("[fetch] check: gt time %s us, last azimuth of mapped scan %d us (diff %d us)"
          % (int(first_ns) // 1000, t_last, diff))
    if diff > 2000:
        sys.exit("[fetch] timestamp convention check failed")

    with open(os.path.join(app, "radar_loc_gt.csv"), "w") as f:
        f.write(header)
        f.writelines(rows)


if __name__ == "__main__":
    main()
