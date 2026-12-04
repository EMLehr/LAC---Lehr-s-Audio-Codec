function X=sbr_analyze(x)
%SBR_ANALYZE Oversampled complex subbands; custom WOLA, not ISO QMF.
% 512 samples, 128 hop, sine window; FFT amplitudes normalized by 512.
x=x(:); N=512; H=128; pre=N-H; F=ceil((numel(x)+pre)/H);
padded=[zeros(pre,1);x;zeros(F*H+N-numel(x)-pre,1)];
w=sin(pi*((0:N-1)'+.5)/N);
idx=(1:N)'+(0:F-1)*H;
X=fft(padded(idx).*w,[],1)/N; X=X(1:N/2+1,:);
end
