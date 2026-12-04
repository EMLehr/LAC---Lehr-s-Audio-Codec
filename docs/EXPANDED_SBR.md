# Expanded SBR inside LAC

The bandwidth-extension checkbox now has two independently comparable modes: **Legacy mirroring** and **Expanded SBR**. The master checkbox still defaults off; its mode defaults to legacy. This is a custom LAC implementation of the major SBR reconstruction stages, **not a complete implementation of ISO MPEG-4 SBR or HE-AAC**. It uses an oversampled complex FFT/WOLA filter bank rather than the standardized QMF bank, keeps the core at 48 kHz, and uses its own version-6 bitstream. No AAC encoder or external decoder is called.

The design follows the SBR architecture described in [MPEG's technical overview](https://mpeg.chiariglione.org/standards/mpeg-4/audio.html): code a low-frequency core, estimate high-band control data, transpose low subbands, apply inverse filtering, adjust envelopes, and add noise and missing tones. The [3GPP/ETSI SBR encoder specification](https://www.etsi.org/deliver/etsi_ts/126400_126499/126404/18.00.00_60/ts_126404v180000p.pdf) describes the standardized version; our numerical filters, detector, parameter choices and syntax below are our own educational design.

## Use

Open a new `listening_gui` window. On either encoded side, enable **Bandwidth extension (12 kHz)** and choose **Expanded SBR** in its dropdown. Load the comparison. Hover over any option for an explanation; advanced dialogs have tooltips too.

From MATLAB after `lac_setup`:

```matlab
cfg = codec_config();
cfg.features.bandwidthExtension = true;
cfg.bwe.mode = 'expanded';
encode_audio('outputs/prepared/harpsichord.mat','outputs/expanded.lac',cfg);
decode_audio('outputs/expanded.lac','outputs/expanded.wav');
```

Select `cfg.bwe.mode = 'legacy'` for the earlier mirrored-MDCT version. Old saved configurations without `bwe` use legacy behavior. With the master checkbox off, either mode produces the old codec path. The required submission remains PAM-only, with bandwidth extension off.

## What changed

| Stage | Legacy mirroring | Expanded SBR |
| --- | --- | --- |
| Analysis | Existing long MDCT (or optional switched MDCT) | Separate 512-sample complex analysis, 128-sample hop |
| High-band regions | Four broad groups | Eight 1.5 kHz groups from 12 to 24 kHz |
| Time resolution | One envelope per transform | Eight subband hops normally; two hops around strong energy changes |
| Low-to-high mapping | Reversed low MDCT coefficients | Select the best of seven low-band patches for each high-band envelope |
| Tonal/noise control | Coarse noise mixing | Complex inverse filtering, noise mix, explicit missing-tone frequency/energy |
| Energy control | Per-group RMS | Quantized envelopes, limited/smoothed patch gains, deterministic noise fallback |
| Side coding | Fixed 40 bits per MDCT frame | Variable-length envelope deltas and conditional tone fields |

The core retains the existing MDCT codec, with all its original PAM, quantizer, Huffman, zero-run, VBR, piecewise, bucket and switched-window options. Expanded SBR is applied around that core. Its own subband filter bank and adaptive envelope grid are separate from the optional **Variable MDCT windows** switch.

## Analysis and reconstruction choices

- Analysis uses a sine window, 512-point FFT divided by 512, 128-sample hop and 384 leading zeros. Synthesis restores conjugate symmetry, inverse-transforms, overlap-adds and divides by summed squared windows. Original length and alignment are restored. This analysis/synthesis pair reconstructs accurately before modification; the lossy SBR stage does not promise waveform reconstruction.
- Core input is synthesized with bins at and above 12 kHz removed. It stays at 48 kHz. If filtering overshoots, a stored double-precision scale brings the core below full scale and is undone by the decoder; input/playback levels are not independently normalized.
- In each eight-hop block, a high-band energy range exceeding 16:1 (and peak energy above `1e-9`) selects two-hop envelopes. Both rises and falls are considered. These envelopes cover 5.33 ms or 21.33 ms of hop time, but the 10.67 ms analysis window still limits timing resolution.
- Each envelope has eight high-band groups of 16 FFT bins. Its mean bin power is stored in half-decibel steps from -126 to +1 dB; code zero denotes negligible/silent energy. The reference is the squared normalized FFT amplitude, not calibrated SPL.
- Seven candidate patches start at FFT bins 16, 32, ..., 112 (zero-based). The encoder selects the largest normalized magnitude-shape correlation. The decoder shifts complex subbands with a phase correction for the frequency translation; it does not reverse bins.
- A two-bit inverse-filter strength is estimated from the difference in spectral flatness between target and source. The decoder estimates a complex one-tap predictor from the decoded patch, limits its magnitude to 0.98 and subtracts the chosen fraction of its prediction. This is a simplified first-order inverse filter, not the standardized SBR second-order predictor.
- A three-bit noise mix represents target flatness. A deterministic integer-hash generator supplies complex noise without reading or changing MATLAB's global random state. Missing or very weak low-band patches fall back to noise instead of dividing by zero.
- A concentrated spectral peak can carry an explicit tone: one of 16 bins in the group, a 1/16-bin frequency offset, and one of eight energy shares. Detection requires at least 65% of group energy in the peak and neighbors, sufficient prominence, and low flatness. Tone phase evolves in the decoder; the original high-frequency phase is not stored.
- Patch gain is capped at eight before component mixing and smoothed between steady envelopes. Attack/silent envelopes reset smoothing. Noise fills the remaining energy budget; tones take their transmitted share. Final envelope normalization restores the requested mean group energy. No hard clipping or playback normalization conceals output overshoots.

## Budget and decoding

Version 6 contains a 48-byte outer header, packed SBR side data, one complete ordinary LAC core (version 1–5), and any final fixed-rate padding. The core's bandwidth-extension flag is off; nesting version 6 is forbidden. All information needed to decode is in the binary. Sidecar JSON/MAT files are diagnostics only.

For CBR, the encoder subtracts the outer header and actual packed side size from the requested complete-file byte budget before encoding the core. The core uses an integer bit/s rate; tiny rounding leftovers become counted outer padding. The existing core bucket controls core capacity only; the SBR layer reserves its whole side payload in advance. CBR file size still equals the requested duration/rate budget rounded down to whole bytes.

For VBR, side data is added to the core's selected cost. **The PAM-relative VBR target describes the low-band core, not the synthesized high band.** Equal VBR settings do not imply equal fidelity across BWE modes. More detailed SBR parameters can cost more than they save; no automatic quality or file-size advantage is promised.

See [BITSTREAM.md](BITSTREAM.md) for field order. Decoder scratch files contain only the embedded core and are removed afterward; originals and encoder workspaces are not needed.

## Verification and development measurements

Run stages in separate MATLAB sessions/processes after `lac_setup`:

```matlab
stage14_verify_sbr
stage14_verify_gui
stage14_sbr('encode')
% Fresh process:
stage14_sbr('decode')
stage14_sbr('evaluate')
```

Development comparison uses harpsichord and castanets, baseline PAM, 64/96/128 kb/s, and all other tools off. Eighteen files compare no BWE, legacy BWE and expanded SBR. Speech and the submitted PAM-only results are not used to tune this extension.

Measured expanded-minus-legacy changes:

| Source | Rate kb/s | Global SNR change dB | Pre-onset error |
| --- | ---: | ---: | --- |
| Harpsichord | 64 | +0.184 | Lower |
| Harpsichord | 96 | +0.199 | Lower |
| Harpsichord | 128 | +0.240 | Lower |
| Castanets | 64 | -0.500 | Lower |
| Castanets | 96 | +0.376 | Higher |
| Castanets | 128 | +0.503 | Higher |

Expanded side payload costs 5.019 kb/s for harpsichord and 7.949 kb/s for castanets, plus the outer header. All complete files still meet 64/96/128 kb/s exactly. Expanded SBR remains worse than directly coding the full band in overall waveform error for all six conditions. No human listening observations were collected for this new mode; these measurements do not establish audible improvement.

Verification covers 55 unmodified filterbank boundary/length cases (maximum error `2.220e-16`), 56 exact side-data round trips, 64 combinations spanning all 32 new-tool masks and both CBR/VBR with rotating PAM/Huffman/allocation settings, actual short-window transitions, high-frequency-only and silent inputs, malformed files, independent RNG state and four byte-identical required PAM regressions. All 64 combinations and 18 development files decode in fresh processes. GUI checks cover both SBR modes, both rate modes, tooltip coverage and all-off byte restoration. This is sampled interaction coverage, not an exhaustive cross-product of every setting.

Remaining limitations include the fixed 12 kHz crossover, fixed eight-band frequency grid, one explicit tone per high-band group, approximate high-band phase, a custom non-QMF filter bank, no half-rate core, and no standard SBR conformance. The option is labelled **Expanded SBR**, rather than claiming to be a full standard SBR implementation.
