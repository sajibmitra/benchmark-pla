clear
clc

%%%% VS parameters %%%%
Lg      = 3e-6;
cinv    = 1.56e-10;    
mu      = 0.21;  
dibl    = 0.104;    
vth0    = 1.01;     
rs      = 5.5e3;    
alpha   = 3.5;     
beta    = 1.8;      
vx0     = 0.47e5;     
n0      = 1.5;     
nd      = 0;
Temp    = 27;
vspar.Leff = Lg;
vspar.cinv = cinv;
vspar.mu = mu;
vspar.dibl = dibl;
vspar.vth0 = vth0;
vspar.rs = rs;
vspar.alpha = alpha;
vspar.beta = beta;
vspar.vx0 = vx0;
vspar.n0 = n0;
vspar.nd = nd;
vspar.Temp = Temp;
vspar

%%%% Plot Experimental Data %%%%
datafile = 'idvd_ibm_3um.mat';
data = load(datafile);
datavg = data.vg_bias;
datavd = data.vd;
dataid = data.id;
vg_bias = [2,1.75,1.5,1.25];
vd_range = [0,1];
[dum vd_ind1] = min(abs(datavd-vd_range(1)));
[dum vd_ind2] = min(abs(datavd-vd_range(2)));
fig2 = figure(2);
set(fig2,'position',[13,63,560,420])
for ii_g = 1:length(vg_bias)
    [dum vg_ind] = min(abs(datavg-vg_bias(ii_g)));
    iddata(ii_g,:) = dataid(vg_ind,vd_ind1:vd_ind2);
end
plot(datavd(vd_ind1:4:vd_ind2),iddata(:,1:4:end)*1e6,'o','markersize',12,'linewidth',2.5)
hold on
xlabel('V_d_s [V]','fontsize',20)
ylabel('I_d [uA]','fontsize',20)
set(gca,'linewidth',4,'fontsize',20)
set(gca,'xtick',0:0.2:1)
set(gca,'xlim',[0,inf])
% set(gca,'ylim',[0,6])
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

%%%% Calculation by the VS model %%%%
vd = linspace(min(vd_range),max(vd_range),50);
vs = 0;
for ii_vg = 1:length(vg_bias)
    for ii_vd = 1:length(vd)
        idvd(ii_vg,ii_vd) = VSCurrent(vd(ii_vd),vg_bias(ii_vg),vs,vspar);
    end
end
plot(vd,idvd*1e6,'linewidth',4);
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%