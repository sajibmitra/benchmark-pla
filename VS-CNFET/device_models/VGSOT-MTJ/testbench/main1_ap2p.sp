* MATLAB Main_1 stimulus. PAP=1, V1=1 V and V3=0.1 V for 2 ns, then all terminals 0.
* ESTT=0, ESOT=1. Tmz is mz in transient.
.control
pre_osdi /mnt/HC_Volume_105482360/Data/eda/IEEEAccess2026-RPLA/benchmark-pla/VS-CNFET/device_models/VGSOT-MTJ/osdi/vgsot_mtj.osdi
.endc
.model mtj KEYWORD_model PAP=1 TMR=1 RV=0 NON=0 ESOT=1 ESTT=0 VNV=1 ENE=1
V1 t1 0 PULSE(0 1.0 0 1p 1p 2n 20n)
V2 t2 0 DC 0
V3 t3 0 PULSE(0 0.1 0 1p 1p 2n 20n)
Nmtj t1 t2 t3 tmz mtj
Rtmz tmz 0 1e12
.option rshunt=1e12 method=gear maxord=2
.tran 1p 5n 0 1p
.control
run
wrdata /mnt/HC_Volume_105482360/Data/eda/IEEEAccess2026-RPLA/benchmark-pla/VS-CNFET/device_models/VGSOT-MTJ/results/main1_ap2p.dat v(tmz) v(t1) v(t3) i(v1) i(v3)
.endc
.end
