function p=sbr_parameters(X)
%SBR_PARAMETERS Adaptive envelopes, patch search, whitening, noise and tones.
F=size(X,2); power=abs(X).^2; slot=sum(power(129:256,:),1);
split=false(1,ceil(F/8));
for b=1:numel(split)
    ix=(b-1)*8+1:min(b*8,F); history=slot(max(1,ix(1)-1):ix(end));
    % Short envelopes on energy rises AND large falls to preserve silence.
    split(b)=max(history)>1e-9 && max(history)>16*max(min(history),1e-12);
end
[first,last]=pac.sbr_grid(split,F); E=numel(first);
p=struct('split',split,'energy',zeros(8,E),'patch',zeros(8,E), ...
    'whitening',zeros(8,E),'noise',zeros(8,E),'tone',zeros(8,E),'frequency',zeros(8,E));
for e=1:E
    t=first(e):last(e);
    for g=1:8
        hi=128+(g-1)*16+(1:16); spectrum=mean(power(hi,t),2); energy=mean(spectrum);
        if energy<10^(-126/10), continue; end
        p.energy(g,e)=max(1,min(255,round((10*log10(energy)+126)*2)+1));
        shape=sqrt(spectrum); targetFlat=flat(spectrum); best=-Inf;
        for candidate=0:6
            lo=17+candidate*16+(0:15); template=mean(power(lo,t),2);
            score=dot(sqrt(template),shape)/max(norm(sqrt(template))*norm(shape),realmin);
            if score>best
                best=score; p.patch(g,e)=candidate; sourceFlat=flat(template);
            end
        end
        p.whitening(g,e)=round(3*max(0,min(1,targetFlat-sourceFlat)));
        p.noise(g,e)=round(7*targetFlat);
        [peak,k]=max(spectrum); neighbors=max(1,k-1):min(16,k+1);
        concentration=sum(spectrum(neighbors))/max(sum(spectrum),realmin);
        if concentration>.65 && peak>8*max(median(spectrum),1e-15) && targetFlat<.35
            offset=0;
            if k>1 && k<16
                z=log(max(spectrum(k-1:k+1),realmin));
                denominator=z(1)-2*z(2)+z(3);
                if denominator<0, offset=.5*(z(1)-z(3))/denominator; end
            end
            p.frequency(g,e)=16*(k-1)+max(0,min(15,round(16*offset)+8));
            p.tone(g,e)=max(1,min(8,round(8*concentration)));
        end
    end
end
end
function f=flat(v)
if max(v)<1e-24, f=1; return; end
v=max(v,max(v)*1e-12); f=max(0,min(1,exp(mean(log(v)))/mean(v)));
end
