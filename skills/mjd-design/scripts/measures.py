"""Verify a translation-only assembly of millimetre binary STLs. No third-party packages."""
import csv
import hashlib
import math
import struct
import sys
from pathlib import Path


def read_table(base, name):
    with (base / name).open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    d = {r['编号']: r for r in rows}
    if not rows or '' in d or len(d) != len(rows):
        raise ValueError(name + ' 为空、缺编号或编号重复')
    return d


def bounds(buf):
    if len(buf) < 84:
        raise ValueError('文件头不全')
    n, = struct.unpack_from('<I', buf, 80)
    if n < 4 or len(buf) != 84 + 50*n:
        raise ValueError('请使用标准二进制 STL，检查截断或错误面数')
    lo, hi = [math.inf]*3, [-math.inf]*3
    for t in struct.iter_unpack('<12x9f2x', memoryview(buf)[84:]):
        if not all(map(math.isfinite, t)):
            raise ValueError('非有限坐标')
        for i in range(3):
            lo[i] = min(lo[i], t[i], t[i+3], t[i+6])
            hi[i] = max(hi[i], t[i], t[i+3], t[i+6])
    return lo, hi


def measure(root, folder='03_复核数据'):
    base = root / folder
    tab = read_table(base, '分件清单.csv')
    sums = read_table(base, 'STL回读.csv')
    if set(tab) != set(sums):
        raise ValueError('回读表与分件表的编号不一致')
    paths, z = set(), []
    for k, r in tab.items():
        target = (root / r['相对路径']).resolve()
        if root.resolve() not in target.parents or target in paths:
            raise ValueError(k + ' 重复路径或不在项目内')
        paths.add(target)
        b = target.read_bytes()
        if hashlib.sha256(b).hexdigest() != sums[k]['SHA256'].lower():
            raise ValueError(k + ' 文件已变，请重新查网格与配合')
        lo, hi = bounds(b)
        for j, axis in enumerate('XYZ'):
            if not math.isclose(hi[j]-lo[j], float(r[axis+'长mm']), abs_tol=.001):
                raise ValueError(k + ' 外形尺寸变动 ' + axis)
        if r['角色'] not in ('主装','替换'):
            raise ValueError(k + ' 角色不明')
        dz = float(r['装配平移Z'])
        if not math.isfinite(dz):
            raise ValueError(k + ' 装配平移无效')
        if r['角色'] == '主装':
            z.append((lo[2] + dz, hi[2] + dz, k))
    if not z:
        raise ValueError('缺主装件')
    low, _, foot = min(z)
    _, high, top = max(z, key=lambda r:r[1])
    print(f'回读 {len(tab)} 件，主装 {len(z)} 件，替换 {len(tab)-len(z)} 件')
    print(f'主装最低 {foot} {low:.4f} mm，最高 {top} {high:.4f} mm，外包高度 {high-low:.4f} mm')
    return high - low


if __name__ == '__main__':
    try:
        if len(sys.argv) not in (2, 3):
            raise ValueError('用法 measures.py 项目根目录 [相对表目录]')
        measure(Path(sys.argv[1]), *sys.argv[2:])
    except (OSError, ValueError, KeyError, TypeError, struct.error) as e:
        sys.exit(str(e))
