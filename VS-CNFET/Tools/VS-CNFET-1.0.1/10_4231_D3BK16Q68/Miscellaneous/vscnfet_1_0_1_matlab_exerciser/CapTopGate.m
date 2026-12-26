% CapTopGate: gate oxide capacitance of a top-gated struture
%
% Input:
%   s:      spacing of CNTs
%   d:      CNT diameter [m]
%   tox:    gate oxide thickness [m]
%   kox:    dielectric constant of gate oxide
%   W:      device width [m]
%   scmod:  charge screening effect switch: 0-off, 1-on
%
% Output:
%   Cgc:    gate oxide capacitance per longitudinal unit length [F/m]
%
% Comment:
%   Eq (13) in "Modeling and Analysis of Planar-Gate Electrostatic
%   Capacitance of 1-D FET With Multiple Cylindrical Conducting Channels"
%   Single diameter and uniform spacing.
%   substrate is assumed to be SiO2

function Cgc = CapTopGate( s,d,tox,kox,W,scmod )
    %% With screening effect
    N       = ceil(W/s);
    eps0    = 8.85e-12;
    ksub    = 3.9;
    r       = d/2;
    h       = tox + r;
    N1      = pi*eps0*kox;
    C1      = (kox-ksub)/(kox+ksub); % denoted lambda1 in the paper
    Cgc_S   = 2*N1./(acosh((tox+r)./r)+C1.*log((h+2*r)/3./r)); % Cgs_inf
    if scmod == 0
        Cgc     = Cgc_S*N;
    else
        if N==1
            Cgc     = Cgc_S;
        else
            D1      = log((s.^2+2*(h-r).*(h+sqrt(h.^2-r.^2)))./(s.^2+2*(h-r).*(h-sqrt(h.^2-r.^2)))); % component of Cgc_sr
            D2      = C1.*log(((h+2*r).^2+s.^2)./(9*r.^2+s.^2)).*tanh((h+r)./(s-2*r)); % component of Cgc_sr
            Cgc_sr  = 4*N1./(D1+D2);
            Cgc_E   = Cgc_S.*Cgc_sr./(Cgc_S+Cgc_sr);
            Cgc_M   = 2*Cgc_E-Cgc_S;
            Cgc     = 2*Cgc_E + (N-2).*Cgc_M;
        end
    end
end