* DC dcmap_ra336_tmr195_low_0.01
.control
pre_osdi /mnt/HC_Volume_105482360/Data/eda/IEEEAccess2026-RPLA/benchmark-pla/VS-CNFET/device_models/VGSOT-MTJ/osdi/vgsot_mtj.osdi
.endc
.model mtj KEYWORD_model PAP=0 TMR=1.9523809523809526 RA=6.597344572538565e-10 RV=0 NON=0 ESOT=1 ESTT=0 VNV=1 ENE=1
V1 t1 0 DC 0.01
V2 t2 0 DC 0
V3 t3 0 DC -0.02
Nmtj t1 t2 t3 tmz mtj
Rtmz tmz 0 1e12
.option rshunt=1e12
.op
.control
run
print v(tmz)
.endc
.end
