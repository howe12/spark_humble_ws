#!/usr/bin/env python3
"""从 spark_stack.DAE 生成 per-part 凸 box 碰撞体。

背景：原 mesh 碰撞体在 2026-12-09 被换成单个实心 AABB box（commit 1bc4307，
为修 gzserver ODE segfault -11）。实心 box 把仿真激光（base_link z=0.08 +
laser_frame 偏移 0.03172 = z 0.11172）完全封在躯干内部 → /scan 全部 0.13~0.20 m，
SLAM 只能画出机器人自己躯干内腔（6×5 格），画不出教室。

解法：把 DAE 的 86 个零件各自拆成轴对齐 box（凸包，ODE 不用 trimesh），
保留 mesh 时代的镂空结构 —— 激光在 z=0.11172 高度只有 6 根细立柱，
94% 方位畅通可以看到教室。

COLLADA 注意：<matrix> 是【列主序】；<vertices> 的 input 无 id，要按
vertices-id → POSITION source 映射；文件单位是毫米（×0.001 得米）。
"""
import math
import xml.etree.ElementTree as ET
import sys

COLLADA = 'src/spark/spark_description/meshes/spark/stack/spark_stack.DAE'
MM = 1e-3  # COLLADA <unit name="millimeter" meter="0.001"/>


def ln(tag):
    return tag.split('}')[-1]


def kids(el, name):
    return [c for c in list(el) if ln(c.tag) == name]


def kid(el, name):
    k = kids(el, name)
    return k[0] if k else None


def load_sources(root):
    src = {}
    for el in root.iter():
        if ln(el.tag) != 'source':
            continue
        fa = acc = None
        for c in el.iter():
            if ln(c.tag) == 'float_array' and fa is None:
                fa = c
            if ln(c.tag) == 'accessor' and acc is None:
                acc = c
        if fa is not None:
            src[el.get('id')] = (fa, acc)
    return src


def points(src, sid):
    e = src.get(sid.lstrip('#'))
    if not e:
        return None
    fa, acc = e
    if acc is None:
        return None
    v = [float(x) for x in (fa.text or '').split()]
    st = int(acc.get('stride', 1))
    off = int(acc.get('offset', 0))
    cnt = int(acc.get('count'))
    return [(v[i * st + off], v[i * st + off + 1], v[i * st + off + 2]) for i in range(cnt)]


def matmul(a, b):
    return [sum(a[k * 4 + i] * b[i * 4 + j] for i in range(4))
            for k in range(4) for j in range(4)]


def node_matrix(node):
    """COLLADA node → 4x4（行主序 list）。<matrix> 按列主序存储，需转置。"""
    m = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    for ch in list(node):
        t = ln(ch.tag)
        if t == 'matrix':
            v = [float(x) for x in (ch.text or '').split()]
            col = [v[0:4], v[4:8], v[8:12], v[12:16]]
            rm = [col[0][0], col[1][0], col[2][0], col[3][0],
                  col[0][1], col[1][1], col[2][1], col[3][1],
                  col[0][2], col[1][2], col[2][2], col[3][2],
                  col[0][3], col[1][3], col[2][3], col[3][3]]
            m = matmul(rm, m)
        elif t == 'translate':
            x, y, z = [float(v) for v in (ch.text or '').split()]
            m = matmul([1, 0, 0, x, 0, 1, 0, y, 0, 0, 1, z, 0, 0, 0, 1], m)
        elif t == 'scale':
            x, y, z = [float(v) for v in (ch.text or '').split()]
            m = matmul([x, 0, 0, 0, 0, y, 0, 0, 0, 0, z, 0, 0, 0, 0, 1], m)
        elif t == 'rotate':
            ax, ay, az, deg = [float(v) for v in (ch.text or '').split()]
            l = (ax * ax + ay * ay + az * az) ** 0.5 or 1.0
            ax, ay, az = ax / l, ay / l, az / l
            a = math.radians(deg)
            c, s = math.cos(a), math.sin(a)
            tt = 1 - c
            r = [c + ax * ax * tt, ax * ay * tt - az * s, ax * az * tt + ay * s, 0,
                 ay * ax * tt + az * s, c + ay * ay * tt, ay * az * tt - ax * s, 0,
                 az * ax * tt - ay * s, az * ay * tt + ax * s, c + az * az * tt, 0,
                 0, 0, 0, 1]
            m = matmul(r, m)
    return m


def apply(m, p):
    x, y, z = p
    return (m[0] * x + m[4] * y + m[8] * z + m[12],
            m[1] * x + m[5] * y + m[9] * z + m[13],
            m[2] * x + m[6] * y + m[10] * z + m[14])


def extract_parts(path):
    root = ET.parse(path).getroot()
    src = load_sources(root)
    transforms = {}
    for par in root.iter():
        if ln(par.tag) != 'node':
            continue
        gid = None
        for ch in par:
            if ln(ch.tag) == 'instance_geometry':
                gid = ch.get('url').lstrip('#')
        if gid:
            transforms[gid] = node_matrix(par)
    vtx = {}
    for el in root.iter():
        if ln(el.tag) == 'vertices':
            for i in kids(el, 'input'):
                if i.get('semantic') == 'POSITION':
                    vtx[el.get('id')] = i.get('source')
    parts = []
    for el in root.iter():
        if ln(el.tag) != 'geometry':
            continue
        mesh = kid(el, 'mesh')
        if mesh is None:
            continue
        m = transforms.get(el.get('id'),
                           [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1])
        for prim in kids(mesh, 'polylist'):
            vc, pe = kid(prim, 'vcount'), kid(prim, 'p')
            if vc is None or pe is None:
                continue
            vcounts = [int(x) for x in (vc.text or '').split()]
            idx = [int(x) for x in (pe.text or '').split()]
            vsrc = None
            for i in kids(prim, 'input'):
                if i.get('semantic') == 'VERTEX':
                    vsrc = i.get('source').lstrip('#')
            vp = points(src, vtx.get(vsrc, vsrc))
            if vp is None:
                continue
            k = 0
            pts = []
            for n in vcounts:
                poly = [vp[j] for j in idx[k:k + n]]
                k += n
                pts.extend(apply(m, q) for q in poly)
            if not pts:
                continue
            mn = [min(q[i] for q in pts) * MM for i in range(3)]
            mx = [max(q[i] for q in pts) * MM for i in range(3)]
            parts.append((mn, mx))
    return parts


def contains(a, b):
    return all(a[0][i] <= b[0][i] + 1e-9 and a[1][i] >= b[1][i] - 1e-9
               for i in range(3))


def reduce_parts(parts, merge_tol=0.12):
    """剔除被别的 AABB 完全包含的，再贪心合并相近的，控制碰撞体数量。"""
    uniq = []
    for b in parts:
        if b not in uniq:
            uniq.append(b)
    keep = [b for i, b in enumerate(uniq)
            if not any(c != b and contains(c, b) for c in uniq)]
    # 贪心合并：把小 box 并入体积膨胀 < merge_tol 的较大 box
    keep.sort(key=lambda b: -((b[1][0] - b[0][0]) * (b[1][1] - b[0][1]) *
                              (b[1][2] - b[0][2])))
    out = []
    for b in keep:
        vol = ((b[1][0] - b[0][0]) * (b[1][1] - b[0][1]) *
               (b[1][2] - b[0][2]))
        merged = False
        for i, a in enumerate(out):
            if a[0][0] <= b[1][0] and a[1][0] >= b[0][0] and \
               a[0][1] <= b[1][1] and a[1][1] >= b[0][1] and \
               a[0][2] <= b[1][2] and a[1][2] >= b[0][2]:
                continue  # 不相交
            na = ([min(a[0][i], b[0][i]) for i in range(3)],
                  [max(a[1][i], b[1][i]) for i in range(3)])
            nvol = ((na[1][0] - na[0][0]) * (na[1][1] - na[0][1]) *
                    (na[1][2] - na[0][2]))
            avol = ((a[1][0] - a[0][0]) * (a[1][1] - a[0][1]) *
                    (a[1][2] - a[0][2]))
            if avol > 0 and (nvol - avol) / avol <= merge_tol:
                out[i] = na
                merged = True
                break
        if not merged:
            out.append(b)
    return out


def ray_box(o, d, mn, mx):
    tmin, tmax = 0.0, 1e9
    for i in range(3):
        if abs(d[i]) < 1e-12:
            if o[i] < mn[i] or o[i] > mx[i]:
                return None
            continue
        t1 = (mn[i] - o[i]) / d[i]
        t2 = (mx[i] - o[i]) / d[i]
        if t1 > t2:
            t1, t2 = t2, t1
        tmin = max(tmin, t1)
        tmax = min(tmax, t2)
        if tmin > tmax:
            return None
    return tmin if tmin > 1e-9 else None


def occlusion(boxes, z=0.11172, n=1440):
    blocked = 0
    for k in range(n):
        th = 2 * math.pi * k / n
        d = (math.cos(th), math.sin(th), 0.0)
        for mn, mx in boxes:
            if ray_box((0, 0, z), d, mn, mx) is not None:
                blocked += 1
                break
    return blocked, n


if __name__ == '__main__':

    parts = extract_parts(COLLADA)
    boxes = reduce_parts(parts)
    print('parts %d → boxes %d' % (len(parts), len(boxes)))
    bl, n = occlusion(boxes)
    print('z=0.11172 遮挡方位: %d/%d = %.1f%%' % (bl, n, 100.0 * bl / n))
    for i, (mn, mx) in enumerate(boxes):
        c = [(mn[j] + mx[j]) / 2 for j in range(3)]
        s = [mx[j] - mn[j] for j in range(3)]
        print('    <collision name="stack_col_%02d">\n'
              '      <origin xyz="%.6f %.6f %.6f" rpy="0 0 0"/>\n'
              '      <geometry><box size="%.6f %.6f %.6f"/></geometry>\n'
              '    </collision>' % (i, c[0], c[1], c[2], s[0], s[1], s[2]))
