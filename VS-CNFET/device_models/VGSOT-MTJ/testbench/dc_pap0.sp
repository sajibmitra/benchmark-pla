* VGSOT-MTJ DC read, PAP=0, Spinlib Beta.1.0 OpenVAF adaptation
* Tmz reports R_MTJ in DC. rshunt holds the internal node. Not a Tong 2025 measurement.
.control
pre_osdi /mnt/HC_Volume_105482360/Data/eda/IEEEAccess2026-RPLA/benchmark-pla/VS-CNFET/device_models/VGSOT-MTJ/osdi/vgsot_mtj.osdi
.endc
.model mtj KEYWORD_model PAP=0 TMR=1 RV=0 NON=0 ESOT=1 ESTT=0 VNV=1 ENE=1
V1 t1 0 DC 0.05
V2 t2 0 DC 0
V3 t3 0 DC 0
Nmtj t1 t2 t3 tmz mtj
Rtmz tmz 0 1e12
.option rshunt=1e12
.op
.control
run
print v(t1) v(t2) v(t3) v(tmz) i(v1) i(v2) i(v3)
.endc
.end
