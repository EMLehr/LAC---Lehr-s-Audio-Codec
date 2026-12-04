function p=sbr_unpack(bytes,used,F)
%SBR_UNPACK Validates all side fields, lengths, reserved codes and padding.
assert(used>=ceil(F/8) && numel(bytes)==ceil(used/8),'pac:Format','Invalid SBR side length.');
bits=false(8,numel(bytes));
for j=1:8, bits(j,:)=bitget(bytes,9-j); end
bits=bits(:); cursor=1; split=logical(get(ceil(F/8),1))';
[first,~]=pac.sbr_grid(split,F); E=numel(first);
p=struct('split',split,'energy',zeros(8,E),'patch',zeros(8,E), ...
    'whitening',zeros(8,E),'noise',zeros(8,E),'tone',zeros(8,E),'frequency',zeros(8,E));
previous=zeros(8,1);
for e=1:E
    for g=1:8
        absolute=get(1,1);
        if absolute
            value=get(1,8);
        else
            delta=get(1,4); assert(delta<15,'pac:Format','Reserved SBR envelope delta.');
            value=previous(g)+delta-7;
        end
        assert(value>=0 && value<=255,'pac:Format','Invalid SBR envelope.');
        p.energy(g,e)=value; previous(g)=value;
        if value==0, continue; end
        p.patch(g,e)=get(1,3); assert(p.patch(g,e)<=6,'pac:Format','Invalid SBR patch.');
        p.whitening(g,e)=get(1,2); p.noise(g,e)=get(1,3);
        if get(1,1), p.frequency(g,e)=get(1,8); p.tone(g,e)=get(1,3)+1; end
    end
end
assert(cursor==used+1 && ~any(bits(cursor:end)),'pac:Format','Trailing SBR data or nonzero padding.');
    function values=get(count,n)
        stop=cursor+count*n-1;
        assert(stop<=used,'pac:Format','Truncated SBR side data.');
        block=reshape(bits(cursor:stop),n,[])';
        values=double(block)*(2.^(n-1:-1:0))'; cursor=stop+1;
    end
end
