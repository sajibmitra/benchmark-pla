* hybrid Zhang VGSOT-MTJ + Stanford VS-CNFET 1.0.1
.control
pre_osdi /mnt/HC_Volume_105482360/Data/eda/IEEEAccess2026-RPLA/benchmark-pla/VS-CNFET/device_models/VGSOT-MTJ/osdi/vgsot_mtj.osdi
pre_osdi /mnt/HC_Volume_105482360/Data/eda/models/cntfet/vscnfet.osdi
.endc
.model nrd vscnfet_1_0_1 FETtype=1 Lg=1e-08 d=1.2e-09 W=6e-08 s=2e-08 tox=3e-9 kox=23 Geomod=1 Rcmod=0 Rs0=3300.0 Lc=12.9e-9 Lext=3.2e-9 Hg=20e-9 kspa=7.5 Efsd=0.258 Vfb=0 SDTmod=0 BTBTmod=0
.model nwr vscnfet_1_0_1 FETtype=1 Lg=1e-08 d=1.2e-09 W=6e-07 s=2e-08 tox=3e-9 kox=23 Geomod=1 Rcmod=0 Rs0=3300.0 Lc=12.9e-9 Lext=3.2e-9 Hg=20e-9 kspa=7.5 Efsd=0.258 Vfb=0 SDTmod=0 BTBTmod=0
.model mtj KEYWORD_model PAP=1 TMR=1 RA=650e-12 RV=0 NON=0 ESOT=1 ESTT=0 VNV=1 ENE=1 sim_step=1p R_SOT_FL_DL=0.83
Vw1 vw1 0 PWL(0 0 0.20n 0 0.25n 1.0 2.25n 1.0 2.75n 1e-06 12n 1e-06)
Vw3 vw3 0 PWL(0 0 0.20n 0 0.25n -0.147 2.25n -0.147 2.75n 1e-06 12n 1e-06)
Vwg write_g 0 PWL(0 0 0.20n 0 0.25n 1.4 8.20n 1.4 8.30n 0 12n 0)
Vdis1 dis1 0 PWL(0 1.0 0.10n 1.0 0.15n 0 12n 0)
Vdis23 dis23 0 PWL(0 1.0 0.10n 1.0 0.15n 0 12n 0)
Vhold hold23 0 PWL(0 0 8.15n 0 8.20n 1.4 12n 1.4)
Vread vread 0 PWL(0 1e-06 8.40n 1e-06 8.50n 0.05 10.50n 0.05 10.60n 1e-06 12n 1e-06)
Vrg read_g 0 PWL(0 0 8.40n 0 8.50n 1.4 10.50n 1.4 10.60n 0 12n 0)
Nwr1 t1 write_g vw1 nrd
Ndis1 t1 dis1 0 nrd
Nrd t1 read_g vread nrd
Nwr2 t2 write_g 0 nwr
Ndis2 t2 dis23 0 nwr
Nhold2 t2 hold23 0 nwr
Nwr3 t3 write_g vw3 nwr
Ndis3 t3 dis23 0 nwr
Nhold3 t3 hold23 vw3 nwr
Nmtj t1 t2 t3 tmz mtj
Rtmz tmz 0 1e12
.option rshunt=1e12 method=gear maxord=2
.tran 1p 12n 0 1p
.control
run
wrdata /mnt/HC_Volume_105482360/Data/eda/IEEEAccess2026-RPLA/benchmark-pla/VS-CNFET/device_models/VGSOT-MTJ/hybrid/results/pap1_neg_strip.dat v(tmz) v(t1) v(t2) v(t3) v(vw1) v(vw3) i(vw1) i(vw3) v(vread) i(vread) v(nmtj#Tx) v(write_g) v(read_g)
.endc
.end
