* VSCNFET Demo: 9-statge ring oscillator transient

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

x1 vdd n1 n2 inv
x2 vdd n2 n3 inv
x3 vdd n3 n4 inv
x4 vdd n4 n5 inv
x5 vdd n5 n6 inv
x6 vdd n6 n7 inv
x7 vdd n7 n8 inv
x8 vdd n8 n9 inv
x9 vdd n9 n1 inv

vdd vdd gnd 'supply'


*.meas tran tfall trig v(in) val='supply/2' rise=1
*+ 				 targ v(out) val='supply/2' fall=1
*.meas tran trise trig v(in) val='supply/2' fall=2
*+ 				 targ v(out) val='supply/2' rise=2

.ic v(n1) = 0

.tran 0.1p 300p

.end 
