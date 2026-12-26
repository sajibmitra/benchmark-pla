File: exp_data_ibm.xlsx

The experimental Id-Vds data sets for carbon nanotube FETs are provided from IBM with three different channel lengths: 15 nm, 300 nm, and 3um.

Reference: A. D. Franklin and Z. Chen, “Length Scaling of Carbon Nanotube Transistors,” Nature Nanotechnol., vol. 6, pp. 858-863, Dec. 2010.

******************************************************************

File: Fit_IdVd_IBM_15nm.m, Fit_IdVd_IBM_300nm.m, Fit_IdVd_IBM_3unm.m

The Matlab scripts to extract the virtual source velocity are provided. The fitting results to the data will be plotted out as the scripts are executed in Matlab. The drain current of CNFETs is calculated by the function "VSCurrent.m", in which the virtual source current model is implemented.

******************************************************************

File: idvd_ibm_15nm.mat, idvd_ibm_300nm.mat, idvd_ibm_3um.m

The experimental Id-Vds data sets in the ".mat" format (a format in which the data can be directly read from Matlab scripts)

******************************************************************

File: VSCurrent.m

Where the virtual source current model is implemented.

Reference: A. Khakifirooz, O. M. Nayfeh and D. Antoniadis, “A Simple Semi-empirical Short-Channel MOSFET Current–Voltage Model Continuous Across All Regions of Operation and Employing Only Physical Parameters,” IEEE Trans. Electron Devices, vol. 56, no. 8, p. 1674–1680, Aug. 2009. 