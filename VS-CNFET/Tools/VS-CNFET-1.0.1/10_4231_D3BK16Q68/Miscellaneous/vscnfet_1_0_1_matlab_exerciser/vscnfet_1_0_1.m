%%%% Stanford Virtual-Source Carbon Nanotube Field-Effect Transistor (VSCNFET) Model %%%%

%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
%Copyright @ 2014 Stanford University (Stanford)
%The terms under which the software and associated documentation (the Software) is provided are as the following:
%The Software is provided "as is", without warranty of any kind, express or implied, including but not limited to the warranties of merchantability, fitness for a particular purpose and noninfringement. In no event shall the authors or copyright holders be liable for any claim, damages or other liability, whether in an action of contract, tort or otherwise, arising from, out of or in connection with the Software or the use or other dealings in the Software.
%Stanford grants, free of charge, to any users the right to modify, copy, and redistribute the Software, both within the user's organization and externally, subject to the following restrictions:
%1. The users agree not to charge for the Stanford code itself but may charge for additions, extensions, or support.
%2. In any product based on the Software, the users agree to acknowledge the Stanford Nanoelectronics Research Group of Prof. H.-S. Philip Wong that developed the software and cite the relevant publications that form the basis of the Software. This acknowledgment shall appear in the product documentation.
%3. The users agree to obey all U.S. Government restrictions governing redistribution or export of the software.
%4. The users agree to reproduce any copyright notice which appears on the software on any copy or modification of such made available to others.

% Agreed to by 
% H.-S. Philip Wong, Stanford University
% May 4, 2014
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

%%%%%%%%%%%%%%%%%%%%%
% Revision Log
%%%%%%%%%%%%%%%%%%%%%
% Ver 1.0.1     04/01/2015  by Chi-Shuen (Vince) Lee
% Modify the charge model to avoid differentiation problem at Vds = 0
%%%%%%%%%%%%%%%%%%%%%
% Ver 1.0.0 	06/02/2014  by Chi-Shuen (Vince) Lee
%	- Implemented Version 1.0.0 VSCNFET model
%%%%%%%%%%%%%%%%%%%%%

% Input:
%       vd0:    drain voltage
%       vg0:    gate voltage
%       vs0:    source voltage
%       Lg:     gate length
%       Lc:     contact length
%       Lsd:    source/drain extension length
%       W:      device width
%       tox:    gate oxide thickness
%       kox:    gate oxide dielectric constant
%       geo:    device geometry
%               - 1: gate-all-around
%               - 2: top-gate with charge screening effect
%               - 3: top-gate without charge screening effect
%       Hg:     metal gate height
%       kspa:   dielectric constant of the source/drain spacer
%       dcnt:   CNT diameter
%       s:      center-center distance between the adjacent CNTs
%       Efsd:   Fermi-level at the source/drain minus to the Ec [eV]
%               determined by the doping density
%       Vfb:    flat-band voltage [V]
%       Temp:   temperature in Celsius
%       rcmod:  Contact mode:
%               - 0: user-defined series resistance
%               - 1: transmission line model with diameter dependence
%               - 2: transmission line model without diameter dependence
%       rs0:    user-defined series resistance (Ohm per CNT, one-sided)
%       SDTmod: - 0: SDT off
%               - 1: SDT on
%               - 2: SDT on, with a lower limit of surface potential
%                    no CB-VB-CB tunneling
%       BTBTmod:- 0: without BTBT
%               - 1: with BTBT
% Output:
%       Id:     total drain current [A]
%       Ivs:    thermionic emission current [A], given by the VS model
%       Isdt:   source-to-drain tunneling current [A]
%       Ibtbt:  band-to-band tunneling current [A]
%       Qs,Qd,Qg: terminal charge without the parasitic contribution [C]
%       Cinv:   inversion gate capacitance per unit length [F/m]
%       Cp:     one-sided parasitic capacitance [F]
% Comment:
%       All the inputs and outputs follows the MKS system of units
%       The output current is for one device, not for one CNT
%       Series resistance is connected externally and solved iteratively

function [ Id,Ivs,Isdt,Ibtbt,Qs,Qd,Qg,Cinv,Cp ] = vscnfet_1_0_1( vd0,vg0,vs0,Lg,Lc,Lsd,W,tox,kox,geo,Hg,kspa,dcnt,s,Efsd,Vfb,Temp,rcmod,rs0,SDTmod,BTBTmod )
    % constants
    m0      = 9.11e-31;     % electron mass
    kB      = 1.38e-23;     % Boltzmann constant
    q       = 1.6e-19;      % electron charge
    h       = 6.626e-34;    % Planck constant
    h_bar   = h/2/pi;       % reduced Planck constant
    acc     = 0.142e-9;     % carbon-carbon distance
    Vp      = 3;            % CNT tight binding parameter
    vt      = (Temp+273.15)*kB/q;  % thermal voltage
    
    % Bias
    vds0    = abs(vd0-vs0);
    vgs0    = vg0-min(vs0,vd0);
    
    % Virtual source related internal parameters
    Ncnt    = round(W/s);    % number of CNTs in the device
    Eg      = 2*acc*Vp/dcnt;    % band gap [eV]
    kch     = 1;                % CNT dielectric constant
    Lof_sce = tox/3;            % SCE fitting parameter
    cqa     = 0.64*1e-9;        % CNT quantum capacitance param 1
    cqb     = 0.1*1e-9;         % CNT quantum capacitance param 2
    vB0     = 4.1e5;            % ballistic velocity for CNT = 1.2 nm
    d0      = 1.2e-9;           % reference CNT diameter
    mfpv    = 440e-9;           % carrier mean free path for velocity calculation
    vtha    = 0.0;              % fitting parameter to match VS current and DSDT
    
    %%%% VS parameters %%%%
    % Inversion capacitance
    if geo == 1     % GAA
        cox     = CapGAA(dcnt,tox,kox)*Ncnt;
    elseif geo == 2 % top-gate with screening
        cox     = CapTopGate(s,dcnt,tox,kox,W,1);
    elseif geo == 3 % top-gate w/o screening
        cox     = CapTopGate(s,dcnt,tox,kox,W,0);
    else
        cox     = CapGAA(dcnt,tox,kox)*Ncnt;
    end
    cqeff   = (cqa*sqrt(Eg)+cqb)*Ncnt;    % effecitve quantum capacitance
    Cinv    = cox*cqeff/(cox+cqeff);
    mu      = CNTMobility(Lg,dcnt); % Mobility
    % SCE parameters
    nsd     = CNTCarrierApprox(dcnt,Efsd+Eg/2,Temp);  % source/drain doping density
    lam     = Scalelength_GAA(kch,kox,dcnt,tox);    % scale length
    eta     = exp(-(Lg+Lof_sce*2)/lam/2);
    n0      = 1/(1-2*eta);          % SS factor at Vd = 0
    dibl    = eta;                  % drain-induced barrier lowering
    dvth    = -2*(Efsd+Eg/2)*eta;   % vt roll-off
    vB      = vB0*sqrt(dcnt/d0);    % ballistic velocity
    vxo     = vB*mfpv/(mfpv+Lg*2);        % virtual source velocity
    % Series resistance
    Rc      = RcCNT(Lc,dcnt,rcmod);
    Rext    = RextCNT(Lsd,nsd,dcnt);
    if rcmod == 0
        rs  = rs0/Ncnt;
    else
        rs  = (Rc+Rext)/Ncnt; 
    end
    vth0    = Eg/2+dvth+Vfb+vtha;   % Threshold voltage
    alpha   = 3.5;      % VS fitting parameter
    beta    = 1.8;      % VS fitting parameter
    nd      = 0;        % drain bias dependent SS factor
    
    %%%% Tunneling parameter %%%%
    Lof_sdt = (0.0263*kspa+0.056)*tox;    % SDT fitting parameter, gate length offset
%     Lof_sdt = tox/2;
    phi_on  = 0.05;      % SDT fitting parameter, Vt adjustment
    N_tun   = 100;      % resolution of energy integral
    ScatFac = mfpv/(mfpv+2*Lg);
    lam_btb = (0.092*kspa+2.13)*1e-9;
    
    
    %%%% Calculate current %%%%
    % solve internal source/drain voltages 
    [vsi,FVAL,EXITFLAG] = fzero(@(vs) myfun(rs,vs,vds0,vgs0,Lg,Cinv,mu,n0,dibl,vth0,alpha,beta,vxo,nd,vt,Eg,phi_on,Efsd,lam,Lof_sdt,Ncnt,ScatFac,N_tun,lam_btb,SDTmod,BTBTmod),0);
    vgsi = vgs0-vsi;
    vdsi = vds0-2*vsi;
    
    [Id,Ivs,Isdt,Ibtbt] = IdInternal(vdsi,vgsi,Lg,Cinv,mu,n0,dibl,vth0,alpha,beta,vxo,nd,vt,Eg,phi_on,Efsd,lam,Lof_sdt,Ncnt,ScatFac,N_tun,lam_btb,SDTmod,BTBTmod);

    
    %%%% Charge model %%%%
    % Internal Parameters
    avt     = alpha*vt;
    nss     = n0+nd*vdsi;       % SS factor
    vth     = vth0-dibl*vdsi;   % threshold voltage
    Ff      = 1/(1+exp((vgsi-(vth-avt/2))/avt));
    Qcha    = Cinv*nss*vt*log(1+exp((vgsi-(vth-avt*Ff))/nss/vt));
    
    % Charge correction due to 1-D quantum capacitance
    alphab  = 3.5;
    bvt     = alphab*vt;
    nb      = 1.5;
    vthb    = vth+0.2*Eg+0.13;
    Ffb     = 1/(1+exp((vgsi-(vthb-bvt/2))/bvt));
    cqinf   = 8*q/(3*acc*pi*Vp)*Ncnt;  % cqinf = 3.2e-10 [F/m]
    cinvb   = cox*cqinf/(cox+cqinf);
    Qchb    = (Cinv-cinvb)*nb*vt*log(1+exp((vgsi-(vthb-bvt*Ffb))/nb/vt));
    Qch     = -Lg*(Qcha-Qchb);
    
    % Charge version vdsat
    vgt     = Qcha/Cinv;
    Vdsatq  = sqrt(Ff*avt^2+vgt^2);
    Fsatq   = (vdsi/Vdsatq)/((1+(vdsi/Vdsatq)^beta)^(1/beta));
    
    % Drift-Diffusion, Tsividis, 2nd Ed., Eq. (7.4.19) and (7.4.20)
    eta     = 1-Fsatq;
    QsDD    = Qch*(6+12*eta+8*eta^2+4*eta^3)/(15*(1+eta)^2);
    QdDD    = Qch*(4+8*eta+12*eta^2+6*eta^3)/(15*(1+eta)^2);
    
    % Quasi-Ballistic transport, assume parabolic potential profile
    zeta    = 0.1;  % fitting parameter
    meff    = 2/9*Eg/q*(h_bar/acc/Vp)^2/m0;     % CNT effective mass
    kqb     = 2*q*vdsi*zeta/(meff*m0*vxo^2);
    SMALL_VAL = 1e-20;
    tol     = SMALL_VAL*(vxo*vxo*meff/2/q/zeta);
    if vdsi < tol
        QsB     = Qch*(0.5 - kqb/24 + kqb^2/80);
        QdB     = Qch*(0.5 - kqb/8 + kqb^2/16);
    else
        QsB     = Qch*(asinh(sqrt(kqb))/sqrt(kqb)-(sqrt(kqb+1)-1)/kqb);
        QdB     = Qch*((sqrt(kqb+1)-1)/kqb);
    end
    
    Fsatq2  = Fsatq^2;
    Qs      = QsDD*(1-Fsatq2) + QsB*Fsatq2;
    Qd      = QdDD*(1-Fsatq2) + QdB*Fsatq2;
    Qg      = -(Qs+Qd);
    
    %%%% Parasitic Capacitance %%%%
    if geo == 2
        scmod   = 1;    % fringe capacitance w/ charge screening
    else
        scmod   = 0;    % fringe capacitance w/o charge screening
    end
    Cf      = CapFringe(Lsd,tox,dcnt,s,W,kspa,scmod);  % fringe capacitance
    Cg2c    = CapC2C(Lsd,Lg,Hg,W,kspa);     % gate-to-contact parasitic capacitance
    Cp      = (Cf+Cg2c);
end

% IdInternal: drain current generator
function [Id,Ivs,Isdt,Ibtbt] = IdInternal(vds,vgs,Lg,Cinv,mu,n0,dibl,vth0,alpha,beta,vxo,nd,vt,Eg,phi_on,Efsd,lam,Lof_sdt,Ncnt,ScatFac,N_tun,lam_btb,SDTmod,BTBTmod)
    q       = 1.6e-19;      % electron charge
    h       = 6.626e-34;    % Planck constant
    h_bar   = h/2/pi;       % reduced Planck constant
    vF      = 1e6;          % Fermi velocity
    
    %%%% virtual source current %%%%
    vth     = vth0-dibl*vds;
    Ff      = 1/(1+exp((vgs-(vth-alpha*vt/2))/alpha/vt));
    nss     = n0+nd*vds;
    Qxo     = Cinv*nss*vt*log(1+exp((vgs-(vth-alpha*vt*Ff))/nss/vt));
    vdsats  = vxo*Lg/mu;
    vdsat   = vdsats*(1-Ff)+vt*Ff;
    Fs      = vds/vdsat/(1+(vds/vdsat)^beta)^(1/beta);
    Ivs     = Qxo*vxo*Fs;
    
    %%%% source-to-drain tunneling %%%%
    if SDTmod ~= 0
        % surface potential
        if SDTmod == 1
            if Qxo == 0
                psys    = (vgs-(vth-alpha*vt*Ff))/nss+Eg/2-phi_on;
            else
                psys    = log(Qxo/(Cinv*nss*vt))*vt+Eg/2-phi_on;
            end
        else    % psys is clamped at occurrence of CB-VB-CB tunneling
            Qmin    = exp((Efsd-Eg+phi_on)/vt);
            psys    = log(Qxo/(Cinv*nss*vt)+Qmin)*vt+Eg/2-phi_on;
        end
        Isdt    = SDT( Eg,Efsd,psys,Lg,Lof_sdt,vds,lam,vt,N_tun );
        Isdt    = Isdt*ScatFac*Ncnt;
    else
        Isdt    = 0;
    end
    
    %%%% band-to-band tunneling %%%%
    if vds <= Eg || BTBTmod == 0
        Ibtbt   = 0;
    else
        Ew      = vds-Eg;
        dE      = Ew/N_tun;
        Ei      = dE/2:dE:Ew; 
        prefac  = Eg*q/(h_bar*vF);
        zeta    = -1-2*Ei/Eg;
        tb      = -lam_btb*pi*(zeta+sqrt(zeta.^2-1));
        Ti      = exp(-prefac*tb);
        Efs     = Efsd+vds;
        Efd     = Efsd;
        igrid   = Ti.*(1./(1+exp((Ei-Efs)/vt))-1./(1+exp(((Ei-Efd))/vt)));
        Ibtbt   = 4*q^2/h*sum(igrid)*dE*ScatFac*Ncnt;
    end
    
    Id  = Ivs+Isdt+Ibtbt;
end

% myfun: iterative solver for internal node voltages
function f = myfun(rs,vs,vds,vgs,Lg,Cinv,mu,n0,dibl,vth0,alpha,beta,vxo,nd,vt,Eg,phi_on,Efsd,lam,Lof_sdt,Ncnt,ScatFac,N_tun,lam_btb,SDTmod,BTBTmod)
    vdsi = vds-2*vs;
    vgsi = vgs-vs;
    Id  = IdInternal(vdsi,vgsi,Lg,Cinv,mu,n0,dibl,vth0,alpha,beta,vxo,nd,vt,Eg,phi_on,Efsd,lam,Lof_sdt,Ncnt,ScatFac,N_tun,lam_btb,SDTmod,BTBTmod);
    Id  = real(Id);
    f = Id*rs-vs;
end

% source-to-drain tunneling function
function [ isdt ] = SDT( Eg,Efsd,psys,Lg,Lof,vds,lam,vt,N_tun )
    h       = 6.626e-34;
    h_bar   = h/2/pi;
    vF      = 1e6;
    q       = 1.6e-19;
    
    Lh      = Lg/2+Lof;
    
    % top of the barrier; to avoid Et < -Efsd
    Et0     = Eg/2-psys;
    aEt     = 0.05;
    Et      = (Et0+Efsd) + aEt*log(1+exp(-(Et0+Efsd)/aEt))-Efsd;
    Etx     = Et+Efsd;
    
    Eitop   = min(Et,0.4);
%     Eitop   = Et;
    dE      = (Eitop+Efsd)/N_tun;
    Ei      = -Efsd+dE/2:dE:Eitop;
    
    prefac  = Eg*q/(h_bar*vF);
    tbs     = SDTProb( Et,-Efsd,Ei,Lh,Eg,lam );
    tbd     = SDTProb( Et,-Efsd-vds,Ei,Lh,Eg,lam );
    Ti      = exp(-prefac*(tbs+tbd));
    Efs     = 0;
    Efd     = -vds;
    igrid   = Ti.*(1./(1+exp((Ei-Efs)/vt))-1./(1+exp(((Ei-Efd))/vt)));
    isdt    = 4*q^2/h*sum(igrid)*dE;
end

% SDTProb: SDT probability; Ec = a*exp(x/lambda)+b
% Et == Ec(x=0); El == Ec(x=L)
function y = SDTProb( Et,El,Ei,L,Eg,lambda )
    a       = -(Et-El)/(exp(L/lambda)-1);   
    b       = Et-a;
    x0      = 1-2*(a+b-Ei)/Eg;
    x0(Et > Ei+Eg) = -1;
    x1      = 1;
    zeta    = 2*(b-Ei)/Eg-1;
    y       = (SDTProbInt(x1,zeta)-SDTProbInt(x0,zeta))*lambda;
end

% SDTProbInt: integrate sqrt(1-x^2)/(x+zeta)   
function y = SDTProbInt(x,zeta)
    rb      = sqrt(zeta.^2-1).*sqrt(1-x.^2)./(zeta.*x+1);
    z       = zeta.*x+1;
    theta   = atan(rb);
    theta(z==0) = -pi/2;
    theta(z>0)  = theta(z>0)-pi;
    y       = sqrt(zeta.^2-1).*theta+ zeta.*asin(x) + sqrt(1 - x.^2);
end