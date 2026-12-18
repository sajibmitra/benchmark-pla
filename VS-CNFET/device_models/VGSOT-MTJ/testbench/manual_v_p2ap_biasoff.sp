* Manual strip pulse, MTJ bias removed after the write.
* V1=1 V only while V3=0.1 V. Then both return to 0.
.control
pre_osdi /mnt/HC_Volume_105482360/Data/eda/IEEEAccess2026-RPLA/benchmark-pla/VS-CNFET/device_models/VGSOT-MTJ/osdi/vgsot_mtj.osdi
.endc
.model mtj KEYWORD_model PAP=0 TMR=1 RV=0 NON=0 ESOT=1 ESTT=0 VNV=1 ENE=1
V1 t1 0 PULSE(0 1.0 0.2n 10p 10p 2n 10n)
V2 t2 0 DC 0
V3 t3 0 PULSE(0 0.1 0.2n 10p 10p 2n 10n)
Nmtj t1 t2 t3 tmz mtj
Rtmz tmz 0 1e12
.option rshunt=1e12 method=gear maxord=2
.tran 1p 8n 0 1p
.control
run
wrdata /mnt/HC_Volume_105482360/Data/eda/IEEEAccess2026-RPLA/benchmark-pla/VS-CNFET/device_models/VGSOT-MTJ/results/manual_v_p2ap_biasoff.dat v(tmz) v(t1) v(t3) i(v3)
.endc
.end
