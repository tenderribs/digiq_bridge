#!/usr/bin/env python3
"""The stage 1 fixes of HANDOVER.md, as applied to the board in eda/. Writes a NEW board file, the input stays untouched.
Needs the board from before stage 1 as input.

Usage: $KIPY apply_stage1.py in.kicad_pcb out.kicad_pcb
Then: kicad-cli pcb drc --severity-all --refill-zones --save-board out.kicad_pcb
"""
import sys, math
import pcbnew
mm, FM = pcbnew.ToMM, pcbnew.FromMM
b = pcbnew.LoadBoard(sys.argv[1]); V = lambda x, y: pcbnew.VECTOR2I(FM(x), FM(y))
net = lambda n: b.FindNet(n)
def via(n, x, y, d=.4, h=.2):
    v = pcbnew.PCB_VIA(b); v.SetPosition(V(x, y)); v.SetWidth(FM(d)); v.SetDrill(FM(h)); v.SetNet(net(n)); b.Add(v)
def track(n, l, pts, w):
    for p, q in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(V(*p)); t.SetEnd(V(*q)); t.SetLayer(b.GetLayerID(l)); t.SetWidth(FM(w)); t.SetNet(net(n)); b.Add(t)
def near(v, x, y): return math.hypot(mm(v.x) - x, mm(v.y) - y) < .03
def cut(n, l, p, q):
    hit = [t for t in b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T and t.GetNetname() == n and t.GetLayerName() == l and ((near(t.GetStart(), *p) and near(t.GetEnd(), *q)) or (near(t.GetStart(), *q) and near(t.GetEnd(), *p)))]
    assert len(hit) == 1, (n, l, p, q, len(hit)); b.Delete(hit[0])
def cutvia(n, x, y):
    hit = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == n and near(t.GetPosition(), x, y)]; assert len(hit) == 1, (n, x, y); b.Delete(hit[0])
def keepout(name, l, cx, cy, r):
    z = pcbnew.ZONE(b); z.SetIsRuleArea(True); z.SetZoneName(name); s = pcbnew.LSET(); s.addLayer(b.GetLayerID(l)); z.SetLayerSet(s)
    z.SetDoNotAllowZoneFills(True); z.SetDoNotAllowTracks(False); z.SetDoNotAllowVias(False); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    c = pcbnew.SHAPE_LINE_CHAIN(); [c.Append(V(cx + r * math.cos(a * math.pi / 16), cy + r * math.sin(a * math.pi / 16))) for a in range(32)]; c.SetClosed(True); z.AddPolygon(c); b.Add(z)
LEFT = pcbnew.GR_TEXT_H_ALIGN_LEFT
def label(s, x, y, ang=0, just=0, h=1.0, w=.15):
    t = pcbnew.PCB_TEXT(b); t.SetText(s); t.SetLayer(pcbnew.F_SilkS); t.SetPosition(V(x, y)); t.SetTextSize(pcbnew.VECTOR2I(FM(h), FM(h))); t.SetTextThickness(FM(w)); t.SetTextAngleDegrees(ang); t.SetHorizJustify(just); b.Add(t)

# F-01 VBUS entry at J3: second via per contact pair, 0.25 mm tracks, In3 area extended under the pads
via("VBUS", 188.25, 87.78); via("VBUS", 188.20, 90.23)
for t in b.GetTracks():
    if t.GetNetname() == "VBUS" and t.GetLayerName() == "F.Cu" and t.Type() != pcbnew.PCB_VIA_T and mm(t.GetStart().x) > 186 and mm(t.GetStart().y) > 87: t.SetWidth(FM(.25))
for z in b.Zones():
    if z.GetNetname() == "VBUS" and z.IsOnLayer(pcbnew.In3_Cu):
        z.Outline().RemoveAllContours(); c = pcbnew.SHAPE_LINE_CHAIN()
        for p in [(181, 65.6), (188.8, 65.6), (192.5, 72), (192.5, 82), (187.2, 84.2), (187.2, 87.3), (188.7, 87.3), (188.7, 90.7), (187.2, 90.7), (187.2, 91.3), (182.6, 91.3), (182.6, 86), (172.2, 86), (172.2, 80.5), (181, 80.5)]: c.Append(V(*p))
        c.SetClosed(True); z.AddPolygon(c)
# F-02 GND vias next to layer changes
# The via at RX1: nearest place that keeps 0.3 mm between its hole and the shell slot of J3 and stays out of the shell keepout
for p in [(189.45, 92.25)] + [(145.7, 93.9), (152.95, 89.35), (151.85, 99.2), (152.6, 81.35), (151.0, 83.15), (147.1, 83.55), (143.05, 86.25), (161.0, 83.45), (149.55, 79.5), (150.2, 84.7), (159.6, 92.45), (159.35, 83.35), (136.3, 85.0), (150.15, 76.9), (165.95, 90.9), (161.95, 98.95), (150.05, 82.1), (151.6, 102.2), (148.25, 95.95)]: via("GND", *p)
# F-05 two 58 degree corners
cut("USBC.TX2_N", "B.Cu", (185.2, 84.45), (185.55, 84.45)); cut("USBC.TX2_N", "B.Cu", (185.55, 84.45), (185.594, 84.256)); cut("USBC.TX2_N", "B.Cu", (185.594, 84.256), (186.15, 84.81))
track("USBC.TX2_N", "B.Cu", [(185.2, 84.45), (185.5, 84.45), (185.55, 84.4), (185.55, 84.3), (185.59, 84.26), (185.63, 84.26), (186.15, 84.78), (186.15, 84.812)], .15)
cut("USB_D_N", "B.Cu", (165.3, 92.1), (165.65, 92.1)); cut("USB_D_N", "B.Cu", (165.65, 92.1), (165.694, 91.906)); cut("USB_D_N", "B.Cu", (165.694, 91.906), (168.54, 94.75))
track("USB_D_N", "B.Cu", [(165.3, 92.1), (165.45, 92.1), (165.6, 91.95), (165.738, 91.95), (168.538, 94.75)], .15)
# F-06 room for the M2.5 screw heads of J1 on the back: radius 3.5 mm inside the 32 corners
keepout("M2.5 screw head J1", "B.Cu", 107.11, 73.37, 3.52); keepout("M2.5 screw head J1", "B.Cu", 107.11, 104.63, 3.52)
# F-07 C45 next to the supply pin of U3
cut("GND", "F.Cu", (174.7, 106.4), (175.25, 106.4)); cut("V3P3", "F.Cu", (173.7, 106.4), (173.7, 107.0)); cutvia("GND", 175.25, 106.4); cutvia("V3P3", 173.7, 107.0)
b.FindFootprintByReference("C45").SetPosition(V(167.53, 107.75))
track("V3P3", "F.Cu", [(167.05, 107.0), (167.05, 107.75)], .25); track("GND", "F.Cu", [(168.01, 107.75), (168.6, 107.75)], .25); via("GND", 168.6, 107.75)
# F-09 tracks that lie completely inside a longer one
cut("V5", "B.Cu", (165.05, 88.15), (165.05, 85.9)); cut("V5", "F.Cu", (161.65, 93.95), (162.3, 93.95)); cut("GND", "F.Cu", (109.85, 95.65), (109.85, 96.95))
# F-08 both buttons 0.5 mm down: makes room for a label between U1 and SW2, so that both names can stand above their button
DY = .5
for r in ("SW1", "SW2"): f = b.FindFootprintByReference(r); f.SetPosition(f.GetPosition() + V(0, DY))
for p, q in (((134.7, 114.35), (134.7, 111.5)), ((134.55, 114.35), (135.6, 114.35)), ((135.6, 114.35), (141.6, 114.35)), ((133.2, 115.7), (134.55, 114.35))): cut("FPGA.PROGRAM_B", "F.Cu", p, q)
track("FPGA.PROGRAM_B", "F.Cu", [(133.2, 115.7), (134.05, 114.85), (134.7, 114.85), (135.6, 114.85), (141.6, 114.85)], .127); track("FPGA.PROGRAM_B", "F.Cu", [(134.7, 114.85), (134.7, 111.5)], .127)
for p, q in (((143.8, 114.35), (143.8, 114.2)), ((149.8, 114.35), (143.8, 114.35)), ((149.85, 114.3), (149.8, 114.35)), ((151.6, 114.3), (149.85, 114.3))): cut("FPGA.BUTTON_N", "F.Cu", p, q)
track("FPGA.BUTTON_N", "F.Cu", [(151.6, 114.3), (150.35, 114.3), (149.8, 114.85), (143.8, 114.85), (143.8, 114.2)], .127)
for x in (135.6, 141.6, 143.8, 149.8):
    cut("GND", "F.Cu", (x, 118.1), (x, 118.75)); cutvia("GND", x, 118.75); track("GND", "F.Cu", [(x, 118.6), (x, 119.25)], .25); via("GND", x, 119.25)
# F-08 labels: rail names instead of TP numbers, LED and button functions, connectors, board name. All stand above or left of their part
TP = {"TP1": ("RST", 162.6, 101.2), "TP2": ("GND", 121.2, 64.0), "TP3": ("GND", 177.0, 75.5), "TP4": ("GND", 165.0, 108.3), "TP5": ("GND", 180.0, 98.0), "TP6": ("1V0", 140.8, 69.0),
      "TP7": ("1V2", 159.6, 69.0), "TP8": ("1V8", 140.8, 62.6), "TP9": ("2V5", 118.6, 71.4), "TP10": ("3V3", 159.6, 62.6), "TP11": ("5V", 174.7, 67.2), "TP12": ("VBUS", 186.9, 65.95)}
def hide(r): b.FindFootprintByReference(r).Reference().SetVisible(False)
for r, (s, x, y) in TP.items(): hide(r); label(s, x, y)
for r, s in {"D3": "LED0", "D4": "LED1", "D5": "LED2", "D6": "LED3", "D1": "DONE", "D2": "INIT", "D8": "PWR"}.items():
    hide(r); label(s, mm(b.FindFootprintByReference(r).GetPosition().x), 113.3, 90, LEFT)
for r, s, x, y in (("SW1", "PROG", 138.6, 113.15), ("SW2", "USER", 146.8, 113.15), ("J2", "JTAG", 124.5, 112.4)): hide(r); label(s, x, y)
b.FindFootprintByReference("Y1").Reference().SetPosition(V(134.5, 106.5))
label("1", 116.4, 117.6); hide("J1"); label("DIGITAL I/Q IN", 100.9, 67.85, 0, LEFT); hide("J3"); label("USB-C", 191.0, 96.0)
label("digiq_bridge", 184.0, 107.0, 0, 0, 1.5, .2); label("rev A  2026-12", 184.0, 109.2)
pcbnew.SaveBoard(sys.argv[2], b)
