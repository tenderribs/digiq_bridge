"""Lengthens the short lines of a bus with meanders. Run it with the Python that comes with KiCad.

    tune.py BOARD NEW [CLEARANCE]

A line can consist of several nets (both sides of a series resistor). Settings: "tune" in board.json. Meanders are only
placed on straight pieces where they keep the clearance to all other copper. Run it again with a smaller CLEARANCE if a
line is still short.
"""

import json
import math
import sys
from pathlib import Path

import pcbnew

CFG = json.loads((Path(__file__).parent / "board.json").read_text())
T, (OX, OY) = CFG["tune"], CFG["origin"]
mm, nm = pcbnew.ToMM, pcbnew.FromMM
C, FLAT, GAP, HIGH = 0.1, 0.35, 0.3, 1.6  # chamfer, top, space between two bumps, largest height


def pos(q):
    return mm(q.x) - OX, mm(q.y) - OY


def uid(item):
    return item.m_Uuid.AsString()


def point_seg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = dx * dx + dy * dy
    t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n)) if n else 0
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def seg_seg(a, b, c, d):
    side = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    if side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0:
        return 0
    return min(point_seg(a, c, d), point_seg(b, c, d), point_seg(c, a, b), point_seg(d, a, b))


def bump(a, u, n, s, h):
    """points of a bump of height h that starts s after a, along u, towards n"""
    shape = [(0, 0), (C, C), (C, h - C), (2 * C, h), (C + FLAT, h), (2 * C + FLAT, h - C), (2 * C + FLAT, C), (3 * C + FLAT, 0)]
    return [(a[0] + u[0] * (s + x) + n[0] * y, a[1] + u[1] * (s + x) + n[1] * y) for x, y in shape]


def extra(h):
    return 2 * h - 4 * C * (2 - math.sqrt(2)) if h >= 2 * C else 0


def main(source, target, clearance=None):
    clr = float(clearance or T["clearance"])
    board = pcbnew.LoadBoard(source)
    lines = {}
    for t in board.GetTracks():
        for part in T["nets"]:
            if t.GetNetname().startswith(part):
                lines.setdefault(t.GetNetname()[len(part):], []).append(t)
    names = {str(n) for n in board.GetNetsByName()}
    lines = {k: v for k, v in lines.items() if all(part + k in names for part in T["nets"])}
    length = lambda k: sum(mm(t.GetLength()) for t in lines[k] if not isinstance(t, pcbnew.PCB_VIA))
    goal = max(map(length, lines)) - T["window"] + 0.6
    goals = {k: T["goal"].get(k, goal) for k in lines}

    solid = []  # other copper: (layers, a, b, half-width, net)
    for t in board.GetTracks():
        if isinstance(t, pcbnew.PCB_VIA):
            p = pos(t.GetPosition())
            solid.append(({0, 1}, p, p, mm(t.GetWidth(pcbnew.F_Cu)) / 2, t.GetNetname(), uid(t)))
        else:
            layer = {int(t.GetLayer() == pcbnew.B_Cu)}
            solid.append((layer, pos(t.GetStart()), pos(t.GetEnd()), mm(t.GetWidth()) / 2, t.GetNetname(), uid(t)))
    boxes = []
    for f in board.GetFootprints():
        for p in f.Pads():
            b = p.GetBoundingBox()
            through = p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)
            x1, y1, x2, y2 = mm(b.GetLeft()) - OX, mm(b.GetTop()) - OY, mm(b.GetRight()) - OX, mm(b.GetBottom()) - OY
            boxes.append(({0, 1} if through else {0}, x1, y1, x2, y2))
    pours = [z for z in board.Zones() if z.GetAssignedPriority() and not z.GetIsRuleArea()]

    def near(a, b, layer, own):
        """copper that a bump on the piece a-b could touch"""
        m = HIGH + 1
        x1, x2, y1, y2 = min(a[0], b[0]) - m, max(a[0], b[0]) + m, min(a[1], b[1]) - m, max(a[1], b[1]) + m
        hit = lambda X1, Y1, X2, Y2: X1 < x2 and X2 > x1 and Y1 < y2 and Y2 > y1
        cu = [s for s in solid if layer in s[0] and s[5] != own
              and hit(min(s[1][0], s[2][0]), min(s[1][1], s[2][1]), max(s[1][0], s[2][0]), max(s[1][1], s[2][1]))]
        return cu, [p for p in boxes if layer in p[0] and hit(*p[1:])]

    def free(pts, layer, hw, cu, pads):
        for a, b in zip(pts[1:], pts[2:-1]):
            for _, c, d, w, _, _ in cu:
                if seg_seg(a, b, c, d) < w + hw + clr:
                    return False
            for _, x1, y1, x2, y2 in pads:
                edges = [((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)), ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1))]
                if x1 < a[0] < x2 and y1 < a[1] < y2 or min(seg_seg(a, b, *e) for e in edges) < hw + clr:
                    return False
            for z in pours:
                if z.IsOnLayer(pcbnew.B_Cu if layer else pcbnew.F_Cu):
                    q = pcbnew.VECTOR2I(nm(a[0] + OX), nm(a[1] + OY))
                    if z.Outline().Collide(q, nm(hw + 0.3)):
                        return False
        return all(0.6 < x < CFG["size"][0] - 0.6 and 0.6 < y < CFG["size"][1] - 0.6 for x, y in pts)

    for k in sorted(lines, key=length):
        need = goals[k] - length(k)
        for t in sorted((t for t in lines[k] if not isinstance(t, pcbnew.PCB_VIA)), key=lambda t: -t.GetLength()):
            L = mm(t.GetLength())
            if need < 0.05 or L < 3 * C + FLAT:
                break
            a, b = pos(t.GetStart()), pos(t.GetEnd())
            u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
            hw, layer = mm(t.GetWidth()) / 2, int(t.GetLayer() == pcbnew.B_Cu)
            path, s = [a], 0.05
            around = near(a, b, layer, uid(t))
            while need >= 0.05 and s + 3 * C + FLAT <= L - 0.05:
                best = None
                for n in ((u[1], -u[0]), (-u[1], u[0])):
                    h = HIGH
                    while h >= 0.25:
                        if extra(h) <= need + 1e-6 or h < 0.3:
                            if free(bump(a, u, n, s, h), layer, hw, *around):
                                if not best or h > best[0]:
                                    best = (h, n)
                                break
                        h -= 0.025
                if best and extra(best[0]) <= need + 0.3:
                    path += bump(a, u, best[1], s, best[0])
                    need -= extra(best[0])
                    s += 3 * C + FLAT + GAP - 2 * C
                else:
                    s += 0.1
            if len(path) == 1:
                continue
            path.append(b)
            net, width, lay = t.GetNet(), t.GetWidth(), t.GetLayer()
            lines[k].remove(t)
            solid[:] = [x for x in solid if x[5] != uid(t)]
            board.Delete(t)
            for p, q in zip(path, path[1:]):
                if math.hypot(p[0] - q[0], p[1] - q[1]) < 1e-4:
                    continue
                v = pcbnew.PCB_TRACK(board)
                v.SetStart(pcbnew.VECTOR2I(nm(round(OX + p[0], 4)), nm(round(OY + p[1], 4))))
                v.SetEnd(pcbnew.VECTOR2I(nm(round(OX + q[0], 4)), nm(round(OY + q[1], 4))))
                v.SetWidth(width)
                v.SetLayer(lay)
                v.SetNet(net)
                board.Add(v)
                lines[k].append(v)
                solid.append(({layer}, p, q, hw, v.GetNetname(), uid(v)))
    done = {k: length(k) for k in lines}
    print(f"{len(done)} lines, {min(done.values()):.1f} to {max(done.values()):.1f} mm")
    for k, v in sorted(done.items(), key=lambda i: i[1]):
        if v < goals[k] - 0.3:
            print(f"  {k} is {goals[k] - v:.1f} mm short of {goals[k]:.1f} mm")
    board.Save(target)


if __name__ == "__main__":
    main(*sys.argv[1:])
