function stage14_verify_gui()
%STAGE14_VERIFY_GUI Expanded SBR selection, tooltips, legacy and off modes.
root=pac.project_root(); out=fullfile(root,'outputs','sbr_validation');
if ~isfolder(out), mkdir(out); end
fs=48000; x=.12*sin(2*pi*700*(0:47999)'/fs)+.03*sin(2*pi*16000*(0:47999)'/fs);
path=fullfile(out,'gui_input.wav'); audiowrite(path,x,fs);
app=listening_gui(); guard=onCleanup(@() app.close());
app.importFile(path); app.loadComparison(); assert(~app.Dirty,app.UI.Status.Text);
reference=pac.file_bytes(app.Data{2}.path);
test=matlab.uitest.TestCase.forInteractiveUse;
for side=1:2
    c=app.UI.Side(side); controls=[c.Kind c.Mode c.Rate c.Checks' c.Temporal c.BWE c.Advanced c.ExperimentButton];
    for k=1:numel(controls), assert(~isempty(controls(k).Tooltip)); end
end
test.press(app.UI.Side(2).Checks(6)); test.choose(app.UI.Side(2).BWE,'Expanded SBR');
test.press(app.UI.Load); assert(~app.Dirty,app.UI.Status.Text);
[y,info]=decode_audio(app.Data{2}.path); assert(info.version==6 && info.actualKbps==96);
assert(isequal(y,app.Data{2}.x) && strcmp(app.Data{2}.config.bwe.mode,'expanded'));
exportapp(app.Figure,fullfile(out,'gui_expanded_sbr.png'));
test.choose(app.UI.Side(2).Mode,'Variable bitrate');
assert(contains(strjoin(string(app.UI.Side(2).Rate.Tooltip)),'not waveform SNR'));
test.press(app.UI.Load); assert(~app.Dirty && strcmp(app.Data{2}.rateMode,'vbr'),app.UI.Status.Text);
test.press(app.UI.Side(2).Advanced); d=app.UI.Dialog;
controls=[d.Enabled d.Boundary' d.Numerator' d.Denominator' d.Final d.Bucket d.Capacity d.Target d.Apply];
for k=1:numel(controls), assert(~isempty(controls(k).Tooltip)); end
test.press(d.Apply);
test.press(app.UI.Side(2).ExperimentButton); d=app.UI.ExperimentDialog;
controls=[d.Checks' d.Scope d.Numeric' d.Apply];
for k=1:numel(controls), assert(~isempty(controls(k).Tooltip)); end
test.press(d.Apply);
test.choose(app.UI.Side(2).Mode,'Fixed bitrate'); test.choose(app.UI.Side(2).BWE,'Legacy mirroring');
test.press(app.UI.Load); assert(~app.Dirty,app.UI.Status.Text);
[~,info]=decode_audio(app.Data{2}.path); assert(info.version==2);
test.press(app.UI.Side(2).Checks(6)); test.press(app.UI.Load);
assert(~app.Dirty && isequal(reference,pac.file_bytes(app.Data{2}.path)),app.UI.Status.Text);
pac.write_json(fullfile(out,'gui_verification.json'),struct('expandedSelection',true, ...
    'bothRateModes',true,'legacySelection',true,'tooltips',true,'offRestoresBytes',true));
fprintf('PASS: SBR GUI selection, both rate modes, tooltips, legacy and baseline restoration.\n');
end
