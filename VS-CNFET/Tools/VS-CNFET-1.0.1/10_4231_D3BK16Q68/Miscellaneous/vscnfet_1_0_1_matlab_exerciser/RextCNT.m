% RcCNT: resistance in the source/drain extension
%
% Input:
%   Lsd:    S/D extension length [m]
%   nsd:    doping density [1/m]
%   d:      CNT diameter [m]
%
% Output:
%   R:      single-sided resistance [Ohm]
% 
% Comment:
%   This is an empirical function fitted to low-bias Landauer formula

function R = RextCNT(Lsd,nsd,d)    
    Rsd0    = 35;
    npow    = 2.1;
    dpow    = 2;
    R       = Rsd0*(Lsd*1e9)/(nsd/1e9)^npow/(d*1e9)^dpow;
end