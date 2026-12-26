% CNTMobility: compute the approximate CNT mobility 
%
% Input:
%   L:  gate length [m]
%   d:  CNT diameter [m]
%
% Output:
%   mu: CNT mobility [m^2/V/s]
%
% Comment:

function mu = CNTMobility(L,d)
    dnm = d*1e9;
    % for Lg=5-50nm
%     mu0 = 0.135;
%     lmu = 48.6e-9;
%     cmu = 1.13;
    % for Lg=50-100nm
    mu0 = 0.135;
    lmu = 66.2e-9;
    cmu = 1.5;
    
    mu  = mu0*L./(lmu+L).*(dnm.^cmu);