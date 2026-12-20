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
T {Supply qualification and translation} 70 -600 0 0 0.32 0.32 {}
C {sky130_fd_pr/cap_mim_m3_1.sym} 160 -440 0 0 {name=Cstart W=12 L=12}
C {sky130_fd_pr/res_xhigh_po.sym} 330 -440 0 0 {name=Rup W=0.35 L=13}
N 160 -470 160 -510 {}
N 160 -510 330 -510 {}
N 330 -510 330 -470 {}
C {devices/lab_pin.sym} 160 -510 0 0 {name=l19 lab=VDDH}
C {devices/lab_pin.sym} 310 -440 0 0 {name=l20 lab=GND}
N 160 -410 160 -360 {}
N 160 -360 330 -360 {}
N 330 -410 330 -360 {}
C {devices/lab_pin.sym} 160 -360 0 0 {name=l24 lab=OUTB}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 310 -280 0 0 {name=Nen W=18 L=0.5 nf=1 ad=5.22 as=5.22 pd=36.58 ps=36.58 nrd=0.01611111111 nrs=0.01611111111}
N 330 -360 330 -310 {}
C {devices/lab_pin.sym} 290 -280 0 0 {name=l27 lab=VDDL}
C {devices/lab_pin.sym} 330 -280 0 1 {name=l28 lab=GND}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 310 -140 0 0 {name=Nin W=18 L=0.5 nf=1 ad=5.22 as=5.22 pd=36.58 ps=36.58 nrd=0.01611111111 nrs=0.01611111111}
N 330 -250 330 -210 {}
N 330 -210 330 -170 {}
C {devices/lab_pin.sym} 330 -210 0 0 {name=l32 lab=MID}
C {devices/lab_pin.sym} 290 -140 0 0 {name=l33 lab=IN}
C {devices/lab_pin.sym} 330 -140 0 1 {name=l34 lab=GND}
C {devices/lab_pin.sym} 330 -110 0 0 {name=l35 lab=GND}
T {High-domain output} 620 -600 0 0 0.32 0.32 {}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 690 -430 0 0 {name=Po W=2 L=0.5 nf=1 ad=0.58 as=0.58 pd=4.58 ps=4.58 nrd=0.145 nrs=0.145}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 690 -200 0 0 {name=No W=3 L=0.5 nf=1 ad=0.87 as=0.87 pd=6.58 ps=6.58 nrd=0.09666666667 nrs=0.09666666667}
C {devices/lab_pin.sym} 710 -460 0 0 {name=l39 lab=VDDH}
C {devices/lab_pin.sym} 710 -430 0 1 {name=l40 lab=VDDH}
C {devices/lab_pin.sym} 710 -200 0 1 {name=l41 lab=GND}
C {devices/lab_pin.sym} 710 -170 0 0 {name=l42 lab=GND}
N 710 -400 710 -310 {}
N 710 -310 710 -230 {}
N 710 -310 780 -310 {}
C {devices/lab_pin.sym} 780 -310 0 1 {name=l46 lab=OUT}
N 610 -430 670 -430 {}
N 610 -200 670 -200 {}
N 610 -430 610 -310 {}
N 610 -310 610 -200 {}
C {devices/lab_pin.sym} 610 -310 0 0 {name=l51 lab=OUTB}
T {DC return paths} 950 -600 0 0 0.32 0.32 {}
C {sky130_fd_pr/res_xhigh_po.sym} 1020 -440 0 0 {name=Rin W=0.35 L=147}
C {devices/lab_pin.sym} 1020 -470 0 0 {name=l54 lab=IN}
C {devices/lab_pin.sym} 1020 -410 0 0 {name=l55 lab=GND}
C {devices/lab_pin.sym} 1000 -440 0 0 {name=l56 lab=GND}
C {sky130_fd_pr/res_xhigh_po.sym} 1210 -440 0 0 {name=Rmid W=0.35 L=300}
C {devices/lab_pin.sym} 1210 -470 0 0 {name=l58 lab=MID}
C {devices/lab_pin.sym} 1210 -410 0 0 {name=l59 lab=GND}
C {devices/lab_pin.sym} 1190 -440 0 0 {name=l60 lab=GND}
C {sky130_fd_pr/res_xhigh_po.sym} 1020 -230 0 0 {name=Rdiv W=0.35 L=450}
C {devices/lab_pin.sym} 1020 -260 0 0 {name=l62 lab=OUTB}
C {devices/lab_pin.sym} 1020 -200 0 0 {name=l63 lab=GND}
C {devices/lab_pin.sym} 1000 -230 0 0 {name=l64 lab=GND}
C {sky130_fd_pr/res_xhigh_po.sym} 1210 -230 0 0 {name=Rout W=0.35 L=147}
C {devices/lab_pin.sym} 1210 -260 0 0 {name=l66 lab=OUT}
C {devices/lab_pin.sym} 1210 -200 0 0 {name=l67 lab=GND}
C {devices/lab_pin.sym} 1190 -230 0 0 {name=l68 lab=GND}
C {sky130_fd_pr/cap_mim_m3_1.sym} 470 -140 0 0 {name=Cmid W=8 L=8}
C {devices/lab_pin.sym} 470 -170 0 0 {name=l70 lab=MID}
C {devices/lab_pin.sym} 470 -110 0 0 {name=l71 lab=GND}
