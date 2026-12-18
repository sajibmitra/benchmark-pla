* transient PAP=0 V1=0.8 V3pulse=-0.4
.control
pre_osdi /mnt/HC_Volume_105482360/Data/eda/IEEEAccess2026-RPLA/benchmark-pla/VS-CNFET/device_models/VGSOT-MTJ/osdi/vgsot_mtj.osdi
.endc
.model mtj KEYWORD_model PAP=0 TMR=1.0 RV=0 NON=0 ESOT=1 ESTT=0 VNV=1 ENE=1
V1 t1 0 DC 0.8
V2 t2 0 DC 0
V3 t3 0 PULSE(0 -0.4 0.2n 10p 10p 3.0n 8.0n)
Nmtj t1 t2 t3 tmz mtj
Rtmz tmz 0 1e12
.option rshunt=1e12 method=gear maxord=2
.tran 1p 6.0n 0 1p
.control
run
wrdata /mnt/HC_Volume_105482360/Data/eda/IEEEAccess2026-RPLA/benchmark-pla/VS-CNFET/device_models/VGSOT-MTJ/results/tran_p_to_ap_v1_0.8.dat v(tmz) v(t1) v(t2) v(t3) i(v1) i(v2) i(v3)
.endc
.end
