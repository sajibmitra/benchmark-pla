* p2ap_isot_pos
.control
pre_osdi /mnt/HC_Volume_105482360/Data/eda/IEEEAccess2026-RPLA/benchmark-pla/VS-CNFET/device_models/VGSOT-MTJ/osdi/vgsot_mtj.osdi
.endc
.model mtj KEYWORD_model PAP=0 TMR=1 RA=650e-12 RV=0 NON=0 ESOT=1 ESTT=0 VNV=1 ENE=1 sim_step=1p
V1 t1 0 PULSE(0 0.05282 0 1p 1p 2n 40n)
V2 t2 0 DC 0
V3 t3 0 PULSE(0 -0.10564 0 1p 1p 2n 40n)
Nmtj t1 t2 t3 tmz mtj
Rtmz tmz 0 1e12
.option rshunt=1e12 method=gear maxord=2
.tran 1p 8n 0 1p
.control
run
wrdata /mnt/HC_Volume_105482360/Data/eda/IEEEAccess2026-RPLA/benchmark-pla/VS-CNFET/device_models/VGSOT-MTJ/results/p2ap_isot_pos.dat v(tmz) v(t1) v(t3) i(v1) i(v3) v(nmtj#Ttheta) v(nmtj#Tphi)
.endc
.end
