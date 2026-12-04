function y=sbr_synthesize(X,L)
%SBR_SYNTHESIZE Weighted overlap-add restores boundaries and original length.
N=512; H=128; pre=N-H; F=size(X,2);
assert(size(X,1)==257 && F==ceil((L+pre)/H),'pac:Format','Invalid SBR subband dimensions.');
w=sin(pi*((0:N-1)'+.5)/N);
blocks=real(ifft([X;conj(X(end-1:-1:2,:))],[],1))*N;
y=zeros((F-1)*H+N,1); norm=y;
for f=1:F
    ix=(f-1)*H+(1:N); y(ix)=y(ix)+blocks(:,f).*w; norm(ix)=norm(ix)+w.^2;
end
ix=pre+(1:L); y=y(ix)./norm(ix);
end
