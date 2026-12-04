function [y,info]=decode_sbr(inputPath,outputWav)
%DECODE_SBR Standalone version-6 decoding; no PAM, original or sidecar.
fid=fopen(inputPath,'r','ieee-le'); assert(fid>=0,'pac:IO','Cannot open SBR file.'); guard=onCleanup(@() fclose(fid));
fseek(fid,0,'eof'); fileBytes=ftell(fid); fseek(fid,0,'bof');
assert(fileBytes>=48 && strcmp(char(read(4,'uint8')'),'LAC1') && read(1,'uint16')==6,'pac:Format','Invalid SBR file.');
flags=read(1,'uint16'); fs=read(1,'uint32'); L=read(1,'uint64'); rate=read(1,'uint32');
coreBytes=read(1,'uint32'); sideBits=read(1,'uint32'); dimensions=read(4,'uint16'); scale=read(1,'double');
vbr=flags==1; F=ceil((L+384)/128); blocks=ceil(F/8); sideBytes=ceil(sideBits/8);
assert(flags<=1 && fs==48000 && L>=1 && L<=flintmax && isequal(dimensions',[512 128 128 8]) && ...
    isfinite(scale) && scale>=1 && scale<=4 && coreBytes>=36 && ...
    sideBits>=41*blocks && sideBits<=929*blocks && ...
    48+sideBytes+coreBytes<=fileBytes,'pac:Format','Invalid SBR header or lengths.');
minimum=48+sideBytes+coreBytes;
if vbr
    assert(rate==0 && fileBytes==minimum,'pac:Format','Invalid SBR VBR size.');
else
    assert(rate>0 && fileBytes==floor(L/48000*rate/8) && ...
        fileBytes-minimum<=ceil(L/48000/8)+1,'pac:Format','Invalid SBR fixed-rate size or padding.');
end
side=uint8(read(sideBytes,'uint8')); p=pac.sbr_unpack(side,sideBits,F);
payload=uint8(read(coreBytes,'uint8'));
assert(strcmp(char(payload(1:4)'),'LAC1') && payload(5)>=1 && payload(5)<=5 && payload(6)==0 && ...
    bitand(payload(7),2)==0,'pac:Format','Invalid or nested SBR core.');
assert(~any(read(fileBytes-minimum,'uint8')),'pac:Format','Nonzero SBR padding.'); clear guard
% Store only the contained binary temporarily; no original/encoder state.
path=[tempname '.lac']; cleanup=onCleanup(@() remove_file(path));
fid=fopen(path,'w'); assert(fid>=0,'pac:IO','Cannot create decoder scratch file.');
guard=onCleanup(@() fclose(fid)); assert(fwrite(fid,payload,'uint8')==coreBytes,'pac:IO','Incomplete core write.'); clear guard
[core,coreInfo]=decode_audio(path);
assert(coreInfo.sampleRate==fs && coreInfo.sampleCount==L && ...
    strcmp(coreInfo.rateMode,'vbr')==vbr,'pac:Format','SBR core/header mismatch.');
y=pac.sbr_reconstruct(core*scale,p);
info=coreInfo; info.version=6; info.flags=flags; info.totalBytes=fileBytes;
info.targetKbps=rate/1000; info.actualKbps=fileBytes*8/(L/fs)/1000;
info.headerBytes=48+coreInfo.headerBytes;
info.paddingBits=coreInfo.paddingBits+fileBytes*8-minimum*8+sideBytes*8-sideBits;
info.peak=max(abs(y)); info.sizeReductionPercent=100*(1-fileBytes/(2*L));
info.sbrMode='expanded'; info.sbrSideBits=sideBits; info.coreBytes=coreBytes;
info.coreVersion=coreInfo.version; info.sbrEnvelopes=size(p.energy,2);
info.sbrTransientBlocks=nnz(p.split); info.sbrHarmonicBands=nnz(p.tone);
if nargin>=2 && strlength(string(outputWav))>0
    [~,~,ext]=fileparts(outputWav); assert(strcmpi(ext,'.wav'),'pac:Output','Use .wav output.');
    pac.write_wav(outputWav,y,fs);
end
    function values=read(count,type)
        [values,n]=fread(fid,count,[type '=>double']);
        assert(n==count,'pac:Format','Truncated SBR file.');
    end
end
function remove_file(path)
if isfile(path), delete(path); end
end
