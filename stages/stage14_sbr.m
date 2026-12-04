function stage14_sbr(action)
%STAGE14_SBR Matched-rate baseline / legacy BWE / expanded SBR development.
arguments
    action (1,:) char {mustBeMember(action,{'encode','decode','evaluate'})}
end
root=pac.project_root(); out=fullfile(root,'outputs','sbr_development');
if ~isfolder(out), mkdir(out); end
ids={'harpsichord','castanets'}; modes={'baseline','legacy','expanded'};
switch action
    case 'encode'
        for s=1:numel(ids)
            for rate=[64 96 128]
                for m=1:3
                    cfg=codec_config(); cfg.targetKbps=rate;
                    if m>1, cfg.features.bandwidthExtension=true; cfg.bwe.mode=modes{m}; end
                    name=sprintf('%s_%s_%dk.lac',ids{s},modes{m},rate);
                    encode_audio(fullfile(root,'outputs','prepared',[ids{s} '.mat']),fullfile(out,name),cfg);
                end
            end
        end
    case 'decode'
        files=dir(fullfile(out,'*.lac')); assert(numel(files)==18);
        for k=1:numel(files)
            path=fullfile(out,files(k).name); [y,info]=decode_audio(path,[path(1:end-4) '_decoded.wav']);
            assert(numel(y)==480000 && info.sampleRate==48000);
        end
        pac.write_json(fullfile(out,'fresh_decode.json'),struct('files',18,'samplesPerFile',480000,'freshProcess',true));
        fprintf('PASS: 18 standalone SBR development decodes.\n');
    case 'evaluate'
        rows=struct([]); count=0;
        for s=1:numel(ids)
            data=load(fullfile(root,'outputs','prepared',[ids{s} '.mat']),'x'); x=data.x;
            [pre,~,~]=pac.onset_windows(x,48000);
            for rate=[64 96 128]
                for m=1:3
                    name=sprintf('%s_%s_%dk',ids{s},modes{m},rate);
                    [y,fs]=audioread(fullfile(out,[name '_decoded.wav'])); assert(fs==48000 && numel(y)==numel(x));
                    st=jsondecode(fileread(fullfile(out,[name '.lac.json']))); err=x-y;
                    sideBits=0; if isfield(st,'sbrSideBits'), sideBits=st.sbrSideBits; end
                    count=count+1;
                    row=struct('source',ids{s},'mode',modes{m},'targetKbps',rate, ...
                        'actualKbps',st.actualKbps,'bytes',st.totalBytes,'snrDB',10*log10(sum(x.^2)/max(sum(err.^2),realmin)), ...
                        'rmse',sqrt(mean(err.^2)),'preOnsetMSE',mean(err(pre).^2), ...
                        'expandedSideKbps',sideBits/10000,'overFullScaleSamples',nnz(abs(y)>1), ...
                        'listening','Not assessed');
                    if count==1, rows=row; else, rows(count)=row; end
                end
            end
        end
        results=struct2table(rows); writetable(results,fullfile(out,'measurements.csv'));
        pac.write_json(fullfile(out,'measurements.json'),rows); disp(results);
end
end
