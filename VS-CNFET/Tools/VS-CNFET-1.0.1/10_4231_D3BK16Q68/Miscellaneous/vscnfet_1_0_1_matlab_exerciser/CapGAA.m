% CapGAA: Capacitance of a gate-all-around cylindrical structure
%
% Input:
%   tox:    gate oxide thickness
%   d:      CNT diameter
%   eox:    dielectric constact of gate oxide
%
% Output:
%   C:      gate oxide capacitance [F/m]
%
% Comment:

function C = CapGAA(d,tox,eox)
    C = 2*pi*8.85e-12*eox/log((2*tox+d)/d);
end