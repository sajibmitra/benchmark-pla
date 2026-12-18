* MATLAB Main_2 stimulus. PAP=1, I_SOT=-95 uA and V_MTJ=0 for 2 ns, then zero.
* R_W=1112 ohm, so V3-V2=0.10564 V and V1=(V2+V3)/2 keeps V_MTJ near 0.
.control
pre_osdi /mnt/HC_Volume_105482360/Data/eda/IEEEAccess2026-RPLA/benchmark-pla/VS-CNFET/device_models/VGSOT-MTJ/osdi/vgsot_mtj.osdi
.endc
.model mtj KEYWORD_model PAP=1 TMR=1 RV=0 NON=0 ESOT=1 ESTT=0 VNV=1 ENE=1
V1 t1 0 PULSE(0 0.05282 0 1p 1p 2n 20n)
V2 t2 0 DC 0
V3 t3 0 PULSE(0 0.10564 0 1p 1p 2n 20n)
Nmtj t1 t2 t3 tmz mtj
Rtmz tmz 0 1e12
.option rshunt=1e12 method=gear maxord=2
.tran 1p 5n 0 1p
.control
run
wrdata /mnt/HC_Volume_105482360/Data/eda/IEEEAccess2026-RPLA/benchmark-pla/VS-CNFET/device_models/VGSOT-MTJ/results/main2_ap2p.dat v(tmz) v(t1) v(t3) i(v1) i(v3)
.endc
.end
