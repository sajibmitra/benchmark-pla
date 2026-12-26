* VSCNFET Demo: fan-out-4 inverter chain transient simulation

.options POST

.param   TEMP=25 
.hdl 'vscnfet_1_0_1.va'

.param supply=0.71
.param fo=4
.param tcyc=300p
.param trf=1p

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
.param Vfbn=0.015
.param Vfbp=-0.015
.param Dia=1.2e-9

.subckt inv vdd in out
xn out in gnd vscnfet_1_0_1 FETtype=1
+Lg=Lg Lc=Lc Lext=Lext s=s Hg=Hg W=W Geomod=Geomod Vfb=Vfbn dcnt=Dia
+SDTmod=SDTmod BTBTmod=BTBTmod Rcmod=Rcmod Rs0=Rs0
xp out in vdd vscnfet_1_0_1 FETtype=-1
+Lg=Lg Lc=Lc Lext=Lext s=s Hg=Hg W=W Geomod=Geomod Vfb=Vfbp dcnt=Dia
+SDTmod=SDTmod BTBTmod=BTBTmod Rcmod=Rcmod Rs0=Rs0
.ends inv

x1 vdd ck in inv m=1
x2 vdd in out inv m='fo'
x3 vdd out n1 inv m='fo*fo'
x4 vdd n1 n2 inv m='fo*fo*fo'
//cic out gnd 'cic*fo*fo'

vdd vdd gnd 'supply'
vck ck gnd pulse 0 'supply' 'tcyc/2' trf trf 'tcyc/2-trf' tcyc

.meas tran tfall trig v(in) val='supply/2' rise=1
+ 				 targ v(out) val='supply/2' fall=1
.meas tran trise trig v(in) val='supply/2' fall=2
+ 				 targ v(out) val='supply/2' rise=2


.tran 0.1p 'tcyc*3'

.end 
