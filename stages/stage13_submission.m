function stage13_submission(action)
%STAGE13_SUBMISSION Frozen baseline/all-PAM comparison including final speech.
% Run encode, decode, evaluate in separate MATLAB processes (lac_setup first).
arguments
    action (1,:) char {mustBeMember(action,{'encode','decode','evaluate'})}
end
root=pac.project_root(); out=fullfile(root,'outputs','submission_all_pam_work');
if ~isfolder(out), mkdir(out); end
ids={'harpsichord','castanets','speech'}; modes={'baseline','tonal_temporal_spreading_mapping'};
switch action
    case 'encode'
        plan=struct('improvement','All four PAM improvements together', ...
            'hypothesis','The combined PAM changes allocation and may reduce perceptually relevant errors at matched actual bitrate.', ...
            'selection','All four PAM options requested by user; existing defaults retained without speech-based tuning', ...
            'combinedSettingsUnchangedFromDevelopment',true,'createdUTC',char(datetime('now','TimeZone','UTC')), ...
            'baseline',codec_config(),'improved',improved_config(96), ...
            'ratesKbps',[64 96 128],'sources',{ids},'heldOut','speech');
        pac.write_json(fullfile(out,'frozen_plan.json'),plan);
        regressions=struct([]); n=0;
        for k=1:numel(ids)
            input=fullfile(root,'outputs','prepared',[ids{k} '.mat']);
            [x,fs]=pac.read_input(input); assert(fs==48000 && numel(x)==480000);
            for rate=[64 96 128]
                for m=1:2
                    cfg=codec_config(); cfg.targetKbps=rate;
                    if m==2, cfg=improved_config(rate); end
                    name=sprintf('%s_%s_%dk.lac',ids{k},modes{m},rate);
                    path=fullfile(out,name); encode_audio(input,path,cfg);
                    if k<3
                        previous=fullfile(root,'outputs','pam_options',name);
                        if isfile(previous)
                            assert(isequal(pac.file_bytes(path),pac.file_bytes(previous)), ...
                                'pac:Regression','Frozen development bytes changed: %s',name);
                            n=n+1; regressions(n).file=name; regressions(n).identical=true;
                        end
                    end
                end
            end
        end
        pac.write_json(fullfile(out,'development_regression.json'),regressions);
    case 'decode'
        % This branch has no access to source samples, diagnostics or encoder config.
        files=dir(fullfile(out,'*.lac')); assert(numel(files)==18);
        rows=struct([]);
        for k=1:numel(files)
            path=fullfile(out,files(k).name);
            [y,info]=decode_audio(path,[path(1:end-4) '_decoded.wav']);
            assert(numel(y)==480000 && info.sampleRate==48000);
            info.file=files(k).name; info.freshProcess=true;
            if k==1, rows=info; else, rows(k)=info; end
        end
        pac.write_json(fullfile(out,'decode_verification.json'),rows);
        fprintf('PASS: 18 standalone decodes; every file restores 480000 samples.\n');
    case 'evaluate'
        results=pac.evaluate_conditions(root,out,ids,modes);
        rows=table2struct(results);
        for k=1:numel(rows)
            name=sprintf('%s_%s_%dk.lac',rows(k).source,rows(k).model,rows(k).targetKbps);
            st=jsondecode(fileread(fullfile(out,[name '.json']))); d=dir(fullfile(out,name));
            assert(d.bytes==st.totalBytes && 8*d.bytes/10/1000==st.actualKbps);
            assert(8*d.bytes==8*st.headerBytes+st.frameSideBits+st.coefficientBits+st.paddingBits+st.framingBits);
            rows(k).headerBits=8*st.headerBytes; rows(k).sideBits=st.frameSideBits;
            rows(k).coefficientBits=st.coefficientBits; rows(k).framingBits=st.framingBits;
            rows(k).sizeReductionPercent=st.sizeReductionPercent;
            rows(k).sampleCount=st.sampleCount; rows(k).bandsOverThreshold=st.bandsOverThreshold;
            rows(k).encodedFile=['encoded/' name];
            rows(k).decodedFile=['decoded/' name(1:end-4) '_decoded.wav'];
        end
        pac.write_json(fullfile(out,'measurements.json'),rows);
        writetable(struct2table(rows),fullfile(out,'measurements.csv'));
        plot_example(root,out);
end
end

function cfg=improved_config(rate)
cfg=pac.pam_config(15,rate);
end

function plot_example(root,out)
data=load(fullfile(root,'outputs','prepared','castanets.mat'),'x');
bands=pac.bands(); X=pac.analyze(data.x); frame=406;
[a0,T0]=pac.pam(X,codec_config(),bands);
[a1,T1,details]=pac.pam(X,improved_config(96),bands);
d0=load(fullfile(out,'castanets_baseline_96k.lac.diagnostics.mat'),'widths');
d1=load(fullfile(out,'castanets_tonal_temporal_spreading_mapping_96k.lac.diagnostics.mat'),'widths');
time=((frame-1)*1024-.5)/48000;
fig=figure('Visible','off','Color','w','Theme','light','Position',[100 100 1100 780]);
guard=onCleanup(@() close(fig)); tiledlayout(2,1,'TileSpacing','loose');
nexttile;
semilogx(bands.frequency,10*log10(max(X(:,frame).^2/1024,1e-16)),'Color',[.45 .5 .6]); hold on
semilogx(bands.frequency,10*log10(T0(:,frame)/1024),'LineWidth',1.5);
semilogx(bands.frequency,10*log10(T1(:,frame)/1024),'LineWidth',1.5);
grid on; xlim([20 24000]); ylim([-130 0]);
xlabel('Frequency (Hz)'); ylabel('Bin power (dB re mean-square 1)');
title(sprintf('Castanets frame %d, center %.5f s',frame,time));
subtitle('X^2 / 1024 and T / 1024; not PSD; unity mean-square assumed 96 dB SPL');
legend('Input MDCT spectrum','Baseline global threshold','All-PAM global threshold','Location','southwest');
nexttile; bar([d0.widths(:,frame) d1.widths(:,frame)]); grid on
xlabel('Auditory band (ascending frequency)'); ylabel('Bits per coefficient');
title('Actual allocation at 96 kb/s; unchanged quantizer and file budget'); legend('Baseline','All PAM');
exportgraphics(fig,fullfile(out,'masking_comparison.png'),'Resolution',180);
exportgraphics(fig,fullfile(out,'masking_comparison.pdf'),'ContentType','vector');
record=struct('source','castanets','frame',frame,'centerTimeSeconds',time, ...
    'selection','Frame 406 retained from development example; no selection using speech', ...
    'frequencyHz',bands.frequency,'spectrumPower',X(:,frame).^2/1024, ...
    'baselineThresholdPower',T0(:,frame)/1024,'improvedThresholdPower',T1(:,frame)/1024, ...
    'baselineAllowance',a0(:,frame),'improvedAllowance',a1(:,frame), ...
    'baselineWidths',d0.widths(:,frame),'improvedWidths',d1.widths(:,frame), ...
    'postRaisedBands',nnz(details.temporal.postRaised(:,frame)), ...
    'preEchoLimitedBands',nnz(details.temporal.preEchoLimited(:,frame)));
pac.write_json(fullfile(out,'masking_frame.json'),record);
end
