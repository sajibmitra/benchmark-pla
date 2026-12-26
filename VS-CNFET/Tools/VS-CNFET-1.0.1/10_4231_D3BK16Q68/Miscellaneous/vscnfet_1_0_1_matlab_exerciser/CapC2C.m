% CapC2C: single-sided parasitic capacitance between gate to contact
% Input:
%   Lsd:    extension length/spacer width
%   Lg:     gate length
%   Hg:     gate height
%   W:      device width
%   kspa:   dielectric constant of spacer
% Output:
%   C:      single-sided gate-to-contact parasitic capacitance [F]
% Comment:
%   Ref: Eq. (19) in "Modeling and Analysis of Planar-Gate Electrostatic
%   Capacitance of 1-D FET With Multiple Cylindrical Conducting Channels"

function C = CapC2C(Lsd,Lg,Hg,W,kspa)
    eps0    = 8.85e-12;
    alpha   = 1; % 0.7 for Hg = Hc; assume 1 for Hc >> Hg
    tao     = exp(2-2*sqrt(1+2*(Hg+Lg)./Lsd));
    C       = kspa*eps0*Hg./Lsd + alpha*pi*kspa*eps0./log(2*pi*(Lsd+Lg)./(2*Lg+tao.*Hg));
    C       = C*W;
end