* VSCNFET Demo: Id-Vds and Id-Vgs of P-type CNFET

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
.param SDTmod=2
.param BTBTmod=1
.param Rcmod=1
.param Rs0=0
.param Vfbp=-0.015
.param Dia=1.2e-9

xnfet d g s vscnfet_1_0_1 FETtype=-1
+Lg=Lg Lc=Lc Lext=Lext s=s Hg=Hg W=W Geomod=Geomod Vfb=Vfbp dcnt=Dia
+SDTmod=SDTmod BTBTmod=BTBTmod Rcmod=Rcmod Rs0=Rs0

Vd 	d 	gnd	0.6
Vg	g	gnd	0
Vs	s	gnd	'supply'

***********************************************************************
* Measurements
***********************************************************************
* test nFETs, Ids vs. Vgs
.DC       Vg  START='0'     STOP='supply'   STEP='0.01'
+ 	Sweep	Vd	POI 2 0 'supply-0.05'

* test nFETs, Ids vs. Vds
.DC       Vd  START='0'    STOP='supply'   STEP='0.01'
+ 	Sweep	Vg	START=0     STOP='supply'   STEP='0.2*supply'

.print dc idd=par('-i(xnfet.d)')

.end 




