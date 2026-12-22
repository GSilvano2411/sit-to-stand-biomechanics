"""Write the whole calculation of one trial as an Excel workbook with visible formulas.

    python src/make_excel.py          # trial A1
    python src/make_excel.py B1       # any other trial

Run src/run_all.py first. Excel calculates the formulas when the file is opened. The results of
Python are copied next to the results of Excel, only to compare them.
"""
import sys

from openpyxl import Workbook
from openpyxl.chart import Reference, ScatterChart, Series
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.workbook.defined_name import DefinedName

import step7_inverse_dynamics as s7
from common import *
from step4_polynomials import ORDER
from step5_center_of_mass import BODY

FONT = "Times New Roman"
NAVY, LIGHT, BLUE_FILL, YELLOW, GREEN_FILL = "22303D", "F3F4F6", "DCE8F5", "FFF6CC", "E2F0E3"
SEG = dict(theta_leg="leg", theta_thigh="thigh", theta_trunk="trunk")
FIRST = 6                                   # first data row of the sheets with one row per frame


class Book:
    def __init__(self, trial):
        self.trial = trial
        self.start, self.off, self.end = (int(v) for v in EVENTS[trial])
        self.raw = raw_pixels(trial)
        self.f0, self.f1 = max(1, self.start - 60), min(len(self.raw), self.end + 60)
        self.wb = Workbook()
        self.wb.remove(self.wb.active)

    def row(self, frame):
        return FIRST + frame - self.f0

    def sheet(self, name, title, text, widths=None, freeze=None):
        ws = self.wb.create_sheet(name)
        ws.sheet_view.showGridLines = False
        put(ws, "A1", title, bold=True, size=15)
        put(ws, "A2", text, italic=True, color="555555")
        for c, w in (widths or {}).items():
            ws.column_dimensions[c].width = w
        if freeze:
            ws.freeze_panes = freeze
        return ws

    def name(self, name, sheet, cell):
        col, row = "".join(c for c in cell if c.isalpha()), "".join(c for c in cell if c.isdigit())
        self.wb.defined_names[name] = DefinedName(name, attr_text=f"'{sheet}'!${col}${row}")


def put(ws, cell, value, fmt=None, bold=False, italic=False, color="000000", fill=None, size=11, wrap=False, center=False):
    c = ws[cell]
    c.value = value
    c.font = Font(name=FONT, size=size, bold=bold, italic=italic, color=color)
    if fmt:
        c.number_format = fmt
    if fill:
        c.fill = PatternFill("solid", fgColor=fill)
    if wrap or center:
        c.alignment = Alignment(wrap_text=wrap, vertical="center" if center else "top", horizontal="center" if center else None)
    return c


def header(ws, row, titles, first=1, height=32):
    for i, t in enumerate(titles):
        put(ws, f"{L(first + i)}{row}", t, bold=True, color="FFFFFF", fill=NAVY, wrap=True, center=True)
    ws.row_dimensions[row].height = height


def mark(ws, row, last, fill=YELLOW):
    for c in range(1, last + 1):
        ws.cell(row, c).fill = PatternFill("solid", fgColor=fill)


def parameters(b):
    ws = b.sheet("Parameters", "Parameters", "Blue: data and choices. Black: formulas. The names in column D are used in the formulas of the other sheets.",
                 dict(A=46, B=14, C=12, D=14, E=80))
    r = [4]

    def block(title):
        r[0] += 1
        header(ws, r[0], [title, "Value", "Unit", "Name", "Source or meaning"], height=20)
        r[0] += 1

    def line(label, value, unit, name, note, fmt="0.0000"):
        formula = isinstance(value, str) and value.startswith("=")
        put(ws, f"A{r[0]}", label)
        put(ws, f"B{r[0]}", value, fmt, color="000000" if formula else "0000FF")
        for c, t in zip("CDE", (unit, name, note)):
            put(ws, f"{c}{r[0]}", t, color="555555").alignment = Alignment(horizontal="left", indent=1)
        if name:
            b.name(name, "Parameters", f"B{r[0]}")
        r[0] += 1

    r[0] = 3
    block("Recording")
    line("Trial", b.trial, "", "", "A: hands on the table. B: arms crossed")
    line("Frame rate", FS, "frames/s", "Fs", "Side video", "0.00")
    line("Calibration", PX_PER_M, "px/m", "Px_per_m", "Scale at the distance of the body (see data/README.md)", "0")
    line("Image height", IMAGE_HEIGHT, "px", "Img_height", "To turn y upwards", "0")
    line("Start frame", b.start, "", "", "Do not change the frames here: the ranges of the sheets are fixed for this trial", "0")
    line("Seat-off frame", b.off, "", "Seat_off", "The body leaves the chair; time zero", "0")
    line("End frame", b.end, "", "", "", "0")
    block("Filter")
    line("Cutoff frequency", FC, "Hz", "F_cut", "Harmonic analysis and residual analysis", "0.0")
    line("Correction for two passes", .802, "", "C_corr", "Winter (2009), second-order filter applied twice", "0.000")
    line("ωc", "=TAN(PI()*F_cut/Fs)/C_corr", "", "W_c", "ωc = tan(π fc / fs) / C", "0.00000")
    line("K1", "=SQRT(2)*W_c", "", "K_one", "K1 = √2 ωc", "0.00000")
    line("K2", "=W_c^2", "", "K_two", "K2 = ωc²", "0.00000")
    line("a0", "=K_two/(1+K_one+K_two)", "", "a_zero", "a0 = K2 / (1 + K1 + K2)", "0.00000")
    line("a1", "=2*a_zero", "", "a_one", "a1 = 2 a0", "0.00000")
    line("a2", "=a_zero", "", "a_two", "a2 = a0", "0.00000")
    line("b1", "=-2*a_zero+2*a_zero/K_two", "", "b_one", "b1 = −2 a0 + K3, with K3 = 2 a0 / K2", "0.00000")
    line("b2", "=1-2*a_zero-2*a_zero/K_two", "", "b_two", "b2 = 1 − 2 a0 − K3", "0.00000")
    line("Check: a0 + a1 + a2 + b1 + b2", "=a_zero+a_one+a_two+b_one+b_two", "", "", "It must be 1", "0.00000")
    block("Subject and hand force")
    line("Mass", MASS, "kg", "Mass", "From the scale, standing still, 15 trials", "0.0")
    line("Gravity", G, "m/s²", "Grav", "", "0.00")
    line("Hand force", HAND_FORCE if b.trial[0] == "A" else 0, "× weight", "Hand_BW",
         "Vertical, at the wrist. 18 % in A (sheet Hand_force), 0 in B. Try 0 or 0.30 to see its effect", "0.00")
    line("Instant of the results", T_EVAL, "s", "T_eval", "After seat-off: the instant where the hand force is known", "0.00")
    block("Segments (both sides)")
    rows = f"{b.row(b.start)}", f"{b.row(b.end)}"
    dist = lambda p, q: "=SUMPRODUCT(SQRT(({0}-{2})^2+({1}-{3})^2))/COUNT({0})".format(
        *(f"Filtered!{col(m, a)}{rows[0]}:{col(m, a)}{rows[1]}" for m in (p, q) for a in "xy"))
    for n, label, frac, rho, p, q in (("leg", "Legs", .093, .302, "Ankle", "Knee"), ("thigh", "Thighs", .2, .323, "Knee", "Hip"),
                                      ("hat", "Head, arms and trunk", .678, .496, "Hip", "Shoulder")):
        line(f"{label}: mass", f"={frac}*Mass", "kg", f"m_{n}", f"{frac} × body mass (Dempster, in Winter 2009)", "0.00")
        line(f"{label}: length", dist(p, q), "m", f"L_{n}", f"Mean distance {p}–{q} from start to end", "0.000")
        line(f"{label}: moment of inertia", f"=m_{n}*({rho}*L_{n})^2", "kg·m²", f"I_{n}", f"I = m (ρ L)², ρ = {rho}", "0.000")
    line("Feet: mass", "=0.029*Mass", "kg", "m_feet", "0.029 × body mass", "0.00")
    for a in "xy":
        line(f"Ankle {a}, mean", f"=AVERAGE(Filtered!{col('Ankle', a)}{rows[0]}:{col('Ankle', a)}{rows[1]})", "m", f"Ankle_{a}",
             "Fixed point of the model", "0.0000")


def col(marker, axis):
    return L(2 + 2 * MARKERS.index(marker) + "xy".index(axis))


def points(b):
    names = ["Frame"] + [f"{m} {a}" for m in MARKERS for a in "xy"]
    widths = {L(i): 10.5 for i in range(1, 22)}
    raw = b.sheet("Raw_px", "1. Points from MediaPipe [px]", "x forward (already mirrored), y DOWN. Yellow: seat-off. 60 frames before the start and after the end.", widths, "B6")
    met = b.sheet("Metres", "2. Pixels to metres", "x = px / (px per m);   y = (image height − px) / (px per m), so y points up", widths, "B6")
    p1 = b.sheet("Pass_1", "3. Butterworth filter, first pass (forward in time)", "y(n) = a0 x(n) + a1 x(n−1) + a2 x(n−2) + b1 y(n−1) + b2 y(n−2). The first two rows are copied.", widths, "B6")
    p2 = b.sheet("Filtered", "4. Butterworth filter, second pass (backward in time): final positions [m]",
                 "Same formula from the last row to the first: it removes the delay of the first pass.", {**widths, "U": 14, "V": 14}, "B6")
    for ws in (raw, met, p1, p2):
        header(ws, 5, names)
    header(p2, 5, ["Hip y accel., from raw [m/s²]", "Hip y accel., from filtered [m/s²]"], first=21, height=48)
    first, last = b.row(b.f0), b.row(b.f1)
    for f in range(b.f0, b.f1 + 1):
        r = b.row(f)
        put(raw, f"A{r}", f)
        for ws in (met, p1, p2):
            put(ws, f"A{r}", f"=Raw_px!A{r}", "0")
        for m in MARKERS:
            for a in "xy":
                c = col(m, a)
                put(raw, f"{c}{r}", float(b.raw[f"{m} {a}"].iloc[f - 1]), "0.0", color="0000FF")
                put(met, f"{c}{r}", f"=Raw_px!{c}{r}/Px_per_m" if a == "x" else f"=(Img_height-Raw_px!{c}{r})/Px_per_m", "0.0000")
                put(p1, f"{c}{r}", f"=Metres!{c}{r}" if r < first + 2 else
                    f"=a_zero*Metres!{c}{r}+a_one*Metres!{c}{r - 1}+a_two*Metres!{c}{r - 2}+b_one*{c}{r - 1}+b_two*{c}{r - 2}", "0.0000")
                put(p2, f"{c}{r}", f"=Pass_1!{c}{r}" if r > last - 2 else
                    f"=a_zero*Pass_1!{c}{r}+a_one*Pass_1!{c}{r + 1}+a_two*Pass_1!{c}{r + 2}+b_one*{c}{r + 1}+b_two*{c}{r + 2}", "0.0000")
        if first < r < last:
            h = col("Hip", "y")
            for c, s in (("U", "Metres!"), ("V", "")):
                put(p2, f"{c}{r}", f"=({s}{h}{r + 1}-2*{s}{h}{r}+{s}{h}{r - 1})*Fs^2", "0.00")
    for ws in (raw, met, p1, p2):
        mark(ws, b.row(b.off), 19)


def harmonic(b):
    ws = b.sheet("Harmonic", "Harmonic analysis of the hip height (N = 128)",
                 "It shows why the cutoff is 6 Hz. The line from the first to the last point is removed, because the FFT assumes a periodic signal.",
                 {**{c: 13 for c in "ABCDFGHIJKL"}, "E": 4})
    header(ws, 5, ["n", "Hip y, raw [mm]", "Line [mm]", "Signal − line [mm]"])
    header(ws, 5, ["Harmonic k", "Frequency [Hz]", "a_k [mm]", "b_k [mm]", "Amplitude [mm]", "Power", "Cumulative power [%]"], first=6)
    h = col("Hip", "y")
    for n in range(128):
        r = 6 + n
        put(ws, f"A{r}", n)
        put(ws, f"B{r}", f"=1000*Metres!{h}{b.row(b.end + 5 - 127 + n)}", "0.00")
        put(ws, f"C{r}", f"=$B$6+($B$133-$B$6)*A{r}/127", "0.00")
        put(ws, f"D{r}", f"=B{r}-C{r}", "0.00")
    for k in range(1, 64):
        r = 5 + k
        put(ws, f"F{r}", k)
        put(ws, f"G{r}", f"=F{r}*Fs/128", "0.00")
        for c, fn in (("H", "COS"), ("I", "SIN")):
            put(ws, f"{c}{r}", f"=2/128*SUMPRODUCT($D$6:$D$133,{fn}(2*PI()*F{r}*$A$6:$A$133/128))", "0.000")
        put(ws, f"J{r}", f"=SQRT(H{r}^2+I{r}^2)", "0.000")
        put(ws, f"K{r}", f"=J{r}^2", "0.0000")
        put(ws, f"L{r}", f"=100*SUM($K$6:K{r})/SUM($K$6:$K$68)", "0.000")
    put(ws, "N5", "Power up to the cutoff [%]", bold=True)
    put(ws, "N6", '=100*SUMIF(G6:G68,"<="&F_cut,K6:K68)/SUM(K6:K68)', "0.00", bold=True, fill=GREEN_FILL)
    ws.column_dimensions["N"].width = 28


def angles(b):
    ws = b.sheet("Angles", "5. Raw angular positions [deg]", "θ = atan2(Δy, Δx) from the distal to the proximal point, from the horizontal, counterclockwise. Excel's ATAN2 takes x first.",
                 {c: 15 for c in "ABCDEFGH"}, "C6")
    header(ws, 5, ["Frame", "Time from seat-off [s]", "θ leg", "θ thigh", "θ trunk", "Knee flexion = thigh − leg", "Hip flexion = thigh − trunk", "Trunk lean = 90 − trunk"], height=48)
    for f in range(b.f0, b.f1 + 1):
        r = b.row(f)
        put(ws, f"A{r}", f"=Raw_px!A{r}", "0")
        put(ws, f"B{r}", f"=(A{r}-Seat_off)/Fs", "0.000")
        for c, (d, p) in zip("CDE", (("Ankle", "Knee"), ("Knee", "Hip"), ("Hip", "Shoulder"))):
            dx, dy = (f"Filtered!{col(p, a)}{r}-Filtered!{col(d, a)}{r}" for a in "xy")
            put(ws, f"{c}{r}", f"=MOD(DEGREES(ATAN2({dx},{dy})),360)", "0.00")
        for c, e in zip("FGH", (f"=D{r}-C{r}", f"=D{r}-E{r}", f"=90-E{r}")):
            put(ws, f"{c}{r}", e, "0.00")
    mark(ws, b.row(b.off), 8)


POLY_FIRST = 18
BLOCK = dict(theta_leg=14, theta_thigh=20, theta_trunk=26)        # first column of each segment


def polynomials(b):
    ws = b.sheet("Polynomials", "6. Polynomial fitted to each angle, and its derivatives",
                 "θ = c0 + c1 u + … + cn uⁿ with u = 2τ − 1 and τ = time / duration. It is the same curve as a polynomial in τ; with u from −1 to 1 Excel solves it more accurately.",
                 {**{L(i): 11 for i in range(1, 32)}, "A": 15}, f"C{POLY_FIRST}")
    n = b.end - b.start + 1
    r0, r1 = POLY_FIRST, POLY_FIRST + n - 1
    put(ws, "A4", "Duration T [s]", bold=True)
    put(ws, "B4", f"={n - 1}/Fs", "0.0000")
    b.name("T_dur", "Polynomials", "B4")
    header(ws, 6, ["Coefficients", "Order n"] + [f"c{k}" for k in range(9)] + ["RMSE [deg]", "R²"], height=20)
    for i, s in enumerate(SEGMENTS):
        r, o, c = 7 + i, ORDER[s], BLOCK[s]
        y = f"${L(c)}${r0}:${L(c)}${r1}"
        put(ws, f"A{r}", SEG[s].capitalize(), bold=True)
        put(ws, f"B{r}", o, color="0000FF")
        for k in range(9):
            put(ws, f"{L(3 + k)}{r}", f"=INDEX(LINEST({y},$E${r0}:${L(4 + o)}${r1}),1,{o - k + 1})" if k <= o else 0, "0.0000")
        e = f"{L(c + 2)}{r0}:{L(c + 2)}{r1}"
        put(ws, f"L{r}", f"=SQRT(SUMSQ({e})/COUNT({e}))", "0.000")
        put(ws, f"M{r}", f"=1-SUMSQ({e})/DEVSQ({y})", "0.00000")
    put(ws, "A11", "k (first derivative)", italic=True)
    put(ws, "A12", "k (k−1) (second)", italic=True)
    for k in range(9):
        put(ws, f"{L(3 + k)}11", k)
        put(ws, f"{L(3 + k)}12", f"={L(3 + k)}11*({L(3 + k)}11-1)")
    put(ws, "A14", "ω = Σ k c_k u^(k−1) · 2/T        α = Σ k (k−1) c_k u^(k−2) · (2/T)²", italic=True)
    header(ws, 17, ["Frame", "Time [s]", "u"] + [f"u^{k}" for k in range(9)])
    for s, c in BLOCK.items():
        put(ws, f"{L(c)}16", SEG[s].capitalize(), bold=True)
        header(ws, 17, ["θ raw [deg]", "θ fitted [deg]", "Error [deg]", "ω [deg/s]", "α [deg/s²]"], first=c)
    for i in range(n):
        r, a = r0 + i, b.row(b.start + i)
        put(ws, f"A{r}", f"=Angles!A{a}", "0")
        put(ws, f"B{r}", f"=Angles!B{a}", "0.000")
        put(ws, f"C{r}", f"=2*{i}/{n - 1}-1", "0.0000")
        for k in range(9):
            put(ws, f"{L(4 + k)}{r}", 1 if k == 0 else f"=C{r}^{k}", "0.0000")
        for j, (s, c) in enumerate(BLOCK.items()):
            q = 7 + j
            put(ws, f"{L(c)}{r}", f"=Angles!{'CDE'[j]}{a}", "0.00")
            put(ws, f"{L(c + 1)}{r}", f"=SUMPRODUCT($C${q}:$K${q},$D{r}:$L{r})", "0.00")
            put(ws, f"{L(c + 2)}{r}", f"={L(c)}{r}-{L(c + 1)}{r}", "0.00")
            put(ws, f"{L(c + 3)}{r}", f"=SUMPRODUCT($D${q}:$K${q},$D$11:$K$11,$D{r}:$K{r})*2/T_dur", "0.0")
            put(ws, f"{L(c + 4)}{r}", f"=SUMPRODUCT($E${q}:$K${q},$E$12:$K$12,$D{r}:$J{r})*(2/T_dur)^2", "0")
    mark(ws, r0 + b.off - b.start, 12)


def center_of_mass(b):
    ws = b.sheet("Center_of_mass", "7. Center of mass of the body: 7 segments", "Position relative to the mean ankle. Velocity and acceleration by central differences.",
                 {**{c: 14 for c in "ABCDEFGHI"}, "K": 24, "L": 12, "M": 12, "N": 12, "O": 14}, "C6")
    header(ws, 5, ["Frame", "Time from seat-off [s]", "x [m]", "y [m]", "vx [m/s]", "vy [m/s]", "ax [m/s²]", "ay [m/s²]", "Total vertical force M(g+a) [N]"], height=48)
    header(ws, 5, ["Segment", "Mass fraction", "From", "To", "Position from the first point"], first=11, height=48)
    label = ["Feet", "Legs", "Thighs", "Trunk", "Head and neck", "Upper arms", "Forearms and hands"]
    for i, (m, p, q, w) in enumerate(BODY):
        for c, v in zip("KLMNO", (label[i], m, p, q, w)):
            put(ws, f"{c}{6 + i}", v, color="0000FF" if c in "LO" else "000000")
    put(ws, "K13", "Sum")
    put(ws, "L13", "=SUM(L6:L12)", "0.000")
    for f in range(b.f0, b.f1 + 1):
        r = b.row(f)
        put(ws, f"A{r}", f"=Raw_px!A{r}", "0")
        put(ws, f"B{r}", f"=(A{r}-Seat_off)/Fs", "0.000")
        for c, a in zip("CD", "xy"):
            terms = "+".join(f"$L${6 + i}*(Filtered!{col(p, a)}{r}*(1-$O${6 + i})+Filtered!{col(q, a)}{r}*$O${6 + i})" for i, (_, p, q, _) in enumerate(BODY))
            put(ws, f"{c}{r}", f"={terms}-Ankle_{a}", "0.0000")
            if b.f0 < f < b.f1:
                put(ws, f"{'EF'['xy'.index(a)]}{r}", f"=({c}{r + 1}-{c}{r - 1})*Fs/2", "0.000")
                put(ws, f"{'GH'['xy'.index(a)]}{r}", f"=({c}{r + 1}-2*{c}{r}+{c}{r - 1})*Fs^2", "0.00")
        if b.f0 < f < b.f1:
            put(ws, f"I{r}", f"=Mass*(Grav+H{r})", "0")
    mark(ws, b.row(b.off), 9)


# name, heading, formula. {name}: same row of another column. {n}: row; {p}: row in Polynomials; {f}: row in Filtered
def dynamics_columns():
    out = [("t", "Time from seat-off [s]", "=Polynomials!B{p}", "0.000")]
    for s, c in BLOCK.items():
        q = SEG[s]
        out += [(f"th_{q}", f"θ {q} [rad]", f"=RADIANS(Polynomials!{L(c + 1)}{{p}})", "0.000"),
                (f"w_{q}", f"ω {q} [rad/s]", f"=RADIANS(Polynomials!{L(c + 3)}{{p}})", "0.000"),
                (f"al_{q}", f"α {q} [rad/s²]", f"=RADIANS(Polynomials!{L(c + 4)}{{p}})", "0.00")]
    # acceleration of a point at unit distance on a rotating segment
    for q in SEG.values():
        out += [(f"ux_{q}", f"{q}: cos θ", f"=COS({{th_{q}}})", "0.000"), (f"uy_{q}", f"{q}: sin θ", f"=SIN({{th_{q}}})", "0.000"),
                (f"ex_{q}", f"{q}: −α sin θ − ω² cos θ", f"=-{{al_{q}}}*{{uy_{q}}}-{{w_{q}}}^2*{{ux_{q}}}", "0.00"),
                (f"ey_{q}", f"{q}: α cos θ − ω² sin θ", f"={{al_{q}}}*{{ux_{q}}}-{{w_{q}}}^2*{{uy_{q}}}", "0.00")]
    for a in "xy":
        g = "+Grav" if a == "y" else ""
        A = a.upper()
        P = lambda m: f"Filtered!{col(m, a)}{{f}}"
        out += [
            (f"k{a}", f"Knee {a} [m]", f"=L_leg*{{u{a}_leg}}", "0.000"),
            (f"h{a}", f"Hip {a} [m]", f"={{k{a}}}+L_thigh*{{u{a}_thigh}}", "0.000"),
            (f"cl{a}", f"COM leg {a} [m]", f"=0.567*L_leg*{{u{a}_leg}}", "0.000"),
            (f"ct{a}", f"COM thigh {a} [m]", f"={{k{a}}}+0.567*L_thigh*{{u{a}_thigh}}", "0.000"),
            (f"ch{a}", f"COM head, arms, trunk {a} [m]", f"={{h{a}}}+(0.497*({P('Shoulder')}+{P('Hip')})/2+0.081*{P('Ear')}+0.056*(0.564*{P('Shoulder')}+0.436*{P('Elbow')})"
             f"+0.044*(0.318*{P('Elbow')}+0.682*{P('Wrist')}))/0.678-{P('Hip')}", "0.000"),
            (f"w{a}", f"Hand (wrist) {a} [m]", f"={P('Wrist')}-Ankle_{a}", "0.000"),
            (f"al{a}", f"a leg {a} [m/s²]", f"=0.567*L_leg*{{e{a}_leg}}", "0.00"),
            (f"at{a}", f"a thigh {a} [m/s²]", f"=L_leg*{{e{a}_leg}}+0.567*L_thigh*{{e{a}_thigh}}", "0.00"),
            (f"ah{a}", f"a head, arms, trunk {a} [m/s²]", f"=L_leg*{{e{a}_leg}}+L_thigh*{{e{a}_thigh}}+0.374*L_hat*{{e{a}_trunk}}", "0.00"),
            (f"FH{A}", f"F hip {a} [N]", f"=m_hat*({{ah{a}}}{g})" + ("-Hand_BW*Mass*Grav" if a == "y" else ""), "0.0"),
            (f"FK{A}", f"F knee {a} [N]", f"=m_thigh*({{at{a}}}{g})+{{FH{A}}}", "0.0"),
            (f"FA{A}", f"F ankle {a} [N]", f"=m_leg*({{al{a}}}{g})+{{FK{A}}}", "0.0")]
    cross = lambda p, c, f: f"(({{{p}x}}-{{{c}x}})*{{{f}Y}}-({{{p}y}}-{{{c}y}})*{{{f}X}})"
    out += [
        ("MH", "M hip, both legs [N·m]", f"=I_hat*{{al_trunk}}-{cross('h', 'ch', 'FH')}-({{wx}}-{{chx}})*Hand_BW*Mass*Grav", "0.0"),
        ("MK", "M on the thigh at the knee [N·m]", f"=I_thigh*{{al_thigh}}+{{MH}}-{cross('k', 'ct', 'FK')}+{cross('h', 'ct', 'FH')}", "0.0"),
        ("MA", "M ankle, both legs [N·m]", "=I_leg*{al_leg}+{MK}-((0-{clx})*{FAY}-(0-{cly})*{FAX})+" + cross("k", "cl", "FK"), "0.0"),
        ("GRF", "Vertical floor force [N]", "={FAY}+m_feet*Grav", "0"),
        ("COP", "Center of pressure from the ankle [cm]", "=100*{MA}/{GRF}", "0.0"),
        ("hip", "HIP extensor moment per leg [N·m/kg]", "={MH}/2/Mass", "0.000"),
        ("knee", "KNEE extensor moment per leg [N·m/kg]", "=-{MK}/2/Mass", "0.000"),
        ("ankle", "ANKLE plantarflexor moment per leg [N·m/kg]", "={MA}/2/Mass", "0.000"),
        ("Rh", "Hip force per leg [N]", "=SQRT({FHX}^2+{FHY}^2)/2", "0"),
        ("Rk", "Knee force per leg [N]", "=SQRT({FKX}^2+{FKY}^2)/2", "0"),
        ("Ra", "Ankle force per leg [N]", "=SQRT({FAX}^2+{FAY}^2)/2", "0")]
    return out


def dynamics(b):
    cols = dynamics_columns()
    where = {c[0]: L(2 + i) for i, c in enumerate(cols)}
    ws = b.sheet("Inverse_dynamics", "8. Inverse dynamics: trunk → thigh → leg", "ΣF = m a and ΣM = I α for each segment. Origin at the ankle. Results in the last columns (green). Use them only up to 0.4 s: the hand force is taken as constant, but it is known only near 0.15 s.",
                 {L(i): 12 for i in range(1, len(cols) + 2)}, "C6")
    header(ws, 5, ["Frame"] + [c[1] for c in cols], height=78)
    first, last = 6, 6 + b.end - 10 - b.off
    for i, f in enumerate(range(b.off, b.end - 9)):
        r = 6 + i
        put(ws, f"A{r}", f"=Raw_px!A{b.row(f)}", "0")
        ref = {k: f"{c}{r}" for k, c in where.items()}
        for key, _, formula, fmt in cols:
            put(ws, f"{where[key]}{r}", formula.format(**ref, p=POLY_FIRST + f - b.start, f=b.row(f)), fmt,
                fill=GREEN_FILL if key in ("hip", "knee", "ankle", "Rh", "Rk", "Ra") else None)
    return where, first, last


def hand_force(b):
    ws = b.sheet("Hand_force", "Hand force: the 15 trials", "Hands = total force (video) − force on the feet (scale). The blue values come from Python: the scale must first be corrected with a model (src/step6_hand_force.py).",
                 dict(A=34, B=18, C=18, D=18, E=4, F=46, G=14))
    r = pd.read_csv(TABLES / "hand_force.csv")
    header(ws, 5, ["Trial", "Total [kg]", "Feet [kg]", "Total − feet [kg]"], height=20)
    for i, q in enumerate(r.itertuples()):
        put(ws, f"A{6 + i}", q.Trial)
        put(ws, f"B{6 + i}", q.total_kg, "0.0", color="0000FF")
        put(ws, f"C{6 + i}", q.feet_kg, "0.0", color="0000FF")
        put(ws, f"D{6 + i}", f"=B{6 + i}-C{6 + i}", "0.0")
    na = int((r.Trial.str[0] == "A").sum())
    A, B = f"D6:D{5 + na}", f"D{6 + na}:D{5 + len(r)}"
    for i, (t, e, f) in enumerate((("Mean of A: hands + error of the method [kg]", f"=AVERAGE({A})", "0.0"),
                                   ("Mean of B: no hands, only error [kg]", f"=AVERAGE({B})", "0.0"),
                                   ("Hand force in A [kg]", "=G6-G7", "0.0"), ("Hand force [N]", "=G8*Grav", "0"),
                                   ("Hand force, fraction of body weight", "=G8/Mass", "0.0%"),
                                   ("Standard error [kg]", f"=SQRT(VAR({A})/COUNT({A})+VAR({B})/COUNT({B}))", "0.00"))):
        put(ws, f"F{6 + i}", t, bold=i in (2, 4))
        put(ws, f"G{6 + i}", e, f, bold=i in (2, 4), fill=GREEN_FILL if i in (2, 4) else None)
    put(ws, "F13", "95 % interval, from Python: 4.5 to 20 kg", italic=True, color="555555")


VARIABLES = [("Hip extensor moment [N·m/kg]", "hip_moment", "hip", "0.000"), ("Knee extensor moment [N·m/kg]", "knee_moment", "knee", "0.000"),
             ("Ankle plantarflexor moment [N·m/kg]", "ankle_moment", "ankle", "0.000"), ("Hip force [N]", "hip_force_N", "Rh", "0.0"),
             ("Knee force [N]", "knee_force_N", "Rk", "0.0"), ("Ankle force [N]", "ankle_force_N", "Ra", "0.0")]


def all_trials(b):
    ws = b.sheet("All_trials", "Comparison of A and B: the 15 trials", "The blue values come from Python (same calculation for every trial). Means, changes and p values are formulas.",
                 {"A": 26, **{c: 17 for c in "BCDEFGHI"}})
    ang, com = pd.read_csv(TABLES / "segment_angles.csv"), pd.read_csv(TABLES / "center_of_mass.csv")
    move = lambda d, t: d[(d.Trial == t) & (d.Frame >= EVENTS[t][0]) & (d.Frame <= EVENTS[t][2])]
    header(ws, 5, ["Trial"] + [v[0] for v in VARIABLES] + ["Maximum trunk lean [deg]", "Peak upward velocity of the COM [m/s]"], height=48)
    data = s7.table()
    for i, t in enumerate(TRIALS):
        put(ws, f"A{6 + i}", t)
        v = [data.loc[t, k[1]] for k in VARIABLES] + [move(ang, t).trunk_lean.max(), move(com, t).vy.max()]
        for c, x, fmt in zip("BCDEFGHI", v, [k[3] for k in VARIABLES] + ["0.0", "0.000"]):
            put(ws, f"{c}{6 + i}", round(float(x), 5), fmt, color="0000FF")
    na, n = sum(t[0] == "A" for t in TRIALS), len(TRIALS)
    for c, fmt in zip("BCDEFGHI", [k[3] for k in VARIABLES] + ["0.0", "0.000"]):
        A, B = f"{c}6:{c}{5 + na}", f"{c}{6 + na}:{c}{5 + n}"
        for j, (t, e, f) in enumerate((("Mean A: hands on table", f"=AVERAGE({A})", fmt), ("SD A", f"=STDEV({A})", fmt),
                                       ("Mean B: arms crossed", f"=AVERAGE({B})", fmt), ("SD B", f"=STDEV({B})", fmt),
                                       ("Change, A vs. B", f"={c}{7 + n}/{c}{9 + n}-1", "0.0%"), ("p (Welch t-test)", f"=TTEST({A},{B},2,3)", '[<0.001]"< 0.001";0.000'))):
            put(ws, f"A{7 + n + j}", t, bold=True, fill=LIGHT)
            put(ws, f"{c}{7 + n + j}", e, f, bold=j in (0, 2, 4), fill=GREEN_FILL if j == 4 else LIGHT)


def results(b, where, first, last):
    ws = b.sheet("Results", f"Results of trial {b.trial}, and check with Python", "Excel and Python must give the same. Small differences: Python rounds the intermediate files and filters the complete video.",
                 dict(A=48, B=16, C=16, D=16, E=60))
    header(ws, 5, ["At the instant T_eval after seat-off", "Excel", "Python", "Difference"], height=20)
    put(ws, "E5", "Linear interpolation between the two frames around T_eval", italic=True, color="555555")
    python = s7.at(b.trial, HAND_FORCE if b.trial[0] == "A" else 0)
    r = 6
    for label, key, c, fmt in VARIABLES:
        rng = f"Inverse_dynamics!${where[c]}${first}:${where[c]}${last}"
        i = "INT(T_eval*Fs)"
        put(ws, f"A{r}", label, bold=r < 8)
        put(ws, f"B{r}", f"=INDEX({rng},{i}+1)+(T_eval*Fs-{i})*(INDEX({rng},{i}+2)-INDEX({rng},{i}+1))", fmt, bold=r < 8, fill=GREEN_FILL)
        put(ws, f"C{r}", round(float(python[key]), 5), fmt, color="0000FF")
        put(ws, f"D{r}", f"=B{r}-C{r}", "0.0000")
        r += 1
    r += 1
    header(ws, r, ["During the movement", "Excel", "Python", "Difference"], height=20)
    ang, com = pd.read_csv(TABLES / "segment_angles.csv"), pd.read_csv(TABLES / "center_of_mass.csv")
    pick = lambda d, k: float(d[(d.Trial == b.trial) & (d.Frame >= b.start) & (d.Frame <= b.end)][k].max())
    a, z = b.row(b.start), b.row(b.end)
    for label, e, p, fmt in (("Maximum trunk lean [deg]", f"=MAX(Angles!H{a}:H{z})", pick(ang, "trunk_lean"), "0.00"),
                             ("Maximum hip flexion [deg]", f"=MAX(Angles!G{a}:G{z})", pick(ang, "hip_flexion"), "0.00"),
                             ("Peak forward velocity of the COM [m/s]", f"=MAX(Center_of_mass!E{a}:E{z})", pick(com, "vx"), "0.000"),
                             ("Peak upward velocity of the COM [m/s]", f"=MAX(Center_of_mass!F{a}:F{z})", pick(com, "vy"), "0.000")):
        r += 1
        put(ws, f"A{r}", label)
        put(ws, f"B{r}", e, fmt, fill=GREEN_FILL)
        put(ws, f"C{r}", round(p, 5), fmt, color="0000FF")
        put(ws, f"D{r}", f"=B{r}-C{r}", "0.0000")
    if b.trial[0] == "A":
        put(ws, f"A{r + 2}", "The Python values use a hand force of 18 % of the body weight. If you change it in Parameters, the difference is the effect of that change.", italic=True, color="555555")


def scatter(title, ylabel, series, xlabel="time from seat-off [s]", low=None):
    c = ScatterChart()
    c.title, c.style, c.height, c.width = title, 2, 8.5, 16
    c.x_axis.title, c.y_axis.title = xlabel, ylabel
    c.x_axis.delete = c.y_axis.delete = False
    c.roundedCorners = False
    c.x_axis.number_format, c.y_axis.number_format = "0.0", "General"
    c.x_axis.majorGridlines = None
    c.x_axis.tickLblPos = "low"
    c.x_axis.crosses = "min"          # the vertical axis stays at the left
    c.y_axis.crosses = "min"
    c.y_axis.scaling.min = low
    for x, y, name, color, width in series:
        s = Series(y, x, title=name)
        s.graphicalProperties.line.solidFill = color
        s.graphicalProperties.line.width = int(12700 * width)
        s.marker.symbol, s.smooth = "none", False
        if width == 4:                    # raw data: hollow circles, so the fitted line is always visible
            s.graphicalProperties.line.solidFill = None
            s.graphicalProperties.line.noFill = True
            s.marker.symbol, s.marker.size = "circle", 5
            s.marker.graphicalProperties.noFill = True
            s.marker.graphicalProperties.line.solidFill = color
        c.series.append(s)
    c.legend.position = "b"
    c.legend.overlay = c.title.overlay = c.x_axis.title.overlay = c.y_axis.title.overlay = False
    return c


def charts(b, where, first, last):
    ws = b.sheet("Charts", f"Charts of trial {b.trial}", "They follow the formulas of the other sheets.")
    s = b.wb
    ref = lambda sheet, column, r0, r1: Reference(s[sheet], range_string=f"'{sheet}'!${column}${r0}:${column}${r1}")
    a, z = b.row(b.start), b.row(b.end)
    t = ref("Angles", "B", a, z)
    h = col("Hip", "y")
    ws.add_chart(scatter("Hip height", "m", [(t, ref("Metres", h, a, z), "raw", "E0A58F", 4), (t, ref("Filtered", h, a, z), "filtered, 6 Hz", NAVY, 1.5)], low=.6), "A4")
    ws.add_chart(scatter("Vertical acceleration of the hip", "m/s²", [(t, ref("Filtered", "U", a, z), "from raw", "D98B6F", 1), (t, ref("Filtered", "V", a, z), "from filtered", NAVY, 2)]), "K4")
    p0, p1 = POLY_FIRST, POLY_FIRST + b.end - b.start
    tp, lines = ref("Polynomials", "B", p0, p1), []
    for q, light, dark in (("theta_leg", "A9CDB3", "1E6B34"), ("theta_thigh", "E0A58F", "A64B2A"), ("theta_trunk", "A9B4BF", NAVY)):
        c = BLOCK[q]
        lines += [(tp, ref("Polynomials", L(c), p0, p1), f"{SEG[q]}, raw", light, 4), (tp, ref("Polynomials", L(c + 1), p0, p1), f"{SEG[q]}, polynomial", dark, 1.5)]
    ws.add_chart(scatter("Raw angle and fitted polynomial", "deg", lines), "A22")
    last = first + int(.4 * FS)           # the results are used only up to 0.4 s
    td = ref("Inverse_dynamics", "B", first, last)
    ws.add_chart(scatter("Joint moments per leg, up to 0.4 s", "N·m/kg", [(td, ref("Inverse_dynamics", where[k], first, last), k, c, 2.25)
                                                           for k, c in (("hip", "A64B2A"), ("knee", "1E6B34"), ("ankle", "5B2A86"))]), "K22")


def guide(b):
    ws = b.sheet("Guide", "Standing up from a chair: the calculation, step by step", f"Trial {b.trial}: {'hands on the table' if b.trial[0] == 'A' else 'arms crossed'}. Click any cell to see its formula.",
                 dict(A=22, B=95))
    header(ws, 4, ["Sheet", "What it does"], height=20)
    for i, (n, t) in enumerate((
            ("Parameters", "All the constants: calibration, filter coefficients, masses, lengths, hand force"),
            ("Raw_px", "Points of MediaPipe, in pixels"), ("Metres", "Pixels to metres"),
            ("Pass_1, Filtered", "Butterworth filter at 6 Hz, forward and backward"),
            ("Harmonic", "Harmonic analysis (N = 128): why the cutoff is 6 Hz"),
            ("Angles", "Raw angular position of each segment"),
            ("Polynomials", "Polynomial fitted to each angle, angular velocity and acceleration"),
            ("Center_of_mass", "Position, velocity and acceleration of the center of mass"),
            ("Inverse_dynamics", "Forces and moments of the hip, the knee and the ankle"),
            ("Results", "Final values of this trial, compared with Python"),
            ("Hand_force", "How we estimate the hand force from the 15 trials"),
            ("All_trials", "Comparison of the two conditions, with the p values"), ("Charts", "Charts of this trial"))):
        put(ws, f"A{5 + i}", n, bold=True)
        put(ws, f"B{5 + i}", t)
    for i, (fill, color, t) in enumerate(((None, "0000FF", "Blue text: data, or values copied from Python"), (None, "000000", "Black text: formulas"),
                                          (YELLOW, "000000", "Yellow row: seat-off, time zero"), (GREEN_FILL, "000000", "Green: results"))):
        put(ws, f"A{20 + i}", "Example", color=color, fill=fill)
        put(ws, f"B{20 + i}", t)
    put(ws, "A25", "You can change", bold=True)
    put(ws, "B25", "In Parameters: the hand force, the cutoff frequency, the calibration and the mass. Do not change the frames.")
    put(ws, "A26", "Not in this file", bold=True)
    put(ws, "B26", "The residual analysis and the model of the scale. They need many repeated calculations and are in src/step1_cutoff.py and src/step6_hand_force.py.")


def main():
    trial = sys.argv[1] if len(sys.argv) > 1 else "A1"
    if trial not in TRIALS:
        sys.exit(f"Choose one of {TRIALS}")
    b = Book(trial)
    guide(b)
    parameters(b)
    points(b)
    harmonic(b)
    angles(b)
    polynomials(b)
    center_of_mass(b)
    where, first, last = dynamics(b)
    results(b, where, first, last)
    hand_force(b)
    all_trials(b)
    charts(b, where, first, last)
    out = ROOT / "excel" / f"Step_by_step_{trial}.xlsx"
    out.parent.mkdir(exist_ok=True)
    b.wb.save(out)
    print("Written", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
