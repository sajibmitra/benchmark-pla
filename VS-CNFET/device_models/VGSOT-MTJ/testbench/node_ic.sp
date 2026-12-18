* Check angle-node initial conditions. PAP=1, zero bias, 20 ps.
.control
pre_osdi /mnt/HC_Volume_105482360/Data/eda/IEEEAccess2026-RPLA/benchmark-pla/VS-CNFET/device_models/VGSOT-MTJ/osdi/vgsot_mtj.osdi
.endc
.model mtj KEYWORD_model PAP=1 TMR=1 RV=0 NON=0 ESOT=1 ESTT=0 VNV=1 ENE=1
V1 t1 0 DC 0
V2 t2 0 DC 0
V3 t3 0 DC 0
Nmtj t1 t2 t3 tmz mtj
Rtmz tmz 0 1e12
.option rshunt=1e12 method=gear maxord=2
.tran 1p 20p 0 1p
.control
run
print all
wrdata /mnt/HC_Volume_105482360/Data/eda/IEEEAccess2026-RPLA/benchmark-pla/VS-CNFET/device_models/VGSOT-MTJ/results/node_ic.dat v(tmz)
.endc
.end
