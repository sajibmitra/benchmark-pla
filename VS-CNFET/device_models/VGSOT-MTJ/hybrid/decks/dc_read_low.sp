* hybrid Zhang VGSOT-MTJ + Stanford VS-CNFET 1.0.1
.control
pre_osdi /mnt/HC_Volume_105482360/Data/eda/IEEEAccess2026-RPLA/benchmark-pla/VS-CNFET/device_models/VGSOT-MTJ/osdi/vgsot_mtj.osdi
pre_osdi /mnt/HC_Volume_105482360/Data/eda/models/cntfet/vscnfet.osdi
.endc
.model nrd vscnfet_1_0_1 FETtype=1 Lg=1e-08 d=1.2e-09 W=6e-08 s=2e-08 tox=3e-9 kox=23 Geomod=1 Rcmod=0 Rs0=3300.0 Lc=12.9e-9 Lext=3.2e-9 Hg=20e-9 kspa=7.5 Efsd=0.258 Vfb=0 SDTmod=0 BTBTmod=0
.model nwr vscnfet_1_0_1 FETtype=1 Lg=1e-08 d=1.2e-09 W=6e-07 s=2e-08 tox=3e-9 kox=23 Geomod=1 Rcmod=0 Rs0=3300.0 Lc=12.9e-9 Lext=3.2e-9 Hg=20e-9 kspa=7.5 Efsd=0.258 Vfb=0 SDTmod=0 BTBTmod=0
.model mtj KEYWORD_model PAP=0 TMR=1 RA=650e-12 RV=0 NON=0 ESOT=1 ESTT=0 VNV=1 ENE=1 R_SOT_FL_DL=0.83
Vread vread 0 DC 0.05
Vrg read_g 0 DC 1.4
Vhold hold23 0 DC 1.4
Vw3 vw3 0 DC -0.02
Nrd t1 read_g vread nrd
Nhold2 t2 hold23 0 nwr
Nhold3 t3 hold23 vw3 nwr
Nmtj t1 t2 t3 tmz mtj
Rtmz tmz 0 1e12
.option rshunt=1e12
.op
.control
run
print v(t1) v(t2) v(t3) v(tmz) i(vread)
.endc
.end
