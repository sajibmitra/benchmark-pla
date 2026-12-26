% CNTCarrierApprox: approximate carrier density in a CNT
% Input:
%   d:      CNT diameter [m]
%   Ef:     Fermi level with reference to Efi
%   T:      temperature in Celsius
% Output:
%   n:      carrier density [1/m]
% Comment:
%   Ref:    Frégonèse, "Computationally Efficient Physics-Based Compact
%           CNTFET Model for Circuit Design," TED, 2008
%   Include the first 2 subbands
 
function n = CNTCarrierApprox(d,Ef,T)
    acc     = 0.142e-9;
    Vp      = 3;
    Eg      = 2*Vp*acc/d;
    Evh     = Eg/2;
    kB      = 1.38e-23;
    q       = 1.6e-19;
    vt      = kB*(T+273.15)/q;
    
    x       = exp((Evh-Ef)/vt);
    n0      = 8/3/pi/acc/Vp;
    n1      = n0*sqrt(pi*vt/2)*sqrt(Evh)/x;
    a0      = 1/(1+x);
    a1      = -x/vt/(1+x)^2;
    del     = Ef + vt*log(1+x);
    d2_E2   = sqrt(del^2-Evh^2);
    n2      = n0*((a1/2*del+a0-a1*Evh)*d2_E2+a1/2*Evh^2*log((del+d2_E2)/Evh));
    fsmo    = 1/(1+x^(-1.3));
    n       = n1*fsmo + n2*(1-fsmo);
    
    %%%% 2nd subband
    Evh     = Eg;
    x       = exp((Evh-Ef)/vt);
    n0      = 8/3/pi/acc/Vp;
    n1      = n0*sqrt(pi*vt/2)*sqrt(Evh)/x;
    a0      = 1/(1+x);
    a1      = -x/vt/(1+x)^2;
    del     = Ef + vt*log(1+x);
    n2      = n0*((a1/2*del+a0-a1*Evh)*sqrt(del^2-Evh^2)+a1/2*Evh^2*log((del+sqrt(del^2-Evh^2))/Evh));
    fsmo    = 1/(1+x^(-1.3));
    n       = n + (n1*fsmo + n2*(1-fsmo));
end