clear
close all


%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
%%%%%% single-tube device
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

% length='9nm';
% length='100nm';
length='3um';

% read transfer

data=dlmread(['transfer_single_tube_',length,'.elpa'],'', 2, 0);
names={'Vds','Vgs','Id'};

figure()
plot(data(:,strcmp(names,'Vgs')),data(:,strcmp(names,'Id')),'+')


% read output

data=dlmread(['output_single_tube_',length,'.elpa'],'', 2, 0);
names={'Vgs','Vds','Id'};

figure()
plot(data(:,strcmp(names,'Vds')),data(:,strcmp(names,'Id')),'+')




%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
%%%%%% multi-tube device
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%


% read transfer

data=dlmread(['transfer_multi_tube_RF_pulsed.elpa'],'', 2, 0);
names={'vd','vg','fre','reY11','imY11','reY12','imY12','reY21','imY21','reY22','imY22','id','vd_act','vg_act'};

data=data(data(:,strcmp(names,'fre'))==1.1e9,:);

figure()
plot(data(:,strcmp(names,'vg')),data(:,strcmp(names,'reY21')),'+')

figure()
plot(data(:,strcmp(names,'vg')),data(:,strcmp(names,'imY11')),'+')


% read output

data=dlmread(['output_multi_tube_RF_pulsed.elpa'],'', 2, 0);
names={'vd','vg','fre','reY11','imY11','reY12','imY12','reY21','imY21','reY22','imY22','id','vd_act','vg_act'};

data=data(data(:,strcmp(names,'fre'))==1.1e9,:);

figure()
plot(data(:,strcmp(names,'vd')),data(:,strcmp(names,'reY22')),'+')


