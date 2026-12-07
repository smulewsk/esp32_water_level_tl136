// Waterproof (IP65-style) enclosure for esp32c6_tl136.
// part = "case" | "lid" | "gasket" | "all" (assembled preview)
// Print: case upright, lid flat with the tongue facing up, gasket in TPU (95A), 0.2 mm layers, 4+ perimeters.
part = "all";

// ---- PCB (from the KiCad board) ----
// Orientation: the case is drawn in OpenSCAD's right-handed frame (top view: x right, y up) while
// hole positions below are in KiCad coordinates (y down). The real board therefore sits rotated
// by 180° compared with the KiCad view (fits because the holes are symmetric in x): the antenna
// edge of the board is at the y = 0 wall, the ESP32 module next to the left wall (x = 0) and J2
// (TL-136 loop) next to the right wall (x = out_w).
pcb_w = 90;  pcb_d = 72;  pcb_t = 1.6;
holes = [[3.5, 3.5], [86.5, 3.5], [3.5, 43.5], [86.5, 43.5]];   // M3 holes, PCB coordinates (mm)
// Rest pads (no screw) under the lower part of the board, which carries the 18650 holder:
// two bottom corners and one under the holder between its plastic pegs (x 17.0 / 72.7) and
// away from the THT pin tails of BT1 (x 8.6 / 81.5, y 59.3).
supports = [[3.5, 68.5], [86.5, 68.5], [45, 59.3]];
support_d = 6;

// ---- case ----
clear     = 1.0;    // PCB-to-wall gap
wall      = 4;
floor_t   = 3;
standoff  = 4;      // leaves room for THT pin tails under the PCB
top_room  = 27;     // above PCB: 18650 holder (~21 mm) + margin
lid_t     = 4;
strip     = 9;      // extra inner space left/right of the PCB for the lid-screw posts
r_out     = 4;

// ---- seal: tongue-and-groove with TPU gasket ----
groove_w  = 2.4;  groove_d = 3.0;
tongue_w  = 1.8;  tongue_h = 1.2;
gasket_w  = 2.0;  gasket_t = 2.4;      // gasket ring cross-section (0.6 mm compression)

// ---- screws (M3 heat-set inserts in the lid posts and PCB standoffs) ----
post_d = 8;   lid_screw_hole = 3.4;  insert_hole = 4.2;  insert_depth = 8;
pcb_pilot   = 4.2;
ear_hole    = 5.5; ear_w = 16;     // ear length beyond the wall
ear_t = 5;  ear_wd = 22;  ear_rib = 14;   // thickness, width, gusset height up the wall

// ---- openings on the left (x = 0) wall ----
// PG9 gland in the middle of the left wall. USB panel socket next to the ESP32 module, towards y = 0,
// past the end of the module's antenna (antenna area ends at y ~ 16.6 in case coordinates).
// The USB socket is mounted upright (long side vertical) so it fits between the gland and the lid-screw post.
gland_d   = 15.2;   // PG9 thread hole
gland_af  = 22;     // clearance kept around the gland for its hex / locknut (wrench)
usb_dy    = 20;     // USB socket centre to gland centre (towards y = 0)
usb_body_w = 12.0;  usb_body_h = 5.3;   // panel socket body (from the datasheet drawing)
usb_fl_w   = 15.6;  usb_fl_h   = 8.9;   // flange
usb_fl_t   = 1.0;                       // flange pocket depth (flange is 2 mm thick, rest stands proud)
usb_tol    = 0.25;
port_z    = 21;     // hole axis height above the case floor

inner_w = pcb_w + 2 * clear + 2 * strip;  inner_d = pcb_d + 2 * clear;
out_w = inner_w + 2 * wall;   out_d = inner_d + 2 * wall;
pcb_z = floor_t + standoff;
case_h = pcb_z + pcb_t + top_room;
off = wall + clear;
off_x = off + strip;                              // PCB origin in case coordinates (x)

module rr(w, d, r, h) {
    hull() for (x = [r, w - r], y = [r, d - r]) translate([x, y, 0]) cylinder(r = r, h = h, $fn = 48);
}
// centred rectangle, extruded along +z
module slot(w, h, l) {
    translate([-w / 2, -h / 2, 0]) cube([w, h, l]);
}
module ring(w, d, r, h, t) {
    difference() { rr(w, d, r, h); translate([t, t, -1]) rr(w - 2 * t, d - 2 * t, max(r - t, 0.5), h + 2); }
}

// lid-screw posts inside the cavity, in the side strips
tabs = [for (x = [wall + strip / 2, out_w - wall - strip / 2], y = [wall + 6, out_d - wall - 6]) [x, y]];
gland_y = out_d / 2;            // centre of the left wall
usb_y   = gland_y - usb_dy;     // beside the ESP32 module
// keep-out checks (printed in the console)
echo(str("USB flange to gland hex gap: ", (gland_y - gland_af / 2) - (usb_y + (usb_fl_h + usb_tol) / 2), " mm"));
echo(str("USB body to lid-screw post gap: ", (usb_y - (usb_body_h + usb_tol) / 2) - (wall + 6 + post_d / 2), " mm"));
echo(str("USB body to antenna end (y 16.6): ", (usb_y - (usb_body_h + usb_tol) / 2) - (off + 11.6), " mm"));
g_off = (wall - groove_w) / 2;

// ear on a wall face at x = 0, centred on y = 0, pointing to -x; rotated onto the top and bottom walls below
module ear() {
    hull() {
        translate([-ear_w + ear_wd / 2, 0, 0]) cylinder(d = ear_wd, h = ear_t, $fn = 48);
        translate([1, -ear_wd / 2, 0]) cube([1, ear_wd, ear_t]);
    }
    // gusset up the wall
    hull() {
        translate([1, -ear_wd / 2 + 2, 0]) cube([1, ear_wd - 4, ear_rib]);
        translate([-ear_w + ear_wd / 2 + 3, -ear_wd / 2 + 4, 0]) cube([1, ear_wd - 8, ear_t]);
    }
}
module ear_hole_cut() {
    translate([-ear_w + ear_wd / 2, 0, -1]) cylinder(d = ear_hole, h = ear_t + 2, $fn = 32);
    translate([-ear_w + ear_wd / 2, 0, ear_t - 2.5]) cylinder(d1 = ear_hole, d2 = 10.5, h = 2.6, $fn = 32);   // countersink for the screw head
}

module case() {
    difference() {
        union() {
            difference() {
                union() {
                    rr(out_w, out_d, r_out, case_h);
                    // mounting ears on the top and bottom walls (the right wall carries the gland and USB)
                    translate([out_w / 2, 0, 0]) rotate([0, 0, 90]) ear();
                    translate([out_w / 2, out_d, 0]) rotate([0, 0, -90]) ear();
                }
                translate([wall, wall, floor_t]) rr(inner_w, inner_d, 1, case_h);
            }
            // lid-screw posts inside the cavity
            for (t = tabs) translate([t[0], t[1], floor_t - 0.01]) cylinder(d = post_d, h = case_h - floor_t + 0.01, $fn = 40);
        }
        // gasket groove in the rim
        translate([g_off, g_off, case_h - groove_d])
            ring(out_w - 2 * g_off, out_d - 2 * g_off, r_out - 1.5, groove_d + 1, groove_w);
        for (t = tabs) translate([t[0], t[1], case_h - insert_depth]) cylinder(d = insert_hole, h = insert_depth + 1, $fn = 24);
        translate([out_w / 2, 0, 0]) rotate([0, 0, 90]) ear_hole_cut();
        translate([out_w / 2, out_d, 0]) rotate([0, 0, -90]) ear_hole_cut();
        // PG9 gland, left wall centre
        translate([-1, gland_y, port_z]) rotate([0, 90, 0]) cylinder(d = gland_d, h = wall + 2, $fn = 48);
        // USB panel socket, upright: long side along z
        translate([-1, usb_y, port_z]) rotate([0, 90, 0]) slot(usb_body_w + usb_tol, usb_body_h + usb_tol, wall + 2);
        translate([-1, usb_y, port_z]) rotate([0, 90, 0]) slot(usb_fl_w + usb_tol, usb_fl_h + usb_tol, usb_fl_t + 1);
    }
    // PCB standoffs with M3 heat-set inserts
    for (h = holes) translate([off_x + h[0], off + h[1], floor_t - 0.01]) difference() {
        cylinder(d = 8, h = standoff + 0.01, $fn = 32);
        translate([0, 0, 0.5]) cylinder(d = pcb_pilot, h = standoff + 1, $fn = 24);
    }
    // PCB rest pads, same height as the standoffs
    for (sp = supports) translate([off_x + sp[0], off + sp[1], floor_t - 0.01])
        cylinder(d = support_d, h = standoff + 0.01, $fn = 32);
}

// plate z = 0..lid_t, tongue below the plate (z < 0)
module lid() {
    difference() {
        union() {
            rr(out_w, out_d, r_out, lid_t);
            translate([g_off + (groove_w - tongue_w) / 2, g_off + (groove_w - tongue_w) / 2, -tongue_h])
                ring(out_w - 2 * g_off - (groove_w - tongue_w), out_d - 2 * g_off - (groove_w - tongue_w),
                     r_out - 1.5, tongue_h + 0.01, tongue_w);
        }
        for (t = tabs) translate([t[0], t[1], -2]) cylinder(d = lid_screw_hole, h = lid_t + 3, $fn = 24);
        for (t = tabs) translate([t[0], t[1], lid_t - 2.5]) cylinder(d = 6.2, h = 3, $fn = 24);   // screw head recess
    }
}

// ring centred in the groove
module gasket() {
    translate([g_off + (groove_w - gasket_w) / 2, g_off + (groove_w - gasket_w) / 2, 0])
        ring(out_w - 2 * g_off - (groove_w - gasket_w), out_d - 2 * g_off - (groove_w - gasket_w),
             r_out - 1.5, gasket_t, gasket_w);
}

if (part == "case") case();
else if (part == "lid") translate([0, 0, lid_t]) mirror([0, 0, 1]) lid();   // plate on the bed, tongue up
else if (part == "gasket") gasket();
else {
    case();
    color("black") translate([0, 0, case_h - groove_d]) gasket();
    color("orange", 0.5) translate([0, 0, case_h]) lid();
}
