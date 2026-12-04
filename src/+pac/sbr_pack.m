function [bytes,used]=sbr_pack(p)
%SBR_PACK Custom MSB-first side data; small envelope changes use five bits.
bits=false(numel(p.split)+40*numel(p.energy),1); cursor=1;
put(p.split,1); previous=zeros(8,1);
for e=1:size(p.energy,2)
    for g=1:8
        value=p.energy(g,e); delta=value-previous(g);
        small=abs(delta)<=7; put(~small,1);
        if small, put(delta+7,4); else, put(value,8); end
        previous(g)=value;
        if value==0, continue; end
        put(p.patch(g,e),3); put(p.whitening(g,e),2); put(p.noise(g,e),3);
        put(p.tone(g,e)>0,1);
        if p.tone(g,e)>0, put(p.frequency(g,e),8); put(p.tone(g,e)-1,3); end
    end
end
used=cursor-1; bits=bits(1:8*ceil(used/8));
bytes=uint8(double(reshape(bits,8,[])')*(2.^(7:-1:0))');
    function put(values,n)
        values=uint32(values(:)); block=false(n,numel(values));
        for j=1:n, block(j,:)=bitget(values,n-j+1)'; end
        bits(cursor:cursor+numel(block)-1)=block(:); cursor=cursor+numel(block);
    end
end
