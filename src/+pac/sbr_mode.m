function mode=sbr_mode(cfg)
%SBR_MODE Legacy saved configurations retain their original BWE behavior.
mode='legacy';
if isfield(cfg,'bwe'), mode=cfg.bwe.mode; end
assert((ischar(mode) && isrow(mode)) || (isstring(mode) && isscalar(mode)), ...
    'pac:Config','BWE mode must be legacy or expanded.');
mode=char(mode);
assert(ismember(mode,{'legacy','expanded'}),'pac:Config','BWE mode must be legacy or expanded.');
end
