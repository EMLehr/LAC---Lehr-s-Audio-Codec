function [first,last,attack]=sbr_grid(split,F)
%SBR_GRID Eight-hop steady envelopes or two-hop transient envelopes.
assert(numel(split)==ceil(F/8),'pac:Format','Invalid SBR grid.');
first=[]; last=[]; attack=[];
for b=1:numel(split)
    step=8; if split(b), step=2; end
    starts=(b-1)*8+1:step:min(b*8,F);
    first=[first starts]; last=[last min(starts+step-1,min(b*8,F))]; %#ok<AGROW>
    attack=[attack repmat(logical(split(b)),size(starts))]; %#ok<AGROW>
end
end
