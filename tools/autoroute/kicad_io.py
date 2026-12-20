"""Connects route.cpp to KiCad. Run it with the Python that comes with KiCad (it needs pcbnew).

    kicad_io.py export BOARD in.txt            write pads, fixed copper, planes and open nets
    kicad_io.py import BOARD out.txt NEW       add the routed tracks and vias to a copy of BOARD
    kicad_io.py open BOARD out.txt             list the nets that are not finished

Tracks, vias and zones that are in BOARD stay as they are. A signal net that has tracks counts as routed by hand.
Board-specific settings are in board.json, in millimetres from the top left board corner.
"""

import json
import math
import sys
from pathlib import Path

import pcbnew

CFG = json.loads((Path(__file__).parent / "board.json").read_text())
OX, OY = CFG["origin"]
PLANES = set(CFG["plane_nets"])
BGA = {b["ref"] for b in CFG["bga"]}
mm, nm = pcbnew.ToMM, pcbnew.FromMM


def pos(q):
    return mm(q.x) - OX, mm(q.y) - OY


def poly(points):
    return f"{len(points)} " + " ".join(f"{x:.4f} {y:.4f}" for x, y in points)


def rect(x1, y1, x2, y2):
    return [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]


def inside(p, pts):
    c, (x, y) = False, p
    for (x1, y1), (x2, y2) in zip(pts, pts[-1:] + pts[:-1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def net_ids(board):
    return {n: i + 1 for i, n in enumerate(sorted({str(x) for x in board.GetNetsByName()} - {""}))}


def export(board, target):
    ids = net_ids(board)
    out = [f"board {CFG['size'][0]} {CFG['size'][1]}"]
    for b in CFG["bga"]:
        out.append(f"bga {b['first_ball'][0]} {b['first_ball'][1]} {b['balls']} {b['pitch']}")
        out.append("neck " + " ".join(map(str, b["neck"])))

    pins, screws = {}, []
    for f in board.GetFootprints():
        for p in f.Pads():
            npth = p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
            through = npth or p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH
            if not p.IsOnCopperLayer() and not npth:
                continue
            if str(f.GetFPID().GetLibItemName()).startswith("MountingHole"):
                screws.append(pos(p.GetPosition()))
            shape = pcbnew.SHAPE_POLY_SET()
            p.TransformShapeToPolygon(shape, pcbnew.F_Cu, 0, 1000, pcbnew.ERROR_OUTSIDE)
            if not shape.OutlineCount():
                continue
            o = shape.Outline(0)
            pts = [pos(o.CPoint(i)) for i in range(o.PointCount())]
            net = p.GetNetname()
            out.append(f"pad {ids[net] if net and not npth else -1} {2 * through} {0.2 if npth else 0.1} {poly(pts)}")
            if net:
                box = p.GetBoundingBox()
                pins.setdefault(net, []).append(
                    dict(at=pos(p.GetPosition()), layer=2 * through, ref=f.GetReference(), pts=pts,
                         area=mm(box.GetWidth()) * mm(box.GetHeight())))

    by_hand, ends = set(), {}  # ends: where fixed tracks and vias of a net attach
    for t in board.GetTracks():
        net = t.GetNetname()
        if isinstance(t, pcbnew.PCB_VIA):
            (x, y), r = pos(t.GetPosition()), mm(t.GetWidth(pcbnew.F_Cu)) / 2
            out.append(f"via {ids[net]} {x:.4f} {y:.4f} {r}")
            ends.setdefault(net, []).append((x, y))
        else:
            # pairs get extra distance, except where they are necked down below a BGA
            pair = "Diff" in t.GetNetClassName() and mm(t.GetWidth()) > 0.11
            a, b = pos(t.GetStart()), pos(t.GetEnd())
            clr = CFG["pair_clearance"] if pair else 0.1
            back = int(t.GetLayer() == pcbnew.B_Cu)
            out.append(f"track {ids[net]} {back} {mm(t.GetWidth()) / 2} {clr} {poly([a, b])}")
            ends.setdefault(net, []).extend((a, b))
            if net not in PLANES:
                by_hand.add(net)

    local = {}  # supply pours on the front: pads in them need no stub
    for z in board.Zones():
        net = z.GetNetname()
        if z.GetIsRuleArea() or z.GetAssignedPriority() == 0:
            continue
        o = z.Outline().Outline(0)
        pts = [pos(o.CPoint(i)) for i in range(o.PointCount())]
        if z.IsOnLayer(pcbnew.F_Cu):
            out.append(f"zone {ids[net]} 0 {poly(pts)}")
            local.setdefault(net, []).append(pts)
            if net not in PLANES:
                by_hand.add(net)
        elif z.IsOnLayer(pcbnew.B_Cu):
            out += [f"soft 1 {poly(pts)}", f"region {ids[net]} 2 {poly(pts)}"]
        else:
            out.append(f"region {ids[net]} 1 {poly(pts)}")
            if z.IsOnLayer(pcbnew.In2_Cu):  # an island in the 3.3 V plane
                out.append(f"region {ids['V3P3']} -1 {poly(pts)}")

    bits = dict(F=1, B=2, V=4)
    for b in CFG["block"]:
        out.append(f"block {sum(bits[c] for c in b['layers'])} {poly(rect(*b['rect']))}")
    r = CFG["screw_keepout"]
    for x, y in screws:
        ring = [(x + r * math.cos(a * math.pi / 8), y + r * math.sin(a * math.pi / 8)) for a in range(16)]
        out.append(f"block 7 {poly(ring)}")

    for net, ps in sorted(pins.items()):
        if net in by_hand:
            continue
        if net in PLANES:
            for p in ps:
                done = p["layer"] == 2 or any(inside(p["at"], z) for z in local.get(net, []))
                if done or any(inside(e, p["pts"]) for e in ends.get(net, [])):
                    continue
                ball = p["ref"] in BGA
                stubs = 2 if p["area"] > 0.75 and not ball else 1
                out.append(f"plane {ids[net]} {p['at'][0]:.4f} {p['at'][1]:.4f} {stubs} {int(ball)}")
        elif len(ps) > 1:
            at = " ".join(f"{p['at'][0]:.4f} {p['at'][1]:.4f} {p['layer']}" for p in ps)
            out.append(f"net {ids[net]} {int(net in CFG['wide_nets'])} {len(ps)} {at}")
    Path(target).write_text("\n".join(out) + "\n")


def import_(board, source, target):
    nets = {str(i): board.FindNet(n) for n, i in net_ids(board).items()}
    at = lambda x, y: pcbnew.VECTOR2I(nm(round(OX + float(x), 4)), nm(round(OY + float(y), 4)))
    for line in Path(source).read_text().splitlines():
        kind, net, *v = line.split()
        if kind == "t":
            t = pcbnew.PCB_TRACK(board)
            t.SetLayer(pcbnew.B_Cu if v[0] == "1" else pcbnew.F_Cu)
            t.SetWidth(nm(float(v[1])))
            t.SetStart(at(v[2], v[3]))
            t.SetEnd(at(v[4], v[5]))
        elif kind == "v":
            t = pcbnew.PCB_VIA(board)
            t.SetPosition(at(v[0], v[1]))
            t.SetWidth(nm(0.4))
            t.SetDrill(nm(0.2))
        else:
            continue
        t.SetNet(nets[net])
        board.Add(t)
    board.Save(target)


def open_nets(board, source):
    names = {str(i): n for n, i in net_ids(board).items()}
    for line in Path(source).read_text().splitlines():
        if line.startswith("bad"):
            _, net, x, y, failed = line.split()
            print(names[net], f"({float(x):.2f}, {float(y):.2f})", "no path" if failed == "1" else "touches another net")


if __name__ == "__main__":
    command, board, *rest = sys.argv[1:]
    {"export": export, "import": import_, "open": open_nets}[command](pcbnew.LoadBoard(board), *rest)
