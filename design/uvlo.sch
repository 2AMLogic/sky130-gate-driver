v {xschem version=3.4.7 file_version=1.2}
G {}
K {}
V {}
S {}
E {}
C {devices/iopin.sym} 0 0 0 0 {name=p1 lab=VDDH}
C {devices/iopin.sym} 0 40 0 0 {name=p2 lab=GND}
C {devices/opin.sym} 0 80 0 0 {name=p3 lab=EN}
T {uvlo: VDDH under-voltage lockout supervisor (Vbe / dVbe reference, Schmitt hysteresis by divider switching)} 60 200 0 0 0.33 0.33 {}
T {EN = VDDH-domain active-high enable for the output stage; EN = 0 whenever VDDH is below the release level, reference unstarted included} 60 240 0 0 0.33 0.33 {}
T {Sizing and the offset-gain table: design/uvlo.md} 60 280 0 0 0.33 0.33 {}
T {* bandgap core: PMOS sources (gates NB), Q1 2 units, Q2 48 units, Q3 2 units} 60 800 0 0 0.33 0.33 {}
C {sky130_fd_pr/pnp_05v5.sym} 400 1200 0 0 {name=Q1A model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 420 1170 2 0 {name=l1 lab=A}
C {devices/lab_pin.sym} 380 1200 0 0 {name=l2 lab=GND}
C {devices/lab_pin.sym} 420 1230 2 0 {name=l3 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 1100 1200 0 0 {name=Q1B model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 1120 1170 2 0 {name=l4 lab=A}
C {devices/lab_pin.sym} 1080 1200 0 0 {name=l5 lab=GND}
C {devices/lab_pin.sym} 1120 1230 2 0 {name=l6 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 400 1600 0 0 {name=Q201 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 420 1570 2 0 {name=l7 lab=E2}
C {devices/lab_pin.sym} 380 1600 0 0 {name=l8 lab=GND}
C {devices/lab_pin.sym} 420 1630 2 0 {name=l9 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 1100 1600 0 0 {name=Q202 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 1120 1570 2 0 {name=l10 lab=E2}
C {devices/lab_pin.sym} 1080 1600 0 0 {name=l11 lab=GND}
C {devices/lab_pin.sym} 1120 1630 2 0 {name=l12 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 400 2000 0 0 {name=Q203 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 420 1970 2 0 {name=l13 lab=E2}
C {devices/lab_pin.sym} 380 2000 0 0 {name=l14 lab=GND}
C {devices/lab_pin.sym} 420 2030 2 0 {name=l15 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 1100 2000 0 0 {name=Q204 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 1120 1970 2 0 {name=l16 lab=E2}
C {devices/lab_pin.sym} 1080 2000 0 0 {name=l17 lab=GND}
C {devices/lab_pin.sym} 1120 2030 2 0 {name=l18 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 400 2400 0 0 {name=Q205 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 420 2370 2 0 {name=l19 lab=E2}
C {devices/lab_pin.sym} 380 2400 0 0 {name=l20 lab=GND}
C {devices/lab_pin.sym} 420 2430 2 0 {name=l21 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 1100 2400 0 0 {name=Q206 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 1120 2370 2 0 {name=l22 lab=E2}
C {devices/lab_pin.sym} 1080 2400 0 0 {name=l23 lab=GND}
C {devices/lab_pin.sym} 1120 2430 2 0 {name=l24 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 400 2800 0 0 {name=Q207 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 420 2770 2 0 {name=l25 lab=E2}
C {devices/lab_pin.sym} 380 2800 0 0 {name=l26 lab=GND}
C {devices/lab_pin.sym} 420 2830 2 0 {name=l27 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 1100 2800 0 0 {name=Q208 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 1120 2770 2 0 {name=l28 lab=E2}
C {devices/lab_pin.sym} 1080 2800 0 0 {name=l29 lab=GND}
C {devices/lab_pin.sym} 1120 2830 2 0 {name=l30 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 400 3200 0 0 {name=Q209 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 420 3170 2 0 {name=l31 lab=E2}
C {devices/lab_pin.sym} 380 3200 0 0 {name=l32 lab=GND}
C {devices/lab_pin.sym} 420 3230 2 0 {name=l33 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 1100 3200 0 0 {name=Q210 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 1120 3170 2 0 {name=l34 lab=E2}
C {devices/lab_pin.sym} 1080 3200 0 0 {name=l35 lab=GND}
C {devices/lab_pin.sym} 1120 3230 2 0 {name=l36 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 400 3600 0 0 {name=Q211 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 420 3570 2 0 {name=l37 lab=E2}
C {devices/lab_pin.sym} 380 3600 0 0 {name=l38 lab=GND}
C {devices/lab_pin.sym} 420 3630 2 0 {name=l39 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 1100 3600 0 0 {name=Q212 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 1120 3570 2 0 {name=l40 lab=E2}
C {devices/lab_pin.sym} 1080 3600 0 0 {name=l41 lab=GND}
C {devices/lab_pin.sym} 1120 3630 2 0 {name=l42 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 400 4000 0 0 {name=Q213 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 420 3970 2 0 {name=l43 lab=E2}
C {devices/lab_pin.sym} 380 4000 0 0 {name=l44 lab=GND}
C {devices/lab_pin.sym} 420 4030 2 0 {name=l45 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 1100 4000 0 0 {name=Q214 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 1120 3970 2 0 {name=l46 lab=E2}
C {devices/lab_pin.sym} 1080 4000 0 0 {name=l47 lab=GND}
C {devices/lab_pin.sym} 1120 4030 2 0 {name=l48 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 400 4400 0 0 {name=Q215 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 420 4370 2 0 {name=l49 lab=E2}
C {devices/lab_pin.sym} 380 4400 0 0 {name=l50 lab=GND}
C {devices/lab_pin.sym} 420 4430 2 0 {name=l51 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 1100 4400 0 0 {name=Q216 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 1120 4370 2 0 {name=l52 lab=E2}
C {devices/lab_pin.sym} 1080 4400 0 0 {name=l53 lab=GND}
C {devices/lab_pin.sym} 1120 4430 2 0 {name=l54 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 400 4800 0 0 {name=Q217 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 420 4770 2 0 {name=l55 lab=E2}
C {devices/lab_pin.sym} 380 4800 0 0 {name=l56 lab=GND}
C {devices/lab_pin.sym} 420 4830 2 0 {name=l57 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 1100 4800 0 0 {name=Q218 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 1120 4770 2 0 {name=l58 lab=E2}
C {devices/lab_pin.sym} 1080 4800 0 0 {name=l59 lab=GND}
C {devices/lab_pin.sym} 1120 4830 2 0 {name=l60 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 400 5200 0 0 {name=Q219 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 420 5170 2 0 {name=l61 lab=E2}
C {devices/lab_pin.sym} 380 5200 0 0 {name=l62 lab=GND}
C {devices/lab_pin.sym} 420 5230 2 0 {name=l63 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 1100 5200 0 0 {name=Q220 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 1120 5170 2 0 {name=l64 lab=E2}
C {devices/lab_pin.sym} 1080 5200 0 0 {name=l65 lab=GND}
C {devices/lab_pin.sym} 1120 5230 2 0 {name=l66 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 400 5600 0 0 {name=Q221 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 420 5570 2 0 {name=l67 lab=E2}
C {devices/lab_pin.sym} 380 5600 0 0 {name=l68 lab=GND}
C {devices/lab_pin.sym} 420 5630 2 0 {name=l69 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 1100 5600 0 0 {name=Q222 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 1120 5570 2 0 {name=l70 lab=E2}
C {devices/lab_pin.sym} 1080 5600 0 0 {name=l71 lab=GND}
C {devices/lab_pin.sym} 1120 5630 2 0 {name=l72 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 400 6000 0 0 {name=Q223 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 420 5970 2 0 {name=l73 lab=E2}
C {devices/lab_pin.sym} 380 6000 0 0 {name=l74 lab=GND}
C {devices/lab_pin.sym} 420 6030 2 0 {name=l75 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 1100 6000 0 0 {name=Q224 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 1120 5970 2 0 {name=l76 lab=E2}
C {devices/lab_pin.sym} 1080 6000 0 0 {name=l77 lab=GND}
C {devices/lab_pin.sym} 1120 6030 2 0 {name=l78 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 400 6400 0 0 {name=Q225 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 420 6370 2 0 {name=l79 lab=E2}
C {devices/lab_pin.sym} 380 6400 0 0 {name=l80 lab=GND}
C {devices/lab_pin.sym} 420 6430 2 0 {name=l81 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 1100 6400 0 0 {name=Q226 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 1120 6370 2 0 {name=l82 lab=E2}
C {devices/lab_pin.sym} 1080 6400 0 0 {name=l83 lab=GND}
C {devices/lab_pin.sym} 1120 6430 2 0 {name=l84 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 400 6800 0 0 {name=Q227 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 420 6770 2 0 {name=l85 lab=E2}
C {devices/lab_pin.sym} 380 6800 0 0 {name=l86 lab=GND}
C {devices/lab_pin.sym} 420 6830 2 0 {name=l87 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 1100 6800 0 0 {name=Q228 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 1120 6770 2 0 {name=l88 lab=E2}
C {devices/lab_pin.sym} 1080 6800 0 0 {name=l89 lab=GND}
C {devices/lab_pin.sym} 1120 6830 2 0 {name=l90 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 400 7200 0 0 {name=Q229 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 420 7170 2 0 {name=l91 lab=E2}
C {devices/lab_pin.sym} 380 7200 0 0 {name=l92 lab=GND}
C {devices/lab_pin.sym} 420 7230 2 0 {name=l93 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 1100 7200 0 0 {name=Q230 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 1120 7170 2 0 {name=l94 lab=E2}
C {devices/lab_pin.sym} 1080 7200 0 0 {name=l95 lab=GND}
C {devices/lab_pin.sym} 1120 7230 2 0 {name=l96 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 400 7600 0 0 {name=Q231 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 420 7570 2 0 {name=l97 lab=E2}
C {devices/lab_pin.sym} 380 7600 0 0 {name=l98 lab=GND}
C {devices/lab_pin.sym} 420 7630 2 0 {name=l99 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 1100 7600 0 0 {name=Q232 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 1120 7570 2 0 {name=l100 lab=E2}
C {devices/lab_pin.sym} 1080 7600 0 0 {name=l101 lab=GND}
C {devices/lab_pin.sym} 1120 7630 2 0 {name=l102 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 400 8000 0 0 {name=Q233 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 420 7970 2 0 {name=l103 lab=E2}
C {devices/lab_pin.sym} 380 8000 0 0 {name=l104 lab=GND}
C {devices/lab_pin.sym} 420 8030 2 0 {name=l105 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 1100 8000 0 0 {name=Q234 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 1120 7970 2 0 {name=l106 lab=E2}
C {devices/lab_pin.sym} 1080 8000 0 0 {name=l107 lab=GND}
C {devices/lab_pin.sym} 1120 8030 2 0 {name=l108 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 400 8400 0 0 {name=Q235 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 420 8370 2 0 {name=l109 lab=E2}
C {devices/lab_pin.sym} 380 8400 0 0 {name=l110 lab=GND}
C {devices/lab_pin.sym} 420 8430 2 0 {name=l111 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 1100 8400 0 0 {name=Q236 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 1120 8370 2 0 {name=l112 lab=E2}
C {devices/lab_pin.sym} 1080 8400 0 0 {name=l113 lab=GND}
C {devices/lab_pin.sym} 1120 8430 2 0 {name=l114 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 400 8800 0 0 {name=Q237 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 420 8770 2 0 {name=l115 lab=E2}
C {devices/lab_pin.sym} 380 8800 0 0 {name=l116 lab=GND}
C {devices/lab_pin.sym} 420 8830 2 0 {name=l117 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 1100 8800 0 0 {name=Q238 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 1120 8770 2 0 {name=l118 lab=E2}
C {devices/lab_pin.sym} 1080 8800 0 0 {name=l119 lab=GND}
C {devices/lab_pin.sym} 1120 8830 2 0 {name=l120 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 400 9200 0 0 {name=Q239 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 420 9170 2 0 {name=l121 lab=E2}
C {devices/lab_pin.sym} 380 9200 0 0 {name=l122 lab=GND}
C {devices/lab_pin.sym} 420 9230 2 0 {name=l123 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 1100 9200 0 0 {name=Q240 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 1120 9170 2 0 {name=l124 lab=E2}
C {devices/lab_pin.sym} 1080 9200 0 0 {name=l125 lab=GND}
C {devices/lab_pin.sym} 1120 9230 2 0 {name=l126 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 400 9600 0 0 {name=Q241 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 420 9570 2 0 {name=l127 lab=E2}
C {devices/lab_pin.sym} 380 9600 0 0 {name=l128 lab=GND}
C {devices/lab_pin.sym} 420 9630 2 0 {name=l129 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 1100 9600 0 0 {name=Q242 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 1120 9570 2 0 {name=l130 lab=E2}
C {devices/lab_pin.sym} 1080 9600 0 0 {name=l131 lab=GND}
C {devices/lab_pin.sym} 1120 9630 2 0 {name=l132 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 400 10000 0 0 {name=Q243 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 420 9970 2 0 {name=l133 lab=E2}
C {devices/lab_pin.sym} 380 10000 0 0 {name=l134 lab=GND}
C {devices/lab_pin.sym} 420 10030 2 0 {name=l135 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 1100 10000 0 0 {name=Q244 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 1120 9970 2 0 {name=l136 lab=E2}
C {devices/lab_pin.sym} 1080 10000 0 0 {name=l137 lab=GND}
C {devices/lab_pin.sym} 1120 10030 2 0 {name=l138 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 400 10400 0 0 {name=Q245 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 420 10370 2 0 {name=l139 lab=E2}
C {devices/lab_pin.sym} 380 10400 0 0 {name=l140 lab=GND}
C {devices/lab_pin.sym} 420 10430 2 0 {name=l141 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 1100 10400 0 0 {name=Q246 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 1120 10370 2 0 {name=l142 lab=E2}
C {devices/lab_pin.sym} 1080 10400 0 0 {name=l143 lab=GND}
C {devices/lab_pin.sym} 1120 10430 2 0 {name=l144 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 400 10800 0 0 {name=Q247 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 420 10770 2 0 {name=l145 lab=E2}
C {devices/lab_pin.sym} 380 10800 0 0 {name=l146 lab=GND}
C {devices/lab_pin.sym} 420 10830 2 0 {name=l147 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 1100 10800 0 0 {name=Q248 model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 1120 10770 2 0 {name=l148 lab=E2}
C {devices/lab_pin.sym} 1080 10800 0 0 {name=l149 lab=GND}
C {devices/lab_pin.sym} 1120 10830 2 0 {name=l150 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 400 11200 0 0 {name=Q3A model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 420 11170 2 0 {name=l151 lab=E3}
C {devices/lab_pin.sym} 380 11200 0 0 {name=l152 lab=GND}
C {devices/lab_pin.sym} 420 11230 2 0 {name=l153 lab=GND}
C {sky130_fd_pr/pnp_05v5.sym} 1100 11200 0 0 {name=Q3B model=pnp_05v5_W0p68L0p68 m=1 spiceprefix=X}
C {devices/lab_pin.sym} 1120 11170 2 0 {name=l154 lab=E3}
C {devices/lab_pin.sym} 1080 11200 0 0 {name=l155 lab=GND}
C {devices/lab_pin.sym} 1120 11230 2 0 {name=l156 lab=GND}
C {sky130_fd_pr/res_high_po_0p69.sym} 400 11600 0 0 {name=R1A model=res_high_po_0p69 L=116 mult=1 spiceprefix=X}
C {devices/lab_pin.sym} 400 11630 0 0 {name=l157 lab=B}
C {devices/lab_pin.sym} 400 11570 0 0 {name=l158 lab=E2}
C {devices/lab_pin.sym} 380 11600 0 0 {name=l159 lab=GND}
C {sky130_fd_pr/res_high_po_0p69.sym} 1100 11600 0 0 {name=R1B model=res_high_po_0p69 L=116 mult=1 spiceprefix=X}
C {devices/lab_pin.sym} 1100 11630 0 0 {name=l160 lab=B}
C {devices/lab_pin.sym} 1100 11570 0 0 {name=l161 lab=E2}
C {devices/lab_pin.sym} 1080 11600 0 0 {name=l162 lab=GND}
C {sky130_fd_pr/res_high_po_0p69.sym} 400 12000 0 0 {name=R2A model=res_high_po_0p69 L=662 mult=1 spiceprefix=X}
C {devices/lab_pin.sym} 400 12030 0 0 {name=l163 lab=VR}
C {devices/lab_pin.sym} 400 11970 0 0 {name=l164 lab=E3}
C {devices/lab_pin.sym} 380 12000 0 0 {name=l165 lab=GND}
C {sky130_fd_pr/res_high_po_0p69.sym} 1100 12000 0 0 {name=R2B model=res_high_po_0p69 L=662 mult=1 spiceprefix=X}
C {devices/lab_pin.sym} 1100 12030 0 0 {name=l166 lab=VR}
C {devices/lab_pin.sym} 1100 11970 0 0 {name=l167 lab=E3}
C {devices/lab_pin.sym} 1080 12000 0 0 {name=l168 lab=GND}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 400 12400 0 0 {name=MP1 W=20 L=8 nf=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 420 12430 2 0 {name=l169 lab=A}
C {devices/lab_pin.sym} 380 12400 0 0 {name=l170 lab=NB}
C {devices/lab_pin.sym} 420 12370 2 0 {name=l171 lab=VDDH}
C {devices/lab_pin.sym} 420 12400 2 0 {name=l172 lab=VDDH}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 1100 12400 0 0 {name=MP2 W=20 L=8 nf=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1120 12430 2 0 {name=l173 lab=B}
C {devices/lab_pin.sym} 1080 12400 0 0 {name=l174 lab=NB}
C {devices/lab_pin.sym} 1120 12370 2 0 {name=l175 lab=VDDH}
C {devices/lab_pin.sym} 1120 12400 2 0 {name=l176 lab=VDDH}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 400 12800 0 0 {name=MP3 W=20 L=8 nf=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 420 12830 2 0 {name=l177 lab=VR}
C {devices/lab_pin.sym} 380 12800 0 0 {name=l178 lab=NB}
C {devices/lab_pin.sym} 420 12770 2 0 {name=l179 lab=VDDH}
C {devices/lab_pin.sym} 420 12800 2 0 {name=l180 lab=VDDH}
T {* two-stage error amplifier: PMOS pair + NMOS mirror (N1), NMOS CS + diode load (NB), self-biased tail} 60 13200 0 0 0.33 0.33 {}
C {sky130_fd_pr/cap_mim_m3_1.sym} 400 13600 0 0 {name=CC model=cap_mim_m3_1 W=45 L=45 MF=1 spiceprefix=X}
C {devices/lab_pin.sym} 400 13630 0 0 {name=l181 lab=GND}
C {devices/lab_pin.sym} 400 13570 0 0 {name=l182 lab=N1}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 1100 13600 0 0 {name=MPA W=50 L=8 nf=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1120 13630 2 0 {name=l183 lab=N1}
C {devices/lab_pin.sym} 1080 13600 0 0 {name=l184 lab=B}
C {devices/lab_pin.sym} 1120 13570 2 0 {name=l185 lab=TS}
C {devices/lab_pin.sym} 1120 13600 2 0 {name=l186 lab=VDDH}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 400 14000 0 0 {name=MPB W=50 L=8 nf=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 420 14030 2 0 {name=l187 lab=NA}
C {devices/lab_pin.sym} 380 14000 0 0 {name=l188 lab=A}
C {devices/lab_pin.sym} 420 13970 2 0 {name=l189 lab=TS}
C {devices/lab_pin.sym} 420 14000 2 0 {name=l190 lab=VDDH}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 1100 14000 0 0 {name=MPT W=27 L=8 nf=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1120 14030 2 0 {name=l191 lab=TS}
C {devices/lab_pin.sym} 1080 14000 0 0 {name=l192 lab=NB}
C {devices/lab_pin.sym} 1120 13970 2 0 {name=l193 lab=VDDH}
C {devices/lab_pin.sym} 1120 14000 2 0 {name=l194 lab=VDDH}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 400 14400 0 0 {name=MPL W=5 L=8 nf=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 420 14430 2 0 {name=l195 lab=NB}
C {devices/lab_pin.sym} 380 14400 0 0 {name=l196 lab=NB}
C {devices/lab_pin.sym} 420 14370 2 0 {name=l197 lab=VDDH}
C {devices/lab_pin.sym} 420 14400 2 0 {name=l198 lab=VDDH}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 1100 14400 0 0 {name=MNA W=20 L=8 nf=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1120 14370 2 0 {name=l199 lab=NA}
C {devices/lab_pin.sym} 1080 14400 0 0 {name=l200 lab=NA}
C {devices/lab_pin.sym} 1120 14430 2 0 {name=l201 lab=GND}
C {devices/lab_pin.sym} 1120 14400 2 0 {name=l202 lab=GND}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 400 14800 0 0 {name=MNB W=20 L=8 nf=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 420 14770 2 0 {name=l203 lab=N1}
C {devices/lab_pin.sym} 380 14800 0 0 {name=l204 lab=NA}
C {devices/lab_pin.sym} 420 14830 2 0 {name=l205 lab=GND}
C {devices/lab_pin.sym} 420 14800 2 0 {name=l206 lab=GND}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 1100 14800 0 0 {name=MN2 W=20 L=8 nf=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1120 14770 2 0 {name=l207 lab=NB}
C {devices/lab_pin.sym} 1080 14800 0 0 {name=l208 lab=N1}
C {devices/lab_pin.sym} 1120 14830 2 0 {name=l209 lab=GND}
C {devices/lab_pin.sym} 1120 14800 2 0 {name=l210 lab=GND}
T {* start-up: injector into N1 gated by DD (DD low while NB sits at VDDH); emitter bleeds gated by NA; power-on reset Q + CQ} 60 15200 0 0 0.33 0.33 {}
C {sky130_fd_pr/cap_mim_m3_1.sym} 400 15600 0 0 {name=CQ model=cap_mim_m3_1 W=22 L=22 MF=1 spiceprefix=X}
C {devices/lab_pin.sym} 400 15630 0 0 {name=l211 lab=Q}
C {devices/lab_pin.sym} 400 15570 0 0 {name=l212 lab=GND}
C {sky130_fd_pr/cap_mim_m3_1.sym} 1100 15600 0 0 {name=CDD model=cap_mim_m3_1 W=16 L=16 MF=1 spiceprefix=X}
C {devices/lab_pin.sym} 1100 15630 0 0 {name=l213 lab=DD}
C {devices/lab_pin.sym} 1100 15570 0 0 {name=l214 lab=GND}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 400 16000 0 0 {name=MSU W=0.42 L=8 nf=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 420 16030 2 0 {name=l215 lab=N1}
C {devices/lab_pin.sym} 380 16000 0 0 {name=l216 lab=DD}
C {devices/lab_pin.sym} 420 15970 2 0 {name=l217 lab=VDDH}
C {devices/lab_pin.sym} 420 16000 2 0 {name=l218 lab=VDDH}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 1100 16000 0 0 {name=MPSD W=100 L=8 nf=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1120 16030 2 0 {name=l219 lab=DD}
C {devices/lab_pin.sym} 1080 16000 0 0 {name=l220 lab=NB}
C {devices/lab_pin.sym} 1120 15970 2 0 {name=l221 lab=VDDH}
C {devices/lab_pin.sym} 1120 16000 2 0 {name=l222 lab=VDDH}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 400 16400 0 0 {name=MPSA W=0.42 L=20 nf=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 420 16430 2 0 {name=l223 lab=GND}
C {devices/lab_pin.sym} 380 16400 0 0 {name=l224 lab=NA}
C {devices/lab_pin.sym} 420 16370 2 0 {name=l225 lab=A}
C {devices/lab_pin.sym} 420 16400 2 0 {name=l226 lab=VDDH}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 1100 16400 0 0 {name=MPSB W=0.42 L=20 nf=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1120 16430 2 0 {name=l227 lab=GND}
C {devices/lab_pin.sym} 1080 16400 0 0 {name=l228 lab=NA}
C {devices/lab_pin.sym} 1120 16370 2 0 {name=l229 lab=E2}
C {devices/lab_pin.sym} 1120 16400 2 0 {name=l230 lab=VDDH}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 400 16800 0 0 {name=MPSC W=0.42 L=20 nf=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 420 16830 2 0 {name=l231 lab=GND}
C {devices/lab_pin.sym} 380 16800 0 0 {name=l232 lab=NA}
C {devices/lab_pin.sym} 420 16770 2 0 {name=l233 lab=E3}
C {devices/lab_pin.sym} 420 16800 2 0 {name=l234 lab=VDDH}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 1100 16800 0 0 {name=MPQ W=2 L=8 nf=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1120 16830 2 0 {name=l235 lab=Q}
C {devices/lab_pin.sym} 1080 16800 0 0 {name=l236 lab=DD}
C {devices/lab_pin.sym} 1120 16770 2 0 {name=l237 lab=VDDH}
C {devices/lab_pin.sym} 1120 16800 2 0 {name=l238 lab=VDDH}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 400 17200 0 0 {name=MSD W=0.42 L=20 nf=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 420 17170 2 0 {name=l239 lab=DD}
C {devices/lab_pin.sym} 380 17200 0 0 {name=l240 lab=TAP}
C {devices/lab_pin.sym} 420 17230 2 0 {name=l241 lab=GND}
C {devices/lab_pin.sym} 420 17200 2 0 {name=l242 lab=GND}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 1100 17200 0 0 {name=MNQ W=0.42 L=20 nf=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1120 17170 2 0 {name=l243 lab=Q}
C {devices/lab_pin.sym} 1080 17200 0 0 {name=l244 lab=NA}
C {devices/lab_pin.sym} 1120 17230 2 0 {name=l245 lab=GND}
C {devices/lab_pin.sym} 1120 17200 2 0 {name=l246 lab=GND}
T {* divider with hysteresis switch} 60 17600 0 0 0.33 0.33 {}
C {sky130_fd_pr/res_high_po_0p69.sym} 400 18000 0 0 {name=RT1 model=res_high_po_0p69 L=2422 mult=1 spiceprefix=X}
C {devices/lab_pin.sym} 400 18030 0 0 {name=l247 lab=VDDH}
C {devices/lab_pin.sym} 400 17970 0 0 {name=l248 lab=TM}
C {devices/lab_pin.sym} 380 18000 0 0 {name=l249 lab=GND}
C {sky130_fd_pr/res_high_po_0p69.sym} 1100 18000 0 0 {name=RT2 model=res_high_po_0p69 L=189 mult=1 spiceprefix=X}
C {devices/lab_pin.sym} 1100 18030 0 0 {name=l250 lab=TM}
C {devices/lab_pin.sym} 1100 17970 0 0 {name=l251 lab=TAP}
C {devices/lab_pin.sym} 1080 18000 0 0 {name=l252 lab=GND}
C {sky130_fd_pr/res_high_po_0p69.sym} 400 18400 0 0 {name=RB model=res_high_po_0p69 L=1208 mult=1 spiceprefix=X}
C {devices/lab_pin.sym} 400 18430 0 0 {name=l253 lab=TAP}
C {devices/lab_pin.sym} 400 18370 0 0 {name=l254 lab=GND}
C {devices/lab_pin.sym} 380 18400 0 0 {name=l255 lab=GND}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 1100 18400 0 0 {name=MSW W=10 L=0.5 nf=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1120 18370 2 0 {name=l256 lab=TM}
C {devices/lab_pin.sym} 1080 18400 0 0 {name=l257 lab=EN}
C {devices/lab_pin.sym} 1120 18430 2 0 {name=l258 lab=TAP}
C {devices/lab_pin.sym} 1120 18400 2 0 {name=l259 lab=GND}
T {* comparator: NMOS pair, reference-derived tail, PMOS mirror load, keeper, reset clamp NRST} 60 18800 0 0 0.33 0.33 {}
C {sky130_fd_pr/res_xhigh_po_0p69.sym} 400 19200 0 0 {name=RK model=res_xhigh_po_0p69 L=3450 mult=1 spiceprefix=X}
C {devices/lab_pin.sym} 400 19230 0 0 {name=l260 lab=X}
C {devices/lab_pin.sym} 400 19170 0 0 {name=l261 lab=GND}
C {devices/lab_pin.sym} 380 19200 0 0 {name=l262 lab=GND}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 1100 19200 0 0 {name=MPL2 W=20 L=8 nf=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1120 19230 2 0 {name=l263 lab=XL}
C {devices/lab_pin.sym} 1080 19200 0 0 {name=l264 lab=XL}
C {devices/lab_pin.sym} 1120 19170 2 0 {name=l265 lab=VDDH}
C {devices/lab_pin.sym} 1120 19200 2 0 {name=l266 lab=VDDH}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 400 19600 0 0 {name=MPR W=20 L=8 nf=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 420 19630 2 0 {name=l267 lab=X}
C {devices/lab_pin.sym} 380 19600 0 0 {name=l268 lab=XL}
C {devices/lab_pin.sym} 420 19570 2 0 {name=l269 lab=VDDH}
C {devices/lab_pin.sym} 420 19600 2 0 {name=l270 lab=VDDH}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 1100 19600 0 0 {name=MNC1 W=25 L=8 nf=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1120 19570 2 0 {name=l271 lab=XL}
C {devices/lab_pin.sym} 1080 19600 0 0 {name=l272 lab=TAP}
C {devices/lab_pin.sym} 1120 19630 2 0 {name=l273 lab=CT}
C {devices/lab_pin.sym} 1120 19600 2 0 {name=l274 lab=GND}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 400 20000 0 0 {name=MNC2 W=25 L=8 nf=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 420 19970 2 0 {name=l275 lab=X}
C {devices/lab_pin.sym} 380 20000 0 0 {name=l276 lab=VR}
C {devices/lab_pin.sym} 420 20030 2 0 {name=l277 lab=CT}
C {devices/lab_pin.sym} 420 20000 2 0 {name=l278 lab=GND}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 1100 20000 0 0 {name=MNST W=30 L=8 nf=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1120 19970 2 0 {name=l279 lab=CT}
C {devices/lab_pin.sym} 1080 20000 0 0 {name=l280 lab=NA}
C {devices/lab_pin.sym} 1120 20030 2 0 {name=l281 lab=GND}
C {devices/lab_pin.sym} 1120 20000 2 0 {name=l282 lab=GND}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 400 20400 0 0 {name=MNRST W=20 L=1 nf=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 420 20370 2 0 {name=l283 lab=X}
C {devices/lab_pin.sym} 380 20400 0 0 {name=l284 lab=Q}
C {devices/lab_pin.sym} 420 20430 2 0 {name=l285 lab=GND}
C {devices/lab_pin.sym} 420 20400 2 0 {name=l286 lab=GND}
T {* output: two inverters, EN = X, with CEN setting a 2 ns edge} 60 20800 0 0 0.33 0.33 {}
C {sky130_fd_pr/cap_mim_m3_1.sym} 400 21200 0 0 {name=CEN model=cap_mim_m3_1 W=32 L=16 MF=1 spiceprefix=X}
C {devices/lab_pin.sym} 400 21230 0 0 {name=l287 lab=GND}
C {devices/lab_pin.sym} 400 21170 0 0 {name=l288 lab=EN}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 1100 21200 0 0 {name=ME1P W=20 L=0.5 nf=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1120 21230 2 0 {name=l289 lab=NEN}
C {devices/lab_pin.sym} 1080 21200 0 0 {name=l290 lab=X}
C {devices/lab_pin.sym} 1120 21170 2 0 {name=l291 lab=VDDH}
C {devices/lab_pin.sym} 1120 21200 2 0 {name=l292 lab=VDDH}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 400 21600 0 0 {name=ME2P W=10 L=0.5 nf=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 420 21630 2 0 {name=l293 lab=EN}
C {devices/lab_pin.sym} 380 21600 0 0 {name=l294 lab=NEN}
C {devices/lab_pin.sym} 420 21570 2 0 {name=l295 lab=VDDH}
C {devices/lab_pin.sym} 420 21600 2 0 {name=l296 lab=VDDH}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 1100 21600 0 0 {name=ME1N W=10 L=0.5 nf=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1120 21570 2 0 {name=l297 lab=NEN}
C {devices/lab_pin.sym} 1080 21600 0 0 {name=l298 lab=X}
C {devices/lab_pin.sym} 1120 21630 2 0 {name=l299 lab=GND}
C {devices/lab_pin.sym} 1120 21600 2 0 {name=l300 lab=GND}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 400 22000 0 0 {name=ME2N W=5 L=0.5 nf=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 420 21970 2 0 {name=l301 lab=EN}
C {devices/lab_pin.sym} 380 22000 0 0 {name=l302 lab=NEN}
C {devices/lab_pin.sym} 420 22030 2 0 {name=l303 lab=GND}
C {devices/lab_pin.sym} 420 22000 2 0 {name=l304 lab=GND}
