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
SDTmod  = 2;
BTBTmod = 1;
Vdd     = 0.71;

%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% id-vg
vg = -Vdd:0.01:Vdd;
vd_bias = [0.05,Vdd];
vs = 0;

for iid = 1:length(vd_bias)
    for iig = 1:length(vg)
        [ Id(iig,iid),Ivs(iig,iid),Idsdt(iig,iid),Ibtbt(iig,iid),Qs(iig,iid),Qd(iig,iid),Qg(iig,iid) ] = ...
            vscnfet_1_0_1( vd_bias(iid),vg(iig),vs,Lg,Lc,Lext,W,tox,kox,geo,Hg,kspa,dcnt,cspa,Efsd,Vfb,Temp,rcmod,rs0,SDTmod,BTBTmod );
    end
end

figure(1);
semilogy(vg,Id,'linewidth',4);
set(gca,'linew',4,'fontsize',20)
ylabel('(log) I_d (A/\mum)','fontsize',20)
xlabel('V_g_s (V)','fontsize',20)
set(gca,'ylim',[1e-9,1e-2],'ytick',logspace(-9,-2,8))
set(gca,'xlim',[-inf,inf])

%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% id-vd
clear Id
vd = 0:0.01:Vdd;
vg = Vdd:-0.1:0.1;
vs = 0;

for iid = 1:length(vd)
    for iig = 1:length(vg)
        [ Id(iig,iid),Ivs(iig,iid),Idsdt(iig,iid),Ibtbt(iig,iid),Qs(iig,iid),Qd(iig,iid),Qg(iig,iid) ] = ...
            vscnfet_1_0_1( vd(iid),vg(iig),vs,Lg,Lc,Lext,W,tox,kox,geo,Hg,kspa,dcnt,cspa,Efsd,Vfb,Temp,rcmod,rs0,SDTmod,BTBTmod );
    end
end

figure(2);
plot(vd,Id*1e3,'linewidth',4);
set(gca,'linew',4,'fontsize',20)
ylabel('I_d (mA/\mum)','fontsize',20)
xlabel('V_d_s (V)','fontsize',20)
set(gca,'xlim',[0,inf],'xtick',0:0.1:0.7)