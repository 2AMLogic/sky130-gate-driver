v {xschem version=3.4.7 file_version=1.2}
G {}
K {}
V {}
S {}
E {}
C {devices/ipin.sym} 0 0 0 0 {name=p1 lab=IN}
C {devices/ipin.sym} 0 40 0 0 {name=p2 lab=EN}
C {devices/iopin.sym} 0 80 0 0 {name=p3 lab=VDDH}
C {devices/iopin.sym} 0 120 0 0 {name=p4 lab=GND}
C {devices/opin.sym} 0 160 0 0 {name=p5 lab=OUT}
T {output_stage: break-before-make pre-driver and 5 V push-pull output stage} 60 200 0 0 0.33 0.33 {}
T {N1 = nand(EN, IN); ACT = not N1; GP = nand(ACT, not GN); G1 = nand(N1, GP); GN = not G1} 60 240 0 0 0.33 0.33 {}
T {All devices L = 0.5 um. Sizing: design/output_stage.md} 60 280 0 0 0.33 0.33 {}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 400 300 0 0 {name=MNNA W=10 L=0.5 nf=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 420 270 2 0 {name=l1 lab=N1}
C {devices/lab_pin.sym} 380 300 0 0 {name=l2 lab=IN}
C {devices/lab_pin.sym} 420 330 2 0 {name=l3 lab=N1M}
C {devices/lab_pin.sym} 420 300 2 0 {name=l4 lab=GND}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 1900 300 0 0 {name=MNNB W=10 L=0.5 nf=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1920 270 2 0 {name=l6 lab=N1M}
C {devices/lab_pin.sym} 1880 300 0 0 {name=l7 lab=EN}
C {devices/lab_pin.sym} 1920 330 2 0 {name=l8 lab=GND}
C {devices/lab_pin.sym} 1920 300 2 0 {name=l9 lab=GND}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 1000 700 0 0 {name=MPNA W=20 L=0.5 nf=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1020 730 2 0 {name=l11 lab=N1}
C {devices/lab_pin.sym} 980 700 0 0 {name=l12 lab=IN}
C {devices/lab_pin.sym} 1020 670 2 0 {name=l13 lab=VDDH}
C {devices/lab_pin.sym} 1020 700 2 0 {name=l14 lab=VDDH}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 2500 700 0 0 {name=MPNB W=20 L=0.5 nf=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 2520 730 2 0 {name=l16 lab=N1}
C {devices/lab_pin.sym} 2480 700 0 0 {name=l17 lab=EN}
C {devices/lab_pin.sym} 2520 670 2 0 {name=l18 lab=VDDH}
C {devices/lab_pin.sym} 2520 700 2 0 {name=l19 lab=VDDH}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 1600 1100 0 0 {name=MNA W=10 L=0.5 nf=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1620 1070 2 0 {name=l21 lab=ACT}
C {devices/lab_pin.sym} 1580 1100 0 0 {name=l22 lab=N1}
C {devices/lab_pin.sym} 1620 1130 2 0 {name=l23 lab=GND}
C {devices/lab_pin.sym} 1620 1100 2 0 {name=l24 lab=GND}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 700 1500 0 0 {name=MPA W=20 L=0.5 nf=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 720 1530 2 0 {name=l26 lab=ACT}
C {devices/lab_pin.sym} 680 1500 0 0 {name=l27 lab=N1}
C {devices/lab_pin.sym} 720 1470 2 0 {name=l28 lab=VDDH}
C {devices/lab_pin.sym} 720 1500 2 0 {name=l29 lab=VDDH}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 2200 1500 0 0 {name=MNGA W=2 L=0.5 nf=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 2220 1470 2 0 {name=l31 lab=G1}
C {devices/lab_pin.sym} 2180 1500 0 0 {name=l32 lab=GP}
C {devices/lab_pin.sym} 2220 1530 2 0 {name=l33 lab=G1M}
C {devices/lab_pin.sym} 2220 1500 2 0 {name=l34 lab=GND}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 1300 1900 0 0 {name=MNGB W=10 L=0.5 nf=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1320 1870 2 0 {name=l36 lab=G1M}
C {devices/lab_pin.sym} 1280 1900 0 0 {name=l37 lab=N1}
C {devices/lab_pin.sym} 1320 1930 2 0 {name=l38 lab=GND}
C {devices/lab_pin.sym} 1320 1900 2 0 {name=l39 lab=GND}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 400 2300 0 0 {name=MPGA W=20 L=0.5 nf=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 420 2330 2 0 {name=l41 lab=G1}
C {devices/lab_pin.sym} 380 2300 0 0 {name=l42 lab=N1}
C {devices/lab_pin.sym} 420 2270 2 0 {name=l43 lab=VDDH}
C {devices/lab_pin.sym} 420 2300 2 0 {name=l44 lab=VDDH}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 1900 2300 0 0 {name=MPGB W=80 L=0.5 nf=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1920 2330 2 0 {name=l46 lab=G1}
C {devices/lab_pin.sym} 1880 2300 0 0 {name=l47 lab=GP}
C {devices/lab_pin.sym} 1920 2270 2 0 {name=l48 lab=VDDH}
C {devices/lab_pin.sym} 1920 2300 2 0 {name=l49 lab=VDDH}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 1000 2700 0 0 {name=MNG W=40 L=0.5 nf=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1020 2670 2 0 {name=l51 lab=GN}
C {devices/lab_pin.sym} 980 2700 0 0 {name=l52 lab=G1}
C {devices/lab_pin.sym} 1020 2730 2 0 {name=l53 lab=GND}
C {devices/lab_pin.sym} 1020 2700 2 0 {name=l54 lab=GND}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 2500 2700 0 0 {name=MPG W=30 L=0.5 nf=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 2520 2730 2 0 {name=l56 lab=GN}
C {devices/lab_pin.sym} 2480 2700 0 0 {name=l57 lab=G1}
C {devices/lab_pin.sym} 2520 2670 2 0 {name=l58 lab=VDDH}
C {devices/lab_pin.sym} 2520 2700 2 0 {name=l59 lab=VDDH}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 1600 3100 0 0 {name=MNX W=10 L=0.5 nf=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1620 3070 2 0 {name=l61 lab=GNB}
C {devices/lab_pin.sym} 1580 3100 0 0 {name=l62 lab=GN}
C {devices/lab_pin.sym} 1620 3130 2 0 {name=l63 lab=GND}
C {devices/lab_pin.sym} 1620 3100 2 0 {name=l64 lab=GND}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 700 3500 0 0 {name=MPX W=3 L=0.5 nf=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 720 3530 2 0 {name=l66 lab=GNB}
C {devices/lab_pin.sym} 680 3500 0 0 {name=l67 lab=GN}
C {devices/lab_pin.sym} 720 3470 2 0 {name=l68 lab=VDDH}
C {devices/lab_pin.sym} 720 3500 2 0 {name=l69 lab=VDDH}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 2200 3500 0 0 {name=MNP1 W=24 L=0.5 nf=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 2220 3470 2 0 {name=l71 lab=GP}
C {devices/lab_pin.sym} 2180 3500 0 0 {name=l72 lab=GNB}
C {devices/lab_pin.sym} 2220 3530 2 0 {name=l73 lab=GPM}
C {devices/lab_pin.sym} 2220 3500 2 0 {name=l74 lab=GND}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 1300 3900 0 0 {name=MNP2 W=24 L=0.5 nf=1 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1320 3870 2 0 {name=l76 lab=GPM}
C {devices/lab_pin.sym} 1280 3900 0 0 {name=l77 lab=ACT}
C {devices/lab_pin.sym} 1320 3930 2 0 {name=l78 lab=GND}
C {devices/lab_pin.sym} 1320 3900 2 0 {name=l79 lab=GND}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 400 4300 0 0 {name=MPP1 W=8 L=0.5 nf=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 420 4330 2 0 {name=l81 lab=GP}
C {devices/lab_pin.sym} 380 4300 0 0 {name=l82 lab=ACT}
C {devices/lab_pin.sym} 420 4270 2 0 {name=l83 lab=VDDH}
C {devices/lab_pin.sym} 420 4300 2 0 {name=l84 lab=VDDH}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 1900 4300 0 0 {name=MPP2 W=320 L=0.5 nf=1 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1920 4330 2 0 {name=l86 lab=GP}
C {devices/lab_pin.sym} 1880 4300 0 0 {name=l87 lab=GNB}
C {devices/lab_pin.sym} 1920 4270 2 0 {name=l88 lab=VDDH}
C {devices/lab_pin.sym} 1920 4300 2 0 {name=l89 lab=VDDH}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 1000 4700 0 0 {name=MP1 W=1000 L=0.5 nf=100 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1020 4730 2 0 {name=l91 lab=OUT}
C {devices/lab_pin.sym} 980 4700 0 0 {name=l92 lab=GP}
C {devices/lab_pin.sym} 1020 4670 2 0 {name=l93 lab=VDDH}
C {devices/lab_pin.sym} 1020 4700 2 0 {name=l94 lab=VDDH}
C {sky130_fd_pr/pfet_g5v0d10v5.sym} 2500 4700 0 0 {name=MP2 W=1000 L=0.5 nf=100 model=pfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 2520 4730 2 0 {name=l96 lab=OUT}
C {devices/lab_pin.sym} 2480 4700 0 0 {name=l97 lab=GP}
C {devices/lab_pin.sym} 2520 4670 2 0 {name=l98 lab=VDDH}
C {devices/lab_pin.sym} 2520 4700 2 0 {name=l99 lab=VDDH}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 1600 5100 0 0 {name=MN1 W=500 L=0.5 nf=50 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 1620 5070 2 0 {name=l101 lab=OUT}
C {devices/lab_pin.sym} 1580 5100 0 0 {name=l102 lab=GN}
C {devices/lab_pin.sym} 1620 5130 2 0 {name=l103 lab=GND}
C {devices/lab_pin.sym} 1620 5100 2 0 {name=l104 lab=GND}
C {sky130_fd_pr/nfet_g5v0d10v5.sym} 700 5500 0 0 {name=MN2 W=500 L=0.5 nf=50 model=nfet_g5v0d10v5 spiceprefix=X}
C {devices/lab_pin.sym} 720 5470 2 0 {name=l106 lab=OUT}
C {devices/lab_pin.sym} 680 5500 0 0 {name=l107 lab=GN}
C {devices/lab_pin.sym} 720 5530 2 0 {name=l108 lab=GND}
C {devices/lab_pin.sym} 720 5500 2 0 {name=l109 lab=GND}
