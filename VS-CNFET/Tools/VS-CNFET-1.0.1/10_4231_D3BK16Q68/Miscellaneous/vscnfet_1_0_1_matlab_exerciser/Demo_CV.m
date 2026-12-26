clear
clc

% Geometry and design parameters
Lg      = 11.7e-9;
Lc      = 12.9e-9;
Lext    = 3.2e-9;
W       = 1e-6;
tox     = 3e-9;
kox     = 23;
geo     = 1;
Hg      = 20e-9;
kspa    = 7.5;
dcnt    = 1.2e-9;
cspa    = 10e-9;
Efsd    = 0.258;
Vfb     = 0.015;
Temp    = 25;
rcmod   = 1;
rs0     = 0;
SDTmod  = 1;
BTBTmod = 1;

%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% Small-signal capacitance vs. Vgs, Vds = 0.05
vg      = 0:0.01:1.0;
vd      = 0.05;
vs      = 0;
dv      = 1e-5;

for iid = 1:length(vd)
    for iig = 1:length(vg)
        [ Id,Ivs,Idsdt,Ibtbt,Qs(iig,iid),Qd(iig,iid),Qg(iig,iid),Cinv,Cp ] = ...
            vscnfet_1_0_1( vd(iid),vg(iig),vs,Lg,Lc,Lext,W,tox,kox,geo,Hg,kspa,dcnt,cspa,Efsd,Vfb,Temp,rcmod,rs0,SDTmod,BTBTmod );
        [ Id,Ivs,Idsdt,Ibtbt,Qs_vg(iig,iid),Qd_vg(iig,iid),Qg_vg(iig,iid) ] = ...
            vscnfet_1_0_1( vd(iid),vg(iig)+dv,vs,Lg,Lc,Lext,W,tox,kox,geo,Hg,kspa,dcnt,cspa,Efsd,Vfb,Temp,rcmod,rs0,SDTmod,BTBTmod );
        [ Id,Ivs,Idsdt,Ibtbt,Qs_vd(iig,iid),Qd_vd(iig,iid),Qg_vd(iig,iid) ] = ...
            vscnfet_1_0_1( vd(iid)+dv,vg(iig),vs,Lg,Lc,Lext,W,tox,kox,geo,Hg,kspa,dcnt,cspa,Efsd,Vfb,Temp,rcmod,rs0,SDTmod,BTBTmod );
        [ Id,Ivs,Idsdt,Ibtbt,Qs_vs(iig,iid),Qd_vs(iig,iid),Qg_vs(iig,iid) ] = ...
            vscnfet_1_0_1( vd(iid),vg(iig),vs+dv,Lg,Lc,Lext,W,tox,kox,geo,Hg,kspa,dcnt,cspa,Efsd,Vfb,Temp,rcmod,rs0,SDTmod,BTBTmod );
    end
end
Cgg     = ((Qg_vg-Qg)/dv+2*Cp)/W;
Cgd     = (-(Qg_vd-Qg)/dv+Cp)/W;
Cgs     = (-(Qg_vs-Qg)/dv+Cp)/W;


figure(1);
plot(vg,Cgg*1e9,vg,Cgs*1e9,vg,Cgd*1e9,'linew',4)
set(gca,'xlim',[-inf,inf])
ylabel('Capacitance (fF/\mum)','fontsize',20)
xlabel('V_g_s (V)','fontsize',20)
legend('C_G_G','C_G_S','C_G_D',2)
set(gca,'linew',4,'fontsize',20)

%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% Small-signal capacitance vs. Vds, Vgs = 0.7
clear Qg* Qs* Qd*
vd      = 0:0.01:1;
vg      = 0.7;
vs      = 0;
dv      = 1e-5;

for iid = 1:length(vd)
    for iig = 1:length(vg)
        [ Id,Ivs,Idsdt,Ibtbt,Qs(iig,iid),Qd(iig,iid),Qg(iig,iid),Cinv,Cp ] = ...
            vscnfet_1_0_1( vd(iid),vg(iig),vs,Lg,Lc,Lext,W,tox,kox,geo,Hg,kspa,dcnt,cspa,Efsd,Vfb,Temp,rcmod,rs0,SDTmod,BTBTmod );
        [ Id,Ivs,Idsdt,Ibtbt,Qs_vg(iig,iid),Qd_vg(iig,iid),Qg_vg(iig,iid) ] = ...
            vscnfet_1_0_1( vd(iid),vg(iig)+dv,vs,Lg,Lc,Lext,W,tox,kox,geo,Hg,kspa,dcnt,cspa,Efsd,Vfb,Temp,rcmod,rs0,SDTmod,BTBTmod );
        [ Id,Ivs,Idsdt,Ibtbt,Qs_vd(iig,iid),Qd_vd(iig,iid),Qg_vd(iig,iid) ] = ...
            vscnfet_1_0_1( vd(iid)+dv,vg(iig),vs,Lg,Lc,Lext,W,tox,kox,geo,Hg,kspa,dcnt,cspa,Efsd,Vfb,Temp,rcmod,rs0,SDTmod,BTBTmod );
        [ Id,Ivs,Idsdt,Ibtbt,Qs_vs(iig,iid),Qd_vs(iig,iid),Qg_vs(iig,iid) ] = ...
            vscnfet_1_0_1( vd(iid),vg(iig),vs+dv,Lg,Lc,Lext,W,tox,kox,geo,Hg,kspa,dcnt,cspa,Efsd,Vfb,Temp,rcmod,rs0,SDTmod,BTBTmod );
    end
end
Cgg     = ((Qg_vg-Qg)/dv+2*Cp)/W;
Cgd     = (-(Qg_vd-Qg)/dv+Cp)/W;
Cgs     = (-(Qg_vs-Qg)/dv+Cp)/W;


figure(2);
plot(vd,Cgg*1e9,vd,Cgs*1e9,vd,Cgd*1e9,'linew',4)
set(gca,'ylim',[0,1.6])
set(gca,'xlim',[-inf,inf])
ylabel('Capacitance (fF/\mum)','fontsize',20)
xlabel('V_d_s (V)','fontsize',20)
legend('C_G_G','C_G_S','C_G_D',3)
set(gca,'linew',4,'fontsize',20)