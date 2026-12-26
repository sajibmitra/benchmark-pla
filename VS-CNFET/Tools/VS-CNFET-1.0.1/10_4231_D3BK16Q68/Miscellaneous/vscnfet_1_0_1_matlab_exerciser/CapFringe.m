% CapFringe: CNT fringe capacitance 
% Input:
%   Lsd:    extension length/spacer width
%   tox:    gate oxide thickness
%   d:      CNT diameter
%   s:      pitch of CNTs
%   W:      device width
%   kspa:   dielectric constant of spacer
%   scmod:  screening mode:
%           0: no charge screening
%           1: with charge screening
% Output:
%   C:      single-sided fringe capacitance [F]
%   Cof_e:  fringe capacitance of edge CNTs
%   Cof_m:  fringe capacitance of middle CNTs
% Comment:
%   Ref: Eq. (17) in "Modeling and Analysis of Planar-Gate Electrostatic
%   Capacitance of 1-D FET With Multiple Cylindrical Conducting Channels"

function [C Cof_e Cof_m]=CapFringe(Lsd,tox,d,s,W,kspa,scmod)
    eps0    = 8.85e-12;
    tao1    = 2.5;
    tao2    = 2;
    sr      = 0.5;
    
    N   = round(W/s);   % number of CNTs
    h   = tox + d/2;
    A = sr*2*pi*kspa*eps0*Lsd;
    B = acosh(2*sqrt((h).^2+(0.28*Lsd).^2)./d);
    if N == 1 || scmod == 0
        C       = A./B*N;
        Cof_e   = C;
        Cof_m   = 0;
    elseif N == 2
        Cof_e   = A./(log(sqrt((2*h).^2+(0.56*Lsd).^2+s.^2)./s)+B);
        C       = 2*Cof_e;
        Cof_m   = 0;
    else
        eta1    = exp((sqrt(N.^2-2*N)+N-2)/tao1./N);
        alpha   = exp((N-3)/tao2./N);
        Cof_e   = A./(log(sqrt((2*h).^2+(0.56*Lsd).^2+s.^2)./s)+B);
        Cof_m   = 2*alpha./eta1.*Cof_e + (1-2*alpha./eta1).*A./B;
        C       = 2*Cof_e + (N-2).*Cof_m;
    end
end