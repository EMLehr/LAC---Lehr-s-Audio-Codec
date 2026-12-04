function report=stage14_verify_sbr()
%STAGE14_VERIFY_SBR Filterbank, syntax, old bytes, and cross-tool checks.
root=pac.project_root(); out=fullfile(root,'outputs','sbr_validation');
if ~isfolder(out), mkdir(out); end
stream=RandStream('mt19937ar','Seed',1401); maximum=0; cases=0;
for L=[1 2 127 128 129 511 512 513 1023 4097 48000]
    signals={zeros(L,1),.1*randn(stream,L,1),.2*sin(2*pi*.17*(0:L-1)'), ...
        [1;zeros(L-1,1)],[zeros(L-1,1);1]};
    for k=1:numel(signals)
        x=signals{k}; X=pac.sbr_analyze(x); y=pac.sbr_synthesize(X,L);
        error=max(abs(y-x)); assert(error<1e-12 && numel(y)==L);
        maximum=max(maximum,error); cases=cases+1;
        p=pac.sbr_parameters(X); [bytes,bits]=pac.sbr_pack(p);
        q=pac.sbr_unpack(bytes,bits,size(X,2)); assert(isequal(p,q));
    end
end
% Explicit bounds and exact recovery, including the longest tone fields.
F=35; p.split=true(1,ceil(F/8)); [first,~]=pac.sbr_grid(p.split,F); E=numel(first);
p.energy=repmat([0 1 255 248],8,ceil(E/4)); p.energy=p.energy(:,1:E);
for name={'patch','whitening','noise','tone','frequency'}, p.(name{1})=zeros(8,E); end
active=p.energy>0; p.patch(active)=6; p.whitening(active)=3;
p.noise(active)=7; p.tone(active)=8; p.frequency(active)=255;
[bytes,bits]=pac.sbr_pack(p); assert(isequal(p,pac.sbr_unpack(bytes,bits,F)));
expect_error(@() pac.sbr_unpack(bytes(1:end-1),bits,F));
expect_error(@() pac.sbr_unpack(bytes,bits-1,F));
% A pure high-frequency tone must reconstruct even with no useful low patch.
L=8193; fs=48000; n=(0:L-1)'; x=.1*cos(2*pi*15000*n/fs); X=pac.sbr_analyze(x);
p=pac.sbr_parameters(X); y=pac.sbr_reconstruct(zeros(L,1),p);
assert(mean(y.^2)>.001 && mean(y.^2)<.02 && all(isfinite(y)));
% All five experiment combinations, both rates; rotate PAM/old coding tools.
x=.13*sin(2*pi*700*n/fs)+.04*randn(stream,L,1);
x(1:2048)=x(1:2048)*.01;
x(3000:3200)=x(3000:3200)+.35*sin(2*pi*15000*(0:200)'/fs);
input=fullfile(out,'mixed.mat'); save(input,'x','fs'); count=0;
names={'zeroRun','fileHuffman','smartQuantizer','perceptualEntropy','variableWindows'};
records=struct('file',{},'samples',{},'bytes',{});
for mask=0:31
    for variable=[false true]
        cfg=pac.pam_config(mod(mask,16),96); cfg.features.bandwidthExtension=true; cfg.bwe.mode='expanded';
        cfg.features.huffman=logical(mod(mask,2));
        for k=1:5, cfg.experiments.(names{k})=logical(bitget(mask,k)); end
        if mod(mask,2), cfg.experiments.huffmanScope='window'; end
        cfg.allocation.enabled=mod(mask,3)==0;
        cfg.reservoir.enabled=~variable && mod(mask,4)==0;
        if variable, cfg.rateMode='vbr'; end
        name=sprintf('combination_%02d_%d.lac',mask,variable); path=fullfile(out,name);
        st=encode_audio(input,path,cfg); before=rng; [y,info]=decode_audio(path);
        assert(isequal(before,rng) && numel(y)==L && all(isfinite(y)) && info.version==6);
        assert(st.totalBytes==info.totalBytes && st.paddingBits==info.paddingBits);
        if cfg.experiments.variableWindows, assert(info.shortFrames>0); end
        if ~variable, assert(st.totalBytes==floor(L/fs*96000/8)); end
        assert(isequal(y,decode_audio(path)));
        count=count+1; records(count)=struct('file',name,'samples',L,'bytes',st.totalBytes);
    end
end
% Silence, arbitrary tails, tiny-budget rejection and high-band-only audio.
for kind=1:3
    L=4801; n=(0:L-1)'; x=zeros(L,1);
    if kind==2, x=.15*sin(2*pi*17030*n/fs); end
    if kind==3, x([1 end])=.75; end
    save(input,'x','fs'); cfg=codec_config(); cfg.features.bandwidthExtension=true; cfg.bwe.mode='expanded';
    path=fullfile(out,sprintf('edge_%d.lac',kind)); encode_audio(input,path,cfg);
    y=decode_audio(path); assert(numel(y)==L && all(isfinite(y)));
    if kind==1, assert(all(y==0)); end
end
x=0; save(input,'x','fs'); expect_error(@() encode_audio(input,fullfile(out,'too_short.lac'),cfg));
% Corrupt headers and payloads must fail before accepting an ambiguous file.
valid=pac.file_bytes(fullfile(out,'edge_2.lac')); invalid=fullfile(out,'invalid.lac');
mutations={valid(1:end-1),[valid;uint8(0)],setbyte(valid,7,2),setbyte(valid,34,0), ...
    setbyte(valid,48,127),setbyte(valid,25,255),setbyte(valid,29,0)};
for k=1:numel(mutations)
    fid=fopen(invalid,'w'); fwrite(fid,mutations{k},'uint8'); fclose(fid);
    expect_error(@() decode_audio(invalid));
end
% Existing required baseline and combined PAM bytes must be unchanged.
regressions=0;
for source={'harpsichord','castanets'}
    input=fullfile(root,'outputs','prepared',[source{1} '.mat']);
    if ~isfile(input), continue; end
    for mask=[0 15]
        cfg=pac.pam_config(mask,96); name=sprintf('%s_%s_96k.lac',source{1},pac.model_name(cfg));
        reference=fullfile(root,'outputs','submission_all_pam_work',name);
        if isfile(reference)
            path=fullfile(out,['regression_' name]); encode_audio(input,path,cfg);
            assert(isequal(pac.file_bytes(path),pac.file_bytes(reference))); regressions=regressions+1;
        end
    end
end
report=struct('filterbankCases',cases,'maximumUnquantizedError',maximum, ...
    'sideDataRoundTrips',cases+1,'toolCombinations',count,'boundaryCases',3, ...
    'malformedCases',numel(mutations)+2,'requiredByteRegressions',regressions, ...
    'rngIndependent',true,'highOnlyTone',true,'records',records);
pac.write_json(fullfile(out,'verification.json'),report);
fprintf('PASS: expanded SBR; %d filterbank cases, %d tool combinations, %d byte regressions.\n',cases,count,regressions);
end
function expect_error(f)
failed=false;
try
    f();
catch
    failed=true;
end
assert(failed,'pac:Test','Malformed/unsupported input was accepted.');
end
function bytes=setbyte(bytes,index,value)
bytes(index)=uint8(value);
end
