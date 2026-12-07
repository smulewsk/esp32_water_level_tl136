#!/usr/bin/env python3
"""Build JLCPCB fabrication + assembly files into fab/ (gerbers, drill, BOM, CPL, zip).

Run from the project directory: python3 tools/make_fab.py
Parts that JLC cannot place (through-hole parts, U1 module) are listed in fab/NOT_ASSEMBLED.txt.
"""
import csv, json, os, re, shutil, subprocess, zipfile

KCLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
PCB = "esp32c6_tl136.kicad_pcb"
OUT = "fab"
GERB = os.path.join(OUT, "gerber")

# (value, footprint) -> (LCSC part number, manufacturer part). Verified against the LCSC/JLC catalogue.
R = "Resistor_SMD:R_0603_1608Metric"
C6 = "Capacitor_SMD:C_0603_1608Metric"
C8 = "Capacitor_SMD:C_0805_2012Metric"
LCSC = {
    ("5.1k", R): ("C23186", "0603WAF5101T5E"),
    ("2.4k", R): ("C22940", "0603WAF2401T5E"),
    ("1k", R): ("C21190", "0603WAF1001T5E"),
    ("10k", R): ("C25804", "0603WAF1002T5E"),
    ("100", R): ("C22775", "0603WAF1000T5E"),
    ("100k", R): ("C25803", "0603WAF1003T5E"),
    ("390k", R): ("C23150", "0603WAF3903T5E"),
    ("100 0.1%", R): ("C122970", "RT0603BRD07100RL"),
    ("100nF", C6): ("C30926", "0603B104K500NT"),
    ("1uF", C6): ("C15849", "CL10A105KB8NNNC"),
    ("4.7uF", C6): ("C19666", "CL10A475KO8NNNC"),
    ("10uF", C8): ("C15850", "CL21A106KAYNNNE"),
    ("22uF", C8): ("C45783", "CL21A226MAQNNNE"),
    ("10uF/50V", "Capacitor_SMD:C_1206_3216Metric"): ("C13585", "CL31A106KBHNNNE"),
    ("AO3401A", "Package_TO_SOT_SMD:SOT-23"): ("C15127", "AO3401A"),
    ("AO3400A", "Package_TO_SOT_SMD:SOT-23"): ("C20917", "AO3400A"),
    ("2N7002", "Package_TO_SOT_SMD:SOT-23"): ("C8545", "2N7002"),
    ("BAT54S", "Package_TO_SOT_SMD:SOT-23"): ("C408389", "BAT54S"),
    ("DW01A", "Package_TO_SOT_SMD:SOT-23-6"): ("C351410", "DW01A"),
    ("USBLC6-2SC6", "Package_TO_SOT_SMD:SOT-23-6"): ("C7519", "USBLC6-2SC6"),
    ("MT3608", "Package_TO_SOT_SMD:SOT-23-6"): ("C84817", "MT3608"),
    ("AP2112K-3.3", "Package_TO_SOT_SMD:SOT-23-5"): ("C51118", "AP2112K-3.3TRG1"),
    ("TP4056", "Package_SO:SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.3mm"): ("C16581", "TP4056-42-ESOP8"),
    ("SS14", "Diode_SMD:D_SMA"): ("C2480", "SS14"),
    ("SMAJ28CA", "Diode_SMD:D_SMA"): ("C5119571", "SMAJ28CA"),
    ("22uH", "Inductor_SMD:L_Taiyo-Yuden_NR-40xx"): ("C18222010", "MNR4018T220MT"),
    ("CHG", "LED_SMD:LED_0603_1608Metric"): ("C2286", "KT-0603R"),
    ("STATUS", "LED_SMD:LED_0603_1608Metric"): ("C2286", "KT-0603B"),
    ("DONE", "LED_SMD:LED_0603_1608Metric"): ("C7371903", "XL-1608UGC-06A"),
    ("BOOT", "Button_Switch_SMD:SW_SPST_PTS645Sx43SMTR92"): ("C221880", "PTS645SM43SMTR92LFS"),
}
# not placed by JLC: through-hole parts (hand-solder) and the module (not in the JLC library)
SKIP = {"J1": "THT, JST B6B-PH-K, hand-solder", "J2": "THT, 5.08 mm terminal block, hand-solder",
        "BT1": "THT, 18650 holder (MPD BH-18650-PC or equivalent), hand-solder",
        "U1": "ESP32-C6-WROOM-1-N8 is not in the JLC parts library: consign it or solder by hand"}

# rotation corrections to match JLC's part orientation (KiCad rot + offset); verify in the JLC 3D preview
ROT = [(r"^SOT-23", 180), (r"^SOIC-8", 270), (r"^LED_0603", 180), (r"^D_SMA", 180)]
# Additional JLC preview corrections by LCSC part number.
PART_ROT = {"C7519": 90, "C351410": 90, "C84817": 90, "C51118": 90, "C2286": 180, "C2480": 180}

def sh(*a):
    subprocess.run(a, check=True, stdout=subprocess.DEVNULL)

def main():
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(GERB)
    sh(KCLI, "pcb", "export", "gerbers", "-o", GERB + "/", "-l",
       "F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts",
       "--subtract-soldermask", "--no-x2", PCB)
    sh(KCLI, "pcb", "export", "drill", "-o", GERB + "/", "--format", "excellon", "--drill-origin", "absolute",
       "--excellon-units", "mm", "--excellon-separate-th", "--generate-map", "--map-format", "gerberx2", PCB)

    D = json.load(open("esp32c6_tl136.design.json"))
    parts = {p["ref"]: p for p in D["parts"]}
    groups, missing = {}, []
    for ref, p in parts.items():
        if ref in SKIP:
            continue
        key = (p["value"], p["fp"])
        if key not in LCSC:
            missing.append(ref)
            continue
        groups.setdefault(key, []).append(ref)
    if missing:
        raise SystemExit("no LCSC number for: %s" % missing)

    def natkey(r):
        return (re.sub(r"\d+", "", r), int(re.sub(r"\D", "", r)))
    with open(os.path.join(OUT, "BOM_JLCPCB.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for key in sorted(groups, key=lambda k: natkey(sorted(groups[k], key=natkey)[0])):
            refs = sorted(groups[key], key=natkey)
            w.writerow([key[0] + " (" + LCSC[key][1] + ")", ",".join(refs), key[1].split(":")[1], LCSC[key][0]])

    pos = os.path.join(OUT, "_pos.csv")
    sh(KCLI, "pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both", "--smd-only", "-o", pos, PCB)
    with open(pos) as fi, open(os.path.join(OUT, "CPL_JLCPCB.csv"), "w", newline="") as fo:
        w = csv.writer(fo)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for row in csv.DictReader(fi):
            ref = row["Ref"]
            if ref in SKIP or ref not in parts:
                continue
            fp = parts[ref]["fp"].split(":")[1]
            key = (parts[ref]["value"], parts[ref]["fp"])
            rot = float(row["Rot"]) + sum(o for pat, o in ROT if re.match(pat, fp)) + PART_ROT.get(LCSC[key][0], 0)
            w.writerow([ref, row["PosX"] + "mm", row["PosY"] + "mm", "Top" if row["Side"] == "top" else "Bottom", int(rot) % 360])
    os.remove(pos)

    with open(os.path.join(OUT, "NOT_ASSEMBLED.txt"), "w") as f:
        f.write("Parts not placed by JLCPCB (leave out of the order or solder by hand):\n")
        for r, why in SKIP.items():
            f.write("%s: %s\n" % (r, why))

    with zipfile.ZipFile(os.path.join(OUT, "gerbers.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for fn in sorted(os.listdir(GERB)):
            if not fn.endswith((".gbrjob", ".pdf", ".svg")):
                z.write(os.path.join(GERB, fn), fn)
    print("done:", sorted(os.listdir(OUT)))

main()
