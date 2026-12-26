* VSCNFET Demo: small-signal gate capacitance at Vds = 0
.op
.options POST

.param   TEMP=25
.hdl 'vscnfet_1_0_1.va'

.param supply=0.71
.param Lg=11.7e-9
.param Lc=12.9e-9
.param Lext=3.2e-9
.param s=10e-9
.param Hg=20e-9
.param W=1e-6
.param Geomod=1
.param SDTmod=1
.param BTBTmod=1
.param Rcmod=1
.param Rs0=0
.param Vfb=0.015
.param Dia=1.2e-9

.param AC_stimulus = 1
.param AC_freq = 1e6
.param gate = 0
.param Cgs = 0
.param Cgd = 0
.param Cgate = 0
.param vd = 0

vdrainn drainn gnd 'vd'
vdrainp drainp gnd 'supply-vd'
vdd vdd gnd 'supply'
V_0 net_1 Gnd DC gate 
V_1 net_2 net_1 AC AC_stimulus 
x_0 drainn net_2 Gnd vscnfet_1_0_1 FETtype=1
+Lg=Lg Lc=Lc Lext=Lext s=s Hg=Hg W=W Geomod=Geomod Vfb=Vfb
x_1 drainp net_2 vdd vscnfet_1_0_1 FETtype=-1
+Lg=Lg Lc=Lc Lext=Lext s=s Hg=Hg W=W Geomod=Geomod Vfb='-Vfb'

.print AC vgs_n = par( 'gate' )
.print AC Cgs_n = par('I(x_0.s) / (2*3.141592 * AC_freq) * 1E15 / AC_stimulus')
.print AC Cgd_n = par('I(x_0.d) / (2*3.141592 * AC_freq) * 1E15 / AC_stimulus')
.print AC Cgate_n = par('I(x_0.g) / (2*3.141592 * AC_freq) * 1E15 / AC_stimulus')

.print AC vgs_p = par( 'supply - gate' )
.print AC Cgs_p = par('I(x_1.s) / (2*3.141592 * AC_freq) * 1E15 / AC_stimulus')
.print AC Cgd_p = par('I(x_1.d) / (2*3.141592 * AC_freq) * 1E15 / AC_stimulus')
.print AC Cgate_p = par('I(x_1.g) / (2*3.141592 * AC_freq) * 1E15 / AC_stimulus')


.AC lin 1 'AC_freq' 'AC_freq' SWEEP gate 0 'supply' 0.05

.END
