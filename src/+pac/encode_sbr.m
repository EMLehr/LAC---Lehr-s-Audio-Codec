function stats=encode_sbr(inputPath,outputPath,cfg)
%ENCODE_SBR Version 6 wraps an ordinary LAC core plus expanded SBR side data.
[~,~,ext]=fileparts(outputPath); assert(strcmpi(ext,'.lac'),'pac:Output','Use .lac output.');
[x,fs]=pac.read_input(inputPath); L=numel(x); X=pac.sbr_analyze(x);
parameters=pac.sbr_parameters(X); [side,sideBits]=pac.sbr_pack(parameters);
X(129:end,:)=0; low=pac.sbr_synthesize(X,L);
coreScale=max(1,max(abs(low))/.98); x=low/coreScale;
assert(coreScale<=4,'pac:Input','SBR core scaling exceeds the format range.');
folder=tempname; mkdir(folder); cleanup=onCleanup(@() remove_workspace(folder));
input=fullfile(folder,'core.mat'); binary=fullfile(folder,'core.lac'); save(input,'x','fs');
coreCfg=cfg; coreCfg.features.bandwidthExtension=false; coreCfg.bwe.mode='legacy';
[mode,~]=pac.rate_settings(cfg); vbr=strcmp(mode,'vbr'); headerBytes=48;
storedRate=0; totalBytes=0;
if ~vbr
    storedRate=cfg.targetKbps*1000;
    totalBytes=floor(L/48000*storedRate/8);
    available=totalBytes-headerBytes-numel(side);
    assert(available>0,'pac:Budget','SBR headers exceed the budget. Use a longer input or higher rate.');
    % The existing core stores an integer bit/s rate. At most one rate step
    % remains as outer padding; every header, side bit and pad byte counts.
    coreRate=floor(available*8*48000/L);
    while floor(L/48000*coreRate/8)>available, coreRate=coreRate-1; end
    while coreRate/1000*1000~=coreRate, coreRate=coreRate-1; end
    assert(coreRate>0,'pac:Budget','No capacity remains for the SBR core.');
    coreCfg.targetKbps=coreRate/1000;
end
coreStats=encode_audio(input,binary,coreCfg); payload=pac.file_bytes(binary); payload=uint8(payload(:));
if vbr, totalBytes=headerBytes+numel(payload)+numel(side); end
padding=totalBytes-headerBytes-numel(payload)-numel(side);
assert(padding>=0 && numel(payload)<=2^32-1 && sideBits<=2^32-1,'pac:Budget','SBR payload exceeds file limits.');
fid=fopen(outputPath,'w','ieee-le'); assert(fid>=0,'pac:IO','Cannot open SBR output.'); guard=onCleanup(@() fclose(fid));
fwrite(fid,'LAC1','char'); fwrite(fid,6,'uint16'); fwrite(fid,vbr,'uint16');
fwrite(fid,48000,'uint32'); fwrite(fid,L,'uint64'); fwrite(fid,storedRate,'uint32');
fwrite(fid,numel(payload),'uint32'); fwrite(fid,sideBits,'uint32');
fwrite(fid,[512 128 128 8],'uint16'); fwrite(fid,coreScale,'double');
assert(ftell(fid)==48,'pac:Format','SBR header size mismatch.');
fwrite(fid,side,'uint8'); fwrite(fid,payload,'uint8'); fwrite(fid,zeros(padding,1,'uint8'),'uint8');
assert(ftell(fid)==totalBytes,'pac:IO','Incomplete SBR write.'); clear guard
stats=coreStats; stats.input=char(inputPath); stats.output=char(outputPath);
stats.model=pac.model_name(cfg); stats.config=cfg; stats.targetKbps=storedRate/1000;
stats.actualKbps=8*totalBytes/(L/fs)/1000; stats.totalBytes=totalBytes;
stats.compressionRatio=768/stats.actualKbps; stats.sizeReductionPercent=100*(1-totalBytes/(2*L));
stats.headerBytes=headerBytes+coreStats.headerBytes;
stats.frameSideBits=coreStats.frameSideBits+sideBits;
stats.paddingBits=coreStats.paddingBits+padding*8+numel(side)*8-sideBits;
stats.version=6; stats.flags=double(vbr); stats.sbrMode='expanded';
stats.sbrSideBits=sideBits; stats.sbrHeaderBytes=48; stats.coreBytes=numel(payload);
stats.coreVersion=coreStats.version; stats.coreScale=coreScale;
stats.sbrEnvelopes=size(parameters.energy,2); stats.sbrTransientBlocks=nnz(parameters.split);
stats.sbrHarmonicBands=nnz(parameters.tone); stats.coreActualKbps=coreStats.actualKbps;
stats.sbrTargetScope='VBR allowance applies to the low-band core; synthesized high-band error is not constrained by that target.';
assert(8*totalBytes==8*stats.headerBytes+stats.frameSideBits+stats.coefficientBits+ ...
    stats.framingBits+stats.paddingBits,'pac:Budget','SBR accounting mismatch.');
pac.write_json([char(outputPath) '.json'],stats);
save([char(outputPath) '.diagnostics.mat'],'parameters','coreStats');
fprintf('Encoded %s: %.3f kb/s, %d bytes (expanded SBR, %d side bits).\n', ...
    outputPath,stats.actualKbps,totalBytes,sideBits);
end
function remove_workspace(folder)
% Delete only the known files inside the directory created by this encoder.
for name={'core.mat','core.lac','core.lac.json','core.lac.diagnostics.mat'}
    path=fullfile(folder,name{1}); if isfile(path), delete(path); end
end
if isfolder(folder), rmdir(folder); end
end
