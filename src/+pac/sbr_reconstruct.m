function y=sbr_reconstruct(core,p)
%SBR_RECONSTRUCT Complex patching, inverse filtering, noise and missing tones.
L=numel(core); X=pac.sbr_analyze(core); F=size(X,2); Y=X;
Y(129:end,:)=0; [first,last,attack]=pac.sbr_grid(p.split,F);
N=512; H=128; pre=384; w=sin(pi*((0:N-1)'+.5)/N);
phase=zeros(8,1); previousGain=zeros(8,1);
for e=1:numel(first)
    t=first(e):last(e); start=(t-1)*H-pre;
    for g=1:8
        hi=128+(g-1)*16+(1:16); energyCode=p.energy(g,e);
        if energyCode==0, previousGain(g)=0; continue; end
        target=10^((-126+(energyCode-1)/2)/10);
        lo=17+16*p.patch(g,e)+(0:15); patch=X(lo,t);
        past=X(lo,max(1,t-1)); if t(1)==1, past(:,1)=0; end
        % Stable complex one-tap inverse filter removes excessive tonal colour.
        a=sum(patch.*conj(past),2)./max(sum(abs(past).^2,2),realmin);
        a=a.*min(1,.98./max(abs(a),realmin));
        patch=patch-(p.whitening(g,e)/3)*a.*past;
        shift=hi(1)-lo(1);
        patch=patch.*exp(2i*pi*shift*start/N);
        patchPower=mean(abs(patch(:)).^2);
        noise=deterministic_noise(hi,t);
        noise=noise/sqrt(mean(abs(noise(:)).^2));
        tonalShare=p.tone(g,e)/8; remainder=target*(1-tonalShare);
        wanted=remainder*(1-p.noise(g,e)/7);
        gain=min(8,sqrt(wanted/max(patchPower,realmin)));
        % Smooth steady patch gain, reset at attacks and silent envelopes.
        if ~attack(e) && previousGain(g)>0, gain=min(gain,.75*gain+.25*previousGain(g)); end
        previousGain(g)=gain; used=gain^2*patchPower;
        high=gain*patch+sqrt(max(0,remainder-used))*noise;
        if tonalShare>0
            code=p.frequency(g,e); frequency=(hi(1)-1)+floor(code/16)+(mod(code,16)-8)/16;
            phi=phase(g)+2*pi*frequency*H/N*(0:numel(t)-1);
            tone=cos(2*pi*frequency/N*(0:N-1)'+phi).*w;
            tone=fft(tone,[],1)/N; tone=tone(hi,:);
            phase(g)=mod(phi(end)+2*pi*frequency*H/N,2*pi);
            tonePower=mean(abs(tone(:)).^2);
            if tonePower>realmin, high=high+tone*sqrt(target*tonalShare/tonePower); end
        end
        power=mean(abs(high(:)).^2);
        if power>realmin, high=high*sqrt(target/power); end
        Y(hi,t)=high;
    end
end
y=pac.sbr_synthesize(Y,L);
assert(all(isfinite(y)),'pac:Format','Nonfinite SBR reconstruction.');
end
function z=deterministic_noise(bins,frames)
% Integer hashes below 2^53: reproducible, no dependence on global RNG.
seed=mod(double(bins(:))*104729+double(frames)*13007+1,2^32);
seed=mod(1664525*seed+1013904223,2^32);
angle=2*pi*seed/2^32;
seed=mod(1664525*seed+1013904223,2^32);
radius=sqrt(-2*log(max((seed+.5)/2^32,realmin)));
z=radius.*exp(1i*angle);
end
