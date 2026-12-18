* VGSOT-MTJ transient smoke test, PAP=0
* Manual Main_1 stimulus: V1=1 V, V3=0.1 V. Tmz reports mz in transient.
.control
pre_osdi /mnt/HC_Volume_105482360/Data/eda/IEEEAccess2026-RPLA/benchmark-pla/VS-CNFET/device_models/VGSOT-MTJ/osdi/vgsot_mtj.osdi
.endc
.model mtj KEYWORD_model PAP=0 TMR=1 RV=0 NON=0 ESOT=1 ESTT=0 VNV=1 ENE=1
V1 t1 0 DC 1.0
V2 t2 0 DC 0
V3 t3 0 PULSE(0 0.1 0.2n 10p 10p 2n 8n)
Nmtj t1 t2 t3 tmz mtj
Rtmz tmz 0 1e12
.option rshunt=1e12 method=gear maxord=2
.tran 1p 4n 0 1p
.control
run
wrdata /mnt/HC_Volume_105482360/Data/eda/IEEEAccess2026-RPLA/benchmark-pla/VS-CNFET/device_models/VGSOT-MTJ/results/tran_smoke.dat v(tmz) v(t1) v(t3) i(v1) i(v3)
print v(tmz) at=0 v(tmz) at=1n v(tmz) at=3n
.endc
.end
