v {xschem version=3.4.7 file_version=1.2}
G {}
K {}
V {}
S {}
E {}
T {Supply-qualified level shifter} 80 -740 0 0 0.32 0.32 {}
C {devices/ipin.sym} 80 -680 0 0 {name=p1 lab=IN}
C {devices/iopin.sym} 220 -680 0 0 {name=p2 lab=VDDH}
C {devices/iopin.sym} 360 -680 0 0 {name=p3 lab=VDDL}
C {devices/iopin.sym} 500 -680 0 0 {name=p4 lab=GND}
C {devices/opin.sym} 640 -680 0 0 {name=p5 lab=OUT}
C {devices/opin.sym} 780 -680 0 0 {name=p6 lab=OUTB}
T {Isolated latch supply} 80 -600 0 0 0.32 0.32 {}
C {sky130_fd_pr/res_xhigh_po.sym} 160 -520 0 0 {name=Rsup W=0.35 L=2}
C {devices/lab_pin.sym} 160 -490 0 0 {name=l101 lab=VDDH}
C {devices/lab_pin.sym} 160 -550 0 0 {name=l102 lab=VHI}
C {devices/lab_pin.sym} 140 -520 0 0 {name=l103 lab=GND}
C {sky130_fd_pr/res_xhigh_po.sym} 400 -520 0 0 {name=Rbl W=0.35 L=300}
C {devices/lab_pin.sym} 400 -490 0 0 {name=l104 lab=GND}
C {devices/lab_pin.sym} 400 -550 0 0 {name=l105 lab=VHI}
C {devices/lab_pin.sym} 380 -520 0 0 {name=l106 lab=GND}
T {Supply-qualified cross-coupled latch} 80 -440 0 0 0.32 0.32 {}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 140 -360 0 0 {name=Pin W=2 L=1 nf=1 ad=0.58 as=0.58 pd=4.58 ps=4.58 nrd=0.145 nrs=0.145}
C {devices/lab_pin.sym} 160 -390 0 0 {name=l107 lab=VHI}
C {devices/lab_pin.sym} 120 -360 0 0 {name=l108 lab=LATB}
C {devices/lab_pin.sym} 160 -330 0 0 {name=l109 lab=OUTB}
C {devices/lab_pin.sym} 160 -360 0 0 {name=l110 lab=VHI}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 400 -360 0 0 {name=Pinb W=2 L=1 nf=1 ad=0.58 as=0.58 pd=4.58 ps=4.58 nrd=0.145 nrs=0.145}
C {devices/lab_pin.sym} 420 -390 0 0 {name=l111 lab=VHI}
C {devices/lab_pin.sym} 380 -360 0 0 {name=l112 lab=OUTB}
C {devices/lab_pin.sym} 420 -330 0 0 {name=l113 lab=LATB}
C {devices/lab_pin.sym} 420 -360 0 0 {name=l114 lab=VHI}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 140 -240 0 0 {name=Nen W=12 L=0.5 nf=1 ad=3.48 as=3.48 pd=24.58 ps=24.58 nrd=0.02416666667 nrs=0.02416666667}
C {devices/lab_pin.sym} 160 -270 0 0 {name=l115 lab=OUTB}
C {devices/lab_pin.sym} 120 -240 0 0 {name=l116 lab=VDDL}
C {devices/lab_pin.sym} 160 -210 0 0 {name=l117 lab=MID}
C {devices/lab_pin.sym} 160 -240 0 0 {name=l118 lab=GND}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 140 -120 0 0 {name=Nin W=12 L=0.5 nf=1 ad=3.48 as=3.48 pd=24.58 ps=24.58 nrd=0.02416666667 nrs=0.02416666667}
C {devices/lab_pin.sym} 160 -150 0 0 {name=l119 lab=MID}
C {devices/lab_pin.sym} 120 -120 0 0 {name=l120 lab=IN}
C {devices/lab_pin.sym} 160 -90 0 0 {name=l121 lab=GND}
C {devices/lab_pin.sym} 160 -120 0 0 {name=l122 lab=GND}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 400 -120 0 0 {name=Ninb W=8 L=0.5 nf=1 ad=2.32 as=2.32 pd=16.58 ps=16.58 nrd=0.03625 nrs=0.03625}
C {devices/lab_pin.sym} 420 -150 0 0 {name=l123 lab=LATB}
C {devices/lab_pin.sym} 380 -120 0 0 {name=l124 lab=INB}
C {devices/lab_pin.sym} 420 -90 0 0 {name=l125 lab=GND}
C {devices/lab_pin.sym} 420 -120 0 0 {name=l126 lab=GND}
T {VDDL-domain input inverter} 620 -440 0 0 0.32 0.32 {}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 700 -360 0 0 {name=Pinv W=4 L=0.5 nf=1 ad=1.16 as=1.16 pd=8.58 ps=8.58 nrd=0.0725 nrs=0.0725}
C {devices/lab_pin.sym} 720 -390 0 0 {name=l127 lab=VDDL}
C {devices/lab_pin.sym} 680 -360 0 0 {name=l128 lab=IN}
C {devices/lab_pin.sym} 720 -330 0 0 {name=l129 lab=INB}
C {devices/lab_pin.sym} 720 -360 0 0 {name=l130 lab=VDDL}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 700 -240 0 0 {name=Ninv W=2 L=0.5 nf=1 ad=0.58 as=0.58 pd=4.58 ps=4.58 nrd=0.145 nrs=0.145}
C {devices/lab_pin.sym} 720 -270 0 0 {name=l131 lab=INB}
C {devices/lab_pin.sym} 680 -240 0 0 {name=l132 lab=IN}
C {devices/lab_pin.sym} 720 -210 0 0 {name=l133 lab=GND}
C {devices/lab_pin.sym} 720 -240 0 0 {name=l134 lab=GND}
T {High-domain output} 920 -600 0 0 0.32 0.32 {}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 1000 -360 0 0 {name=Po W=2 L=0.5 nf=1 ad=0.58 as=0.58 pd=4.58 ps=4.58 nrd=0.145 nrs=0.145}
C {devices/lab_pin.sym} 1020 -390 0 0 {name=l135 lab=VHI}
C {devices/lab_pin.sym} 980 -360 0 0 {name=l136 lab=OUTB}
C {devices/lab_pin.sym} 1020 -330 0 0 {name=l137 lab=OUT}
C {devices/lab_pin.sym} 1020 -360 0 0 {name=l138 lab=VHI}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 1000 -240 0 0 {name=No W=3 L=0.5 nf=1 ad=0.87 as=0.87 pd=6.58 ps=6.58 nrd=0.09666666667 nrs=0.09666666667}
C {devices/lab_pin.sym} 1020 -270 0 0 {name=l139 lab=OUT}
C {devices/lab_pin.sym} 980 -240 0 0 {name=l140 lab=OUTB}
C {devices/lab_pin.sym} 1020 -210 0 0 {name=l141 lab=GND}
C {devices/lab_pin.sym} 1020 -240 0 0 {name=l142 lab=GND}
T {Start-up, hold and DC return} 80 0 0 0 0.32 0.32 {}
C {sky130_fd_pr/res_xhigh_po.sym} 160 80 0 0 {name=Rin W=0.35 L=147}
C {devices/lab_pin.sym} 160 110 0 0 {name=l143 lab=GND}
C {devices/lab_pin.sym} 160 50 0 0 {name=l144 lab=IN}
C {devices/lab_pin.sym} 140 80 0 0 {name=l145 lab=GND}
C {sky130_fd_pr/res_xhigh_po.sym} 340 80 0 0 {name=Rmid W=0.35 L=300}
C {devices/lab_pin.sym} 340 110 0 0 {name=l146 lab=GND}
C {devices/lab_pin.sym} 340 50 0 0 {name=l147 lab=MID}
C {devices/lab_pin.sym} 320 80 0 0 {name=l148 lab=GND}
C {sky130_fd_pr/res_xhigh_po.sym} 520 80 0 0 {name=Rinb W=0.35 L=450}
C {devices/lab_pin.sym} 520 110 0 0 {name=l149 lab=GND}
C {devices/lab_pin.sym} 520 50 0 0 {name=l150 lab=INB}
C {devices/lab_pin.sym} 500 80 0 0 {name=l151 lab=GND}
C {sky130_fd_pr/res_xhigh_po.sym} 700 80 0 0 {name=Rup W=0.35 L=450}
C {devices/lab_pin.sym} 700 110 0 0 {name=l152 lab=OUTB}
C {devices/lab_pin.sym} 700 50 0 0 {name=l153 lab=VHI}
C {devices/lab_pin.sym} 680 80 0 0 {name=l154 lab=GND}
C {sky130_fd_pr/res_xhigh_po.sym} 880 80 0 0 {name=Rlat W=0.35 L=450}
C {devices/lab_pin.sym} 880 110 0 0 {name=l155 lab=GND}
C {devices/lab_pin.sym} 880 50 0 0 {name=l156 lab=LATB}
C {devices/lab_pin.sym} 860 80 0 0 {name=l157 lab=GND}
C {sky130_fd_pr/res_xhigh_po.sym} 1060 80 0 0 {name=Rout W=0.35 L=147}
C {devices/lab_pin.sym} 1060 110 0 0 {name=l158 lab=GND}
C {devices/lab_pin.sym} 1060 50 0 0 {name=l159 lab=OUT}
C {devices/lab_pin.sym} 1040 80 0 0 {name=l160 lab=GND}
C {sky130_fd_pr/cap_mim_m3_1.sym} 160 220 0 0 {name=Cstart W=12 L=12}
C {devices/lab_pin.sym} 160 190 0 0 {name=l161 lab=VDDH}
C {devices/lab_pin.sym} 160 250 0 0 {name=l162 lab=OUTB}
C {sky130_fd_pr/cap_mim_m3_1.sym} 340 220 0 0 {name=Cmid W=8 L=8}
C {devices/lab_pin.sym} 340 190 0 0 {name=l163 lab=MID}
C {devices/lab_pin.sym} 340 250 0 0 {name=l164 lab=GND}
C {sky130_fd_pr/cap_mim_m3_1.sym} 520 220 0 0 {name=Clat W=12 L=12}
C {devices/lab_pin.sym} 520 190 0 0 {name=l165 lab=LATB}
C {devices/lab_pin.sym} 520 250 0 0 {name=l166 lab=GND}
