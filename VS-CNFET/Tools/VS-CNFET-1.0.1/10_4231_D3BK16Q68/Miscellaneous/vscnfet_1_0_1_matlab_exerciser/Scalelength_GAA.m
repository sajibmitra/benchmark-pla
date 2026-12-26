% Scalelength_GAA: scale length in a GAA cylindrical structure
%
% Input:
%   kch:    dielectric constant of CNT
%   kox:    dielectric constant of gate oxide
%   d:      CNT diameter [m]
%   tox:    gate oxide thickness [m]
%
% Output:
%   lambda: scale length [m]

function lambda = Scalelength_GAA(kch,kox,d,tox)
    z0      = 2.4048;
    delta   = d*z0/(d+2*tox);
    b       = 0.4084*(delta/2-delta^3/16)/(2/pi/delta);
%     b = 0.4084*(delta/2-delta^3/16+delta^5/384)/(2/pi/delta);
    lambda  = (d/2+tox)/z0*(1+b*(kch/kox-1));
    