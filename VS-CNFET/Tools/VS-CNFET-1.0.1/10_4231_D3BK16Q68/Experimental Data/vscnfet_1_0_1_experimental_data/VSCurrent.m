% input unit: [m]
% output [A/m] for 2/3D devices and [A/channel] for 1D devices
% cinv is in a unit of [F/m^2] for 2/3D devices and [F/m] for 1D devices
function [Id,Vdsi_out] = VSCurrent_iter(vd0,vg0,vs0,par)
    vds0 = abs(vd0-vs0);
    vgs0 = vg0-min(vs0,vd0);
    
    Leff    = par.Leff;
    cinv    = par.cinv;
    mu      = par.mu;
    dibl    = par.dibl;
    vth0    = par.vth0;
    rs      = par.rs;
    alpha   = par.alpha;  % strong/weak inversion transition fitting parameter
    beta    = par.beta;  % saturation-transition-region fitting parameter
    vx0     = par.vx0;  % [m/s]
    n0      = par.n0;
    nd      = par.nd;
    Temp    = par.Temp;
    vt      = (Temp+273)*8.625e-5;
    
    [vsi,FVAL,EXITFLAG] = fzero(@(vs) myfun(vs,vds0,vgs0,rs,Leff,cinv,mu,n0,dibl,vth0,alpha,beta,vx0,nd,vt),0);
    vgsi = vgs0-vsi;
    vdsi = vds0-2*vsi;
    Vdsi_out = vdsi;
    Id = vsinternal(vdsi,vgsi,Leff,cinv,mu,n0,dibl,vth0,alpha,beta,vx0,nd,vt);
end

function id = vsinternal(vds,vgs,Leff,cinv,mu,n0,dibl,vth0,alpha,beta,vx0,nd,vt)
    vth = vth0-dibl*vds;
    Ff = 1/(1+exp((vgs-(vth-alpha*vt/2))/alpha/vt));
    nss = n0+nd*vds;
    Qx0 = cinv*nss*vt*log(1+exp((vgs-(vth-alpha*vt*Ff))/nss/vt));
    vdsats = vx0*Leff/mu;
    vdsat = vdsats*(1-Ff)+vt*Ff;
    Fs = vds/vdsat/(1+(vds/vdsat)^beta)^(1/beta);
    id = Qx0*vx0*Fs;
    if imag(id) ~= 0
        id = 0;
    end
    %%%% formula from NEEDS manual %%%%
%     Vtp = Vt0-Vdsi*delta-0.5*aphit;
%     eVgpre = exp((Vgs-Vt0)/(aphit*1.5));
%     FFpre = 1/(1+eVgpre);
%     ab=2*(1-0.99*FFpre).*phit;
%     Vcorr=(1+2*delta)*(ab/2)*(exp((-Vdsi)/(ab)));
%     Vgscorr=Vgsi+Vcorr;
%     FF=1/(1+exp((Vgscorr-Vtp)/aphit));
%     n=n0+nd*Vdsi;
%     nphit = n*phit;
%     eta=(Vgscorr-(Vt0-Vdsi*delta-FF*aphit))/(nphit);
%     Qref=Cg*nphit;
%     Qinv_corr = Qref*log(1+exp(eta));
%     Vdsats = vxo*Leff/mu;
%     Vdsat=Vdsats*(1-FF)+ phit*FF;
%     Fsat=Vdsi/Vdsat/((1+(Vdsi/Vdsat)^beta)^(1/beta));
%     id = W*Fsat*Qinv_corr*vxo;
%     if imag(id) ~= 0
%         id = 0;
%     end
end

function f = myfun(vs,vds,vgs,rs,Leff,cinv,mu,n0,dibl,vth0,alpha,beta,vx0,nd,vt)
    vdsi = vds-2*vs;
    vgsi = vgs-vs;
    f = vsinternal(vdsi,vgsi,Leff,cinv,mu,n0,dibl,vth0,alpha,beta,vx0,nd,vt)*rs-vs;
end