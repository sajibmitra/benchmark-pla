% RcCNT: CNT/Metal contact resistance
%
% Input:
%   d:      CNT diameter [m]
%   Lc:     contact length [m]
%   rcmod:  0 - Rc = Rq/2
%           1 - diameter dependent
%           2 - diameter independent
%
% Output:
%   Rc:     single-sided CNT/Metal contact resistance [Ohm]
%   Lt:     transfer length [m]
% 
% Comment:
%   The model is based on the transmission line model in Ref. 1. The
%   diameter dependence is calibrated to experimental data from Ref. 2.
%   Ref. 1: Chen, "The Role of Metal-Nanotube Contact in the Performance of
%   Carbon Nanotube Field-Effect Transistors," Nano Lett., 2005
%   Ref. 2: Solomon, "Contact Resistance to a One-Dimensional
%   Quasi-Ballistic Nanotube/Wire," EDL, 2011

function [Rc,Lt] = RcCNT(Lc,d,rcmod)
    % physical constants
    h       = 6.626e-34;
    q       = 1.6e-19;
    Rq      = h/(4*q^2);
    if rcmod == 0
        Rc  = Rq/2;
        Lt  = 0;
    else
        mfp     = 380e-9;
        if rcmod == 2
            gc      = 2e3;
        else
%             gco     = 230;  % d = 1.3 nm as reference
            gco     = 490;  % d = 1.2 nm as reference
            E00     = 0.032;
            phims   = 0.4;
            acc     = 0.142e-9;
            Vp      = 3;
            Eg      = 2*Vp*acc./d;
            phib    = Eg/2-phims;
            gc      = gco*exp(-phib/E00);
        end
        alpha   = 1./mfp;
        beta    = 0.5*gc*Rq;
        gamma   = sqrt(2.*alpha.*beta+beta.^2);
        Rc      = gamma*Rq/2./beta.*coth(gamma.*Lc);
        Lt      = 1./gamma;
    end
end