// Two-layer autorouter for digiq_bridge: negotiated congestion (PathFinder) on a 0.05 mm grid.
//
// Nets may overlap at first. Every pass reroutes the nets that still touch another one, and contested cells get more
// expensive (`history`), so nets with an alternative move away and the ones without keep the cell.
// PathFinder: L. McMurchie, C. Ebeling, "PathFinder: A Negotiation-Based Performance-Driven Router for FPGAs", 1995.
//
// Copper that is on the board already (pads, hand-routed pairs, zones) is a hard obstacle for other nets. Plane nets
// (GND and the supplies) are not routed pad to pad: each pad gets a short stub to a via that lands in its plane.
//
// kicad_io.py writes the input and reads the output. Build and usage: see README.md.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <queue>
#include <sstream>
#include <string>
#include <vector>
using namespace std;

typedef pair<double, double> Pt;
typedef vector<unsigned char> Bytes;

const double G = .05;    // grid, mm
const double CLR = .1;   // copper clearance, mm
const double HOLES = .5; // via to via, centre to centre, mm
// Copper half-widths. Every free/blocked map exists once per entry, so that a search only looks at single cells.
enum { NECK, SIGNAL, STUB_BGA, STUB, VIA, KINDS };
const double HW[KINDS] = {.05, .0635, .1, .125, .2};
const int TRACKS = VIA;                             // the first four are track widths
enum { NO_F = 1, NO_B = 2, NO_VIA = 4 };            // blockedArea bits
enum { LAND_ANY = 0, LAND_VIA = 1, LAND_ON_B = 2 }; // where a plane net may end

int NX, NY, N; // cells; cell c on layer l is node l*N+c
inline int cell(int x, int y) { return y * NX + x; }

// ---- static maps: 0 free, n only net n, -1 nobody
vector<int> fixedCu[TRACKS][2], fixedVia;
Bytes fixedHole, blockedArea, bga, neck;
// ---- how many routed nets block a cell for a track of this kind, or for a via
Bytes usedCu[TRACKS][2], usedVia, usedHole;
// ---- cost terms
Bytes halo[2], soft[2]; // close to other copper; copper pours that tracks should not cut
vector<float> history[2], historyVia;

struct Pin {
    int c, l; // l: 0 front, 1 back, 2 through
};
struct Net {
    int id, kind = 0; // kind: 0 signal, 1 wide, 2 plane stub
    vector<Pin> p;
    int stubs = 1, inBga = 0;
    bool plane = false;
    vector<vector<int>> paths;
    vector<int> vias;
};
vector<Net> nets;
vector<int> landing;       // per net id
vector<Bytes> region;      // per net id: cells where a via reaches the plane; empty = everywhere
Bytes pourB;               // cells inside a plane pour on the back layer

// ---------------------------------------------------------------- geometry
double segDist(double px, double py, Pt a, Pt b) {
    double dx = b.first - a.first, dy = b.second - a.second, L = dx * dx + dy * dy;
    double t = L ? ((px - a.first) * dx + (py - a.second) * dy) / L : 0;
    t = max(0., min(1., t));
    return hypot(px - a.first - t * dx, py - a.second - t * dy);
}
bool inside(double x, double y, const vector<Pt> &p) {
    bool c = false;
    for (size_t i = 0, j = p.size() - 1; i < p.size(); j = i++)
        if ((p[i].second > y) != (p[j].second > y) &&
            x < (p[j].first - p[i].first) * (y - p[i].second) / (p[j].second - p[i].second) + p[i].first)
            c = !c;
    return c;
}
double edgeDist(double x, double y, const vector<Pt> &p, bool closed) {
    if (p.size() == 1) return hypot(x - p[0].first, y - p[0].second);
    double d = 1e9;
    for (size_t i = 0; i + (closed ? 0 : 1) < p.size(); i++) d = min(d, segDist(x, y, p[i], p[(i + 1) % p.size()]));
    return d;
}
// calls f(cell) for every cell closer than r to the polyline or filled polygon
template <class F> void around(const vector<Pt> &p, double r, bool filled, F f) {
    double x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    for (auto &q : p) {
        x0 = min(x0, q.first), x1 = max(x1, q.first);
        y0 = min(y0, q.second), y1 = max(y1, q.second);
    }
    for (int y = max(0, (int)((y0 - r) / G)); y <= min(NY - 1, (int)((y1 + r) / G) + 1); y++)
        for (int x = max(0, (int)((x0 - r) / G)); x <= min(NX - 1, (int)((x1 + r) / G) + 1); x++)
            if ((filled && inside(x * G, y * G, p)) || edgeDist(x * G, y * G, p, filled) < r) f(cell(x, y));
}
typedef vector<pair<int, int>> Disc;
Disc disc(double r) {
    Disc v;
    int R = r / G + 1;
    for (int y = -R; y <= R; y++)
        for (int x = -R; x <= R; x++)
        {
            // Two diagonal tracks come closest halfway between grid points: look at the distance of the lines as well.
            double aside = min(abs(x - y), abs(x + y)) * G / sqrt(2.), apart = max(abs(x - y), abs(x + y)) * G / sqrt(2.);
            if (hypot(x * G, y * G) < r || (apart < r && aside < G * .75)) v.push_back({x, y});
        }
    return v;
}
template <class F> void stampDisc(int c, const Disc &d, F f) {
    int x = c % NX, y = c / NX;
    for (auto &q : d) {
        int X = x + q.first, Y = y + q.second;
        if (X >= 0 && Y >= 0 && X < NX && Y < NY) f(cell(X, Y));
    }
}

// ---------------------------------------------------------------- fixed copper
void claim(int &owner, int net) { owner = net < 0 || owner < 0 || (owner && owner != net) ? -1 : net; }
const double HALO = .0635 + .15; // a signal track at 0.15 mm distance

void addFixed(const vector<Pt> &p, bool filled, double hw, int net, int layers, double clr) {
    const double e = 1e-6; // exactly at the clearance is allowed
    for (int l = 0; l < 2; l++) {
        if (!(layers >> l & 1)) continue;
        for (int k = 0; k < TRACKS; k++)
            around(p, hw + clr + HW[k] - e, filled, [&](int c) { claim(fixedCu[k][l][c], net); });
        around(p, hw + clr + HALO, filled, [&](int c) { if (halo[l][c] < 200) halo[l][c]++; });
    }
    around(p, hw + clr + HW[VIA] - e, filled, [&](int c) { claim(fixedVia[c], net); });
}

// ---------------------------------------------------------------- routed copper
Disc keep[KINDS][KINDS], keepHole, keepHalo[TRACKS];
vector<int> mark;
int markNow = 0;

inline int widthAt(const Net &n, int c) {
    if (n.plane) return neck[c] ? STUB_BGA : STUB;
    if (n.kind == 1) return neck[c] ? SIGNAL : STUB_BGA;
    return neck[c] ? NECK : SIGNAL;
}
// adds (+1) or removes (-1) the copper of a net in the maps; each net counts once per cell
void stamp(const Net &n, int sign) {
    vector<int> cu[2][TRACKS];
    for (auto &p : n.paths)
        for (int v : p) cu[v / N][widthAt(n, v % N)].push_back(v % N);
    auto apply = [&](Bytes &map, auto shapes) {
        markNow++;
        shapes([&](int c) {
            if (mark[c] != markNow) mark[c] = markNow, map[c] += sign;
        });
    };
    for (int l = 0; l < 2; l++) {
        for (int k = 0; k < TRACKS; k++)
            apply(usedCu[k][l], [&](auto f) {
                for (int w = 0; w < TRACKS; w++)
                    for (int c : cu[l][w]) stampDisc(c, keep[w][k], f);
                for (int c : n.vias) stampDisc(c, keep[VIA][k], f);
            });
        apply(halo[l], [&](auto f) {
            for (int w = 0; w < TRACKS; w++)
                for (int c : cu[l][w]) stampDisc(c, keepHalo[w], f);
        });
    }
    apply(usedVia, [&](auto f) {
        for (int l = 0; l < 2; l++)
            for (int w = 0; w < TRACKS; w++)
                for (int c : cu[l][w]) stampDisc(c, keep[w][VIA], f);
        for (int c : n.vias) stampDisc(c, keep[VIA][VIA], f);
    });
    apply(usedHole, [&](auto f) {
        for (int c : n.vias) stampDisc(c, keepHole, f);
    });
}

// ---------------------------------------------------------------- search
double pressure = .6; // price of sharing a cell, grows from pass to pass
double historyStep = 45, viaCost = 100;
const double STUB_VIA = 40;

vector<float> dist;
vector<int> from, seen, myHole, myVia;
int search_ = 0, netNow = 0;

// cost of one step of 0.05 mm onto a cell (10 = free), < 0 = not allowed
inline double stepCost(const Net &n, int l, int c, int k) {
    int s = fixedCu[k][l][c];
    if (s && s != n.id) return -1;
    double w = 10 + history[l][c];
    if (!bga[c]) w += min<int>(halo[l][c], 6) * (n.plane ? .5 : 2.); // spread out where there is room
    if (n.plane && bga[c]) w += 45;                                   // no supply tracks through a ball field
    if (soft[l][c] && landing[n.id] != LAND_ON_B) w += 14;
    return w + usedCu[k][l][c] * pressure * 14;
}
inline double viaStepCost(const Net &n, int c) {
    if (blockedArea[c] & NO_VIA || fixedHole[c] || bga[c] == 2) return -1;
    if (fixedVia[c] && fixedVia[c] != n.id) return -1;
    if (myHole[c] == netNow && myVia[c] != netNow) return -1;
    return historyVia[c] + (usedVia[c] + usedHole[c]) * pressure * 180;
}

struct Node {
    float f;
    int v;
    bool operator<(const Node &o) const { return f > o.f; }
};
const int DX[8] = {1, 1, 0, -1, -1, -1, 0, 1}, DY[8] = {0, 1, 1, 1, 0, -1, -1, -1};

// A* from the copper of the net so far to the nearest open pin, or for a plane net from the pad to a place for a via
bool route(Net &n) {
    n.paths.clear(), n.vias.clear();
    netNow++;
    auto addVia = [&](int c) {
        n.vias.push_back(c), myVia[c] = netNow;
        stampDisc(c, keepHole, [&](int q) { myHole[q] = netNow; });
    };
    vector<char> done(n.p.size(), 0);
    vector<int> tree;
    if (!n.plane) {
        done[0] = 1;
        tree.push_back(n.p[0].c + (n.p[0].l == 1 ? N : 0));
        if (n.p[0].l == 2) tree.push_back(n.p[0].c + N);
    }
    for (int todo = n.plane ? n.stubs : (int)n.p.size() - 1; todo > 0; todo--) {
        search_++;
        priority_queue<Node> q;
        vector<pair<int, int>> targets;
        if (!n.plane)
            for (size_t i = 0; i < n.p.size(); i++)
                if (!done[i]) targets.push_back({n.p[i].c % NX, n.p[i].c / NX});
        auto estimate = [&](int c) -> double {
            if (n.plane) return 0;
            double best = 1e9;
            for (auto &t : targets) {
                int a = abs(t.first - c % NX), d = abs(t.second - c / NX);
                best = min(best, 10. * max(a, d) + 4.14 * min(a, d));
            }
            return best;
        };
        auto push = [&](int v, float g, int f) {
            if (seen[v] == search_ && g >= dist[v] - 1e-4) return;
            seen[v] = search_, dist[v] = g, from[v] = f;
            q.push({(float)(g + estimate(v % N)), v});
        };
        if (n.plane) push(n.p[0].c, 0, -1);
        else
            for (int t : tree) push(t, 0, -1);

        double best = 1e18;
        int end = -1;
        bool endVia = false;
        for (long pops = 0; !q.empty();) {
            Node t = q.top();
            q.pop();
            int v = t.v, l = v / N, c = v % N, x = c % NX, y = c / NX;
            double g = dist[v];
            if (t.f > g + estimate(c) + 1e-2) continue; // stale entry
            pops++;
            if (n.plane) {
                if (g >= best || pops > 1500000) break;
                if (landing[n.id] == LAND_ON_B && l == 1 && pourB[c]) best = g, end = v, endVia = false;
                if ((region[n.id].empty() || region[n.id][c]) && myVia[c] != netNow) {
                    double vc = viaStepCost(n, c);
                    if (vc >= 0 && g + STUB_VIA + vc < best) best = g + STUB_VIA + vc, end = v, endVia = true;
                }
            } else {
                for (size_t i = 0; i < n.p.size() && end < 0; i++)
                    if (!done[i] && n.p[i].c == c && (n.p[i].l == 2 || n.p[i].l == l)) done[i] = 1, end = v;
                if (end >= 0) break;
            }
            int dir = -1;
            if (from[v] >= 0 && from[v] / N == l) {
                int fx = from[v] % N % NX, fy = from[v] % N / NX;
                for (int d = 0; d < 8; d++)
                    if (fx + DX[d] == x && fy + DY[d] == y) dir = d;
            }
            for (int d = 0; d < 8; d++) {
                int X = x + DX[d], Y = y + DY[d];
                if (X < 0 || Y < 0 || X >= NX || Y >= NY) continue;
                int c2 = cell(X, Y);
                if (blockedArea[c2] >> l & 1) continue;
                double bend = 0;
                if (dir >= 0) {
                    int a = abs(d - dir);
                    a = min(a, 8 - a);
                    if (a > 2) continue; // no acute angles
                    bend = a == 1 ? 12 : a == 2 ? 45 : 0;
                }
                double w = stepCost(n, l, c2, widthAt(n, c2));
                if (w >= 0) push(l * N + c2, g + w * (d & 1 ? 1.4142 : 1) + bend, v);
            }
            if (!n.plane || landing[n.id] == LAND_ON_B) {
                bool own = myVia[c] == netNow;
                double vc = own ? 0 : viaStepCost(n, c), w = stepCost(n, 1 - l, c, widthAt(n, c));
                if (vc >= 0 && w >= 0) push((1 - l) * N + c, g + (own ? 5 : viaCost + vc) + w, v);
            }
        }
        if (end < 0) return false;

        vector<int> path, part;
        for (int v = end; v >= 0; v = from[v]) path.push_back(v);
        reverse(path.begin(), path.end());
        for (int v : path) {
            if (!part.empty() && part.back() / N != v / N) {
                n.paths.push_back(part), part.clear();
                if (myVia[v % N] != netNow) addVia(v % N);
            }
            part.push_back(v);
            tree.push_back(v);
        }
        n.paths.push_back(part);
        if (endVia) addVia(end % N);
    }
    return true;
}

// cells that the net shares with another one; `remember` raises their price for good
int conflicts(const Net &n, bool remember) {
    int count = 0;
    for (auto &p : n.paths)
        for (int v : p) {
            int l = v / N, c = v % N;
            if (usedCu[widthAt(n, c)][l][c] < 2) continue;
            count++;
            if (remember) history[l][c] += historyStep;
        }
    for (int c : n.vias)
        if (usedVia[c] > 1 || usedHole[c] > 1) {
            count += 5;
            if (remember) historyVia[c] += historyStep * 15;
        }
    return count;
}

// ---------------------------------------------------------------- input and output
void readBoard(const string &file) {
    ifstream f(file);
    if (!f) cerr << "cannot read " << file << "\n", exit(1);
    vector<Pt> edge;
    string line;
    auto shape = [](istream &s) {
        int n;
        s >> n;
        vector<Pt> p(n);
        for (auto &q : p) s >> q.first >> q.second;
        return p;
    };
    auto grid = [](double x, double y) { return cell(lround(x / G), lround(y / G)); };
    auto everyCell = [](auto fn) {
        for (int y = 0; y < NY; y++)
            for (int x = 0; x < NX; x++) fn(x * G, y * G, cell(x, y));
    };
    while (getline(f, line)) {
        stringstream s(line);
        string t;
        s >> t;
        if (t == "board") { // width height, always first
            double w, h;
            s >> w >> h;
            NX = lround(w / G) + 1, NY = lround(h / G) + 1, N = NX * NY;
            for (int l = 0; l < 2; l++) {
                for (int k = 0; k < TRACKS; k++) fixedCu[k][l].assign(N, 0), usedCu[k][l].assign(N, 0);
                halo[l].assign(N, 0), soft[l].assign(N, 0), history[l].assign(N, 0);
            }
            for (Bytes *m : {&fixedHole, &blockedArea, &bga, &neck, &usedVia, &usedHole, &pourB}) m->assign(N, 0);
            for (vector<int> *m : {&fixedVia, &mark, &myHole, &myVia}) m->assign(N, 0);
            historyVia.assign(N, 0), dist.assign(2 * N, 0), from.assign(2 * N, -1), seen.assign(2 * N, 0);
            landing.assign(2000, LAND_ANY), region.resize(2000);
            everyCell([&](double x, double y, int c) {
                double m = min(min(x, w - x), min(y, h - y));
                if (m < .5) blockedArea[c] |= NO_F | NO_B;
                if (m < .7) blockedArea[c] |= NO_VIA;
            });
        } else if (t == "bga") { // x y of the first ball, balls per side, pitch: vias only between four balls
            double x0, y0, p;
            int n;
            s >> x0 >> y0 >> n >> p;
            double len = (n - 1) * p + .3;
            everyCell([&](double x, double y, int c) {
                if (x < x0 - .3 || x > x0 + len || y < y0 - .3 || y > y0 + len) return;
                double u = (x - x0) / p - .5, v = (y - y0) / p - .5;
                bga[c] = fabs(u - round(u)) < .02 && fabs(v - round(v)) < .02 ? 1 : 2;
            });
        } else if (t == "neck") { // area with narrow tracks
            double x0, y0, x1, y1;
            s >> x0 >> y0 >> x1 >> y1;
            everyCell([&](double x, double y, int c) { if (x > x0 && x < x1 && y > y0 && y < y1) neck[c] = 1; });
        } else if (t == "block") { // NO_F | NO_B | NO_VIA, polygon
            int m;
            s >> m;
            around(shape(s), .01, true, [&](int c) { blockedArea[c] |= m; });
        } else if (t == "pad") { // net, layer, clearance, polygon
            int n, l;
            double clr;
            s >> n >> l >> clr;
            auto p = shape(s);
            addFixed(p, true, 0, n, l == 2 ? 3 : 1, clr);
            if (l == 0) around(p, HW[VIA] + .06, true, [&](int c) { fixedVia[c] = -1; }); // no via in a pad
            else around(p, HW[VIA] + .25, true, [&](int c) { fixedHole[c] = 1; });
        } else if (t == "via") { // net, x, y, radius
            int n;
            double x, y, r;
            s >> n >> x >> y >> r;
            addFixed({{x, y}}, false, r, n, 3, CLR);
            around({{x, y}}, r + .3, false, [&](int c) { fixedHole[c] = 1; });
        } else if (t == "track") { // net, layer, half-width, clearance, polyline
            int n, l;
            double hw, clr;
            s >> n >> l >> hw >> clr;
            addFixed(shape(s), false, hw, n, 1 << l, clr);
        } else if (t == "zone") { // net, layer, polygon
            int n, l;
            s >> n >> l;
            addFixed(shape(s), true, 0, n, 1 << l, .15);
        } else if (t == "soft") { // layer, polygon
            int l;
            s >> l;
            around(shape(s), .3, true, [&](int c) { soft[l][c] = 1; });
        } else if (t == "region") { // net, landing (or -1: area without this plane), polygon
            int n, m;
            s >> n >> m;
            auto p = shape(s);
            if (m == LAND_ON_B) landing[n] = m;
            if (region[n].empty()) region[n].assign(N, m == -1);
            everyCell([&](double x, double y, int c) {
                bool in = inside(x, y, p);
                double d = edgeDist(x, y, p, true);
                if (m == -1) {
                    if (in || d < .5) region[n][c] = 0;
                } else if (in) {
                    if (d > .32) region[n][c] = 1;
                    if (m == LAND_ON_B && d > .3) pourB[c] = 1;
                }
            });
        } else if (t == "plane") { // net, x, y of the pad, number of stubs, 1 = ball of a BGA
            Net n;
            double x, y;
            s >> n.id >> x >> y >> n.stubs >> n.inBga;
            n.kind = 2, n.plane = true, n.p.push_back({grid(x, y), 0});
            nets.push_back(n);
        } else if (t == "net") { // net, kind, pins, then x y layer
            Net n;
            int m;
            s >> n.id >> n.kind >> m;
            for (int i = 0; i < m; i++) {
                double x, y;
                int l;
                s >> x >> y >> l;
                n.p.push_back({grid(x, y), l});
            }
            nets.push_back(n);
        }
    }
}

void writeResult(ostream &o, const vector<char> &open, const vector<char> &failed) {
    auto mm = [](int c) { return to_string((c % NX) * G) + " " + to_string((c / NX) * G); };
    for (size_t i = 0; i < nets.size(); i++) {
        const Net &n = nets[i];
        if (failed[i] || open[i]) o << "bad " << n.id << " " << mm(n.p[0].c) << " " << (int)failed[i] << "\n";
        for (auto &p : n.paths)
            for (size_t a = 0, b; a + 1 < p.size(); a = b) { // join steps of one direction and width
                auto width = [&](size_t k) { return min(widthAt(n, p[k] % N), widthAt(n, p[k + 1] % N)); };
                int step = p[a + 1] - p[a], w = width(a);
                for (b = a + 1; b + 1 < p.size() && p[b + 1] - p[b] == step && width(b) == w;) b++;
                o << "t " << n.id << " " << p[a] / N << " " << HW[w] * 2 << " " << mm(p[a] % N) << " " << mm(p[b] % N)
                  << "\n";
            }
        for (int c : n.vias) o << "v " << n.id << " " << mm(c) << "\n";
    }
}
// plain cells, to continue from a result with --warm
void writeRaw(const string &file, const vector<Net> &all) {
    ofstream w(file);
    for (auto &n : all) {
        w << n.paths.size();
        for (auto &p : n.paths) {
            w << ' ' << p.size();
            for (int v : p) w << ' ' << v;
        }
        w << ' ' << n.vias.size();
        for (int v : n.vias) w << ' ' << v;
        w << '\n';
    }
}
bool readRaw(const string &file) {
    ifstream w(file);
    if (!w) return false;
    for (auto &n : nets) {
        size_t k;
        w >> k, n.paths.resize(k);
        for (auto &p : n.paths) {
            w >> k, p.resize(k);
            for (int &v : p) w >> v;
        }
        w >> k, n.vias.resize(k);
        for (int &v : n.vias) w >> v;
    }
    return true;
}

// ---------------------------------------------------------------- negotiation
int main(int argc, char **argv) {
    string in = "in.txt", out = "out.txt", warmFile;
    int passes = 150, seed = 1;
    double growth = 1.2, cap = 15;
    for (int i = 1; i + 1 < argc; i += 2) {
        string a = argv[i], v = argv[i + 1];
        if (a == "--in") in = v;
        else if (a == "--out") out = v;
        else if (a == "--warm") warmFile = v;
        else if (a == "--passes") passes = stoi(v);
        else if (a == "--seed") seed = stoi(v);
        else if (a == "--growth") growth = stod(v);
        else if (a == "--cap") cap = stod(v);
        else if (a == "--history") historyStep = stod(v);
        else if (a == "--via-cost") viaCost = stod(v);
        else cerr << "unknown option " << a << "\n", exit(1);
    }
    srand(seed);
    readBoard(in);
    for (int a = 0; a < KINDS; a++)
        for (int k = 0; k < KINDS; k++) keep[a][k] = disc(HW[a] + HW[k] + CLR - 1e-6);
    keepHole = disc(HOLES);
    for (int a = 0; a < TRACKS; a++) keepHalo[a] = disc(HW[a] + CLR + HALO);

    // Order: supply balls, other supply pads, then signals from short to long. All stubs of a plane net form one group,
    // because copper of the same net may touch.
    auto rank = [](const Net &n) {
        if (n.plane) return n.inBga ? -2. : -1.;
        double m = 0;
        for (auto &a : n.p)
            for (auto &b : n.p) m = max(m, hypot(a.c % NX - b.c % NX, a.c / NX - b.c / NX));
        return m;
    };
    vector<int> order(nets.size());
    for (size_t i = 0; i < order.size(); i++) order[i] = i;
    stable_sort(order.begin(), order.end(), [&](int a, int b) { return rank(nets[a]) < rank(nets[b]); });
    struct Group {
        Net all;
        vector<int> members;
    };
    vector<Group> groups;
    vector<int> planeGroup(landing.size(), -1);
    for (int i : order) {
        int k = nets[i].plane ? planeGroup[nets[i].id] : -1;
        if (k < 0) {
            k = groups.size(), groups.push_back({nets[i], {}});
            if (nets[i].plane) planeGroup[nets[i].id] = k;
        }
        groups[k].members.push_back(i);
    }
    auto collect = [&](Group &g) {
        g.all.paths.clear(), g.all.vias.clear();
        for (int i : g.members) {
            g.all.paths.insert(g.all.paths.end(), nets[i].paths.begin(), nets[i].paths.end());
            g.all.vias.insert(g.all.vias.end(), nets[i].vias.begin(), nets[i].vias.end());
        }
    };

    vector<char> open(nets.size(), 1), failed(nets.size(), 0);
    bool warm = !warmFile.empty() && readRaw(warmFile);
    if (warm) {
        for (size_t i = 0; i < nets.size(); i++) { // the fixed copper may have changed
            auto &n = nets[i];
            open[i] = n.paths.empty();
            for (auto &p : n.paths)
                for (int v : p) {
                    int s = fixedCu[widthAt(n, v % N)][v / N][v % N];
                    if (s && s != n.id) open[i] = 1;
                }
            for (int c : n.vias)
                if ((fixedVia[c] && fixedVia[c] != n.id) || fixedHole[c]) open[i] = 1;
        }
        for (auto &g : groups) collect(g), stamp(g.all, 1);
        pressure = cap;
        for (size_t i = 0; i < nets.size(); i++)
            if (conflicts(nets[i], false)) open[i] = 1;
    }

    int best = 1 << 30;
    string bestText;
    vector<Net> bestNets;
    for (int pass = 0; pass < passes; pass++) {
        vector<int> turn(groups.size());
        for (size_t i = 0; i < turn.size(); i++) turn[i] = i;
        if (pass > 12 || warm)
            for (size_t i = turn.size() - 1; i > 0; i--) swap(turn[i], turn[rand() % (i + 1)]);
        int rerouted = 0, fails = 0;
        for (int k : turn) {
            auto &g = groups[k];
            if (none_of(g.members.begin(), g.members.end(), [&](int i) { return open[i]; })) continue;
            if (pass || warm) stamp(g.all, -1);
            for (int i : g.members)
                if (open[i]) nets[i].paths.clear(), nets[i].vias.clear();
            for (int i : g.members) {
                if (!open[i]) continue;
                rerouted++;
                vector<int> tmp; // keep the hole distance to the other vias of the same plane net
                if (nets[i].plane)
                    for (int j : g.members)
                        if (j != i)
                            for (int v : nets[j].vias)
                                stampDisc(v, keepHole, [&](int c) {
                                    if (!fixedHole[c]) fixedHole[c] = 2, tmp.push_back(c);
                                });
                failed[i] = !route(nets[i]);
                fails += failed[i];
                for (int c : tmp) fixedHole[c] = 0;
            }
            collect(g), stamp(g.all, 1);
        }
        int cells = 0, bad = 0;
        for (size_t i = 0; i < nets.size(); i++) {
            int c = conflicts(nets[i], true);
            open[i] = c || failed[i];
            bad += open[i], cells += c;
        }
        fprintf(stderr, "pass %d rerouted %d conflicts %d nets %d failed %d pressure %.2f\n", pass, rerouted, cells, bad,
                fails, pressure);
        if (cells + 500 * fails < best) {
            best = cells + 500 * fails;
            ostringstream o;
            writeResult(o, open, failed);
            bestText = o.str(), bestNets = nets;
        }
        if (!bad) break;
        if (bad < 14 && pass % 12 == (warm ? 2 : 11)) { // stuck: also rip up a random part of the neighbours
            vector<int> hot;
            for (auto &n : nets)
                for (auto &p : n.paths)
                    for (int v : p)
                        if (usedCu[widthAt(n, v % N)][v / N][v % N] > 1) hot.push_back(v % N);
            double R = 1. + (rand() % 8) * .5;
            for (size_t i = 0; i < nets.size(); i++) {
                bool near = false;
                for (auto &p : nets[i].paths)
                    for (size_t k = 0; k < p.size() && !near; k += 4)
                        for (size_t q = 0; q < hot.size() && !near; q += 3)
                            near = hypot(p[k] % N % NX - hot[q] % NX, p[k] % N / NX - hot[q] / NX) * G < R;
                if (near && rand() % 3) open[i] = 1;
            }
            for (int l = 0; l < 2; l++)
                for (float &x : history[l]) x *= .5;
            for (float &x : historyVia) x *= .5;
        }
        pressure = min(pressure * growth, cap);
    }
    ofstream(out) << bestText;
    writeRaw(out + ".raw", bestNets);
    return best ? 2 : 0;
}
