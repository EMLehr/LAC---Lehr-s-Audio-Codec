# LAC1 binary format, versions 1 through 6

Versions 1–4 below describe the established baseline/coding/rate-control paths. Version 5 carries the additional codec experiments. Version 6 wraps a version 1–5 low-band core with expanded SBR side data. The decoder accepts all six; unknown versions are rejected. The version-6 outer header differs after byte 11.

All multi-byte header integers are unsigned little-endian. Frame bit fields are MSB first, with the first bit in bit 7 of the first byte. There is no Huffman coding, bit reservoir, checksum, or external codebook in version 1.

## Shared header

| Byte offset | Type | Meaning |
| --- | --- | --- |
| 0 | 4 bytes | ASCII `LAC1` |
| 4 | uint16 | Format version: 1, 2, 3, or 4 |
| 6 | uint16 | Version 1: zero. Versions 2/3/4: 1 = Huffman, 2 = bandwidth extension, 3 = both; versions 3/4 also accept zero |
| 8 | uint32 | Sample rate: 48000 |
| 12 | uint16 | MDCT coefficient count / hop N: 1024 |
| 14 | uint16 | Number of quantization bands B |
| 16 | uint64 | Original sample count L |
| 24 | uint32 | Frame count F = ceil(L/N) + 1 |
| 28 | uint32 | Versions 1/2/4: target bitrate R, integer bits/second. Version 3: zero (quality-target VBR) |
| 32 | uint32 | Header size H = 36 + 2(B+1) bytes, plus 4 bytes in version 4 |
| 36 | B+1 uint16 | Ascending zero-based band edges, first 0, last 1024; final edge exclusive |
| 36+2(B+1) | uint32, version 4 only | Reservoir capacity C in bytes |

Band edges in the file, rather than the PAM implementation, tell the decoder how to interpret each frame. Padding and window conventions are fixed by this version. The decoder does not need any encoder-side PAM parameters.

## Versions 1/2 byte schedule

Total file bytes are `T = floor(L / 48000 * R / 8)`. There are `P = T - H` frame bytes. For one-based frame f, its byte count is:

`floor(f * P / F) - floor((f-1) * P / F)`.

Thus each frame gets approximately the same capacity, with at most one byte of difference. The last frame ends exactly at T. The encoder rejects budgets that cannot fit all mandatory band-width fields. This schedule describes fixed file-rate allocation, including padding; it is not an MP3-compatible constant-rate frame structure.

## Version-1 frame contents

1. B unsigned 4-bit widths, in band order. Width 0 means every coefficient in the band is zero. Width 1 is reserved and rejected. Widths 2–15 are valid.
2. For every nonzero-width band, in band order:
   - One unsigned 8-bit step code c.
   - One signed two's-complement integer q of the declared width for each coefficient, ascending in frequency.
3. Zero bits until the allocated byte count is reached. Decoder rejects nonzero padding.

Reconstruction is `Xhat = q * 2^((c-128)/4)`. Step sizes range from `2^-32` to `2^31.75`. The encoder uses symmetric signed levels `[-(2^(w-1)-1), +(2^(w-1)-1)]`; the decoder supports the full two's-complement range.

After reconstructing all frames, the decoder applies the version-1 inverse MDCT with sine synthesis window and overlap-add, removes N leading samples, and returns exactly L samples. The encoder prepends N zeros and appends enough zeros for `F+1` hops of padded audio. No gain normalization is applied.

## Integrity and scope

The decoder validates magic, version, flags, dimensions, sample/frame counts, band edges, byte schedule, reserved widths, and zero padding. It rejects truncated files and unexpected trailing bytes. There is no CRC: a payload bit flip that still satisfies structural checks may change the audio without detection. This is a research file format, not a hardened untrusted-input media service.

For these four legacy versions, version 1 requires zero flags; version 2 requires flags 1, 2, or 3; versions 3/4 accept flags 0 through 3. Other combinations within these versions are rejected. With all new allocation/experiment options disabled, fixed-rate mode with both coding options off still writes version 1, byte-identical to earlier PAM-only encodes. Earlier decoders reject newer versions explicitly. Version 5 has its own extended flags below.

Temporal masking, tonal/noise classification, enhanced spreading, and enhanced band-allowance mapping are encoder-only PAM options. All 16 combinations use the same version-1 format and zero decoder feature flags. Their choices affect which coefficient integers and step sizes are stored, not how they are reconstructed. The encoder records the model and configuration in its optional JSON sidecar for experiments; that sidecar is never a decoding dependency.

## Version-2 frame contents

The magic, header layout, byte schedule, quantizer, MDCT, and sample trimming are unchanged. The current encoder uses 25 bands without BWE (88-byte header) and splits at coefficient boundary 512 for BWE (26 bands, 90-byte header). All boundaries remain stored in the header.

1. B four-bit widths, as in version 1.
2. If flag value 2 is present: four BWE groups, each with an unsigned eight-bit envelope followed by an unsigned two-bit noise code. This is 40 bits per frame, including silent frames.
3. For each nonzero-width band: eight-bit step code, then (if flag value 1 is present) one selector bit, then coefficients. Selector 0 means version-1 signed direct packing. Selector 1 means Huffman packing below. Without the Huffman flag, the selector is absent and direct packing is used.
4. Zero padding to the scheduled frame boundary.

Bands above the BWE boundary must have width zero. A boundary at zero-based coefficient 512 is mandatory when BWE is enabled. Width zero in these bands omits direct coefficients; BWE subsequently fills them. The minimum per-frame budget is `4*B + 40` bits with BWE, otherwise `4*B`. Active-band metadata and all coefficient bits are included in allocation costs.

### Fixed canonical Huffman book

Each coefficient encodes a category c: zero has category 0; otherwise `c = floor(log2(abs(q))) + 1`. The fixed category codewords are below. These are normative for version 2; no learned or external dictionary is needed.

| Category | Codeword |
| ---: | --- |
| 0 | 0 |
| 1 | 100 |
| 2 | 101 |
| 3 | 1100 |
| 4 | 1101 |
| 5 | 11100 |
| 6 | 11101 |
| 7 | 111100 |
| 8 | 111101 |
| 9 | 1111100 |
| 10 | 11111010 |
| 11 | 11111011 |
| 12 | 11111100 |
| 13 | 11111101 |
| 14 | 11111110 |
| 15 | 11111111 |

For c > 0, append one sign bit (1 = negative), then c-1 bits for `abs(q)-2^(c-1)`, MSB first. Category 0 has no suffix. Thus a nonzero coefficient costs codeword length plus c bits. Exactly the band's coefficient count is decoded; no terminator is used. The category cannot exceed stored width w, and the resulting value must fit `[-2^(w-1), 2^(w-1)-1]`. Invalid ranges and truncated payloads are rejected.

The encoder selects Huffman only when its coefficient bits are strictly fewer than direct packing; ties choose direct. The one-bit selector is counted in both alternatives. The fixed book was constructed using Huffman's merging algorithm with integer weights `[128 64 32 24 16 12 8 6 4 3 2 1 1 1 1 1]`, ties broken by ascending creation ID, followed by canonical assignment sorted by length then category. It was not trained on test audio. The codewords above, rather than floating-point probability calculations, define decoding.

### Bandwidth-extension reconstruction

Version 2 fixes the core to coefficients 1:512 (MATLAB indexing), below 12 kHz. Coefficients 513:1024 are four groups of 128 coefficients: nominal frequency ranges 12-15, 15-18, 18-21, and 21-24 kHz. The eight-bit envelope e defines target coefficient RMS: zero means silence; otherwise `RMS = 10^((e-160)/20)`. The two-bit code r defines noise fraction `r/3`. Silent envelopes require r = 0.

After dequantizing the core, reverse coefficients 512:1 into a 512-element template. Split it into four consecutive groups. For each non-silent high group g:

1. Normalize its template to unit Euclidean norm when nonzero.
2. Generate 128 deterministic noise values. With one-based frame f and group g, initialize `seed = mod(f*65537 + g*257,2147483646)+1`. Repeatedly update `seed = mod(48271*seed,2147483647)` and emit `2*seed/2147483647-1`. Normalize the noise vector to unit norm. Products fit exactly in double's integer range.
3. Use `mix = r/3`, or 1 if the template is zero. Form `shape = sqrt(1-mix)*template + sqrt(mix)*noise`. If its norm is below `1e-12`, use the noise vector instead.
4. Normalize shape to unit norm and multiply by `sqrt(128)*RMS` to obtain reconstructed high coefficients. A silent envelope writes all zeros.

Perform the usual inverse MDCT, overlap-add, and original-length trimming after this reconstruction. No original spectrum, encoder RNG state, PAM configuration, or metadata sidecar is consulted.

## Version 3: quality-target variable bitrate

The magic, header fields, band edges, quantizer, optional coding tools, and transform conventions are unchanged. Version 3 sets the rate field at offset 28 to **zero**. There is no target total size or deterministic fixed-rate byte schedule.

Each of the F frames consists of an unsigned little-endian uint16 payload length, immediately followed by that many payload bytes. The two-byte prefix does not count itself. Payload syntax is the same as version 2 (or version 1 when flags are zero). The encoder writes exactly `ceil(usedBits/8)` payload bytes; only 0-7 trailing zero alignment bits are allowed. Whole-byte padding is rejected. Coefficients above a BWE boundary are reconstructed using the same one-based frame index as before.

For B stored bands, N = 1024, and E = 40 when BWE is enabled or zero otherwise, the supported payload length must be between `ceil((4*B+E)/8)` and `ceil((13*B+15*N+E)/8)` bytes. These bounds cover all encoder candidates, including active-band step/selector overhead and maximum direct width. The decoder checks lengths before reading and requires EOF immediately after the Fth frame. Missing prefixes, truncated payloads, excess padding, nonzero rate, invalid flags, and trailing data are rejected.

Complete file bytes are `headerBytes + 2*F + sum(payloadBytes)`. Actual bitrate uses the original sample duration, not padded transform duration. The encoder's quality setting is optional experimental metadata in the JSON sidecar; it is not needed to decode the chosen integers and steps. The decoder never runs the PAM or needs to know the target that selected them.

## Version 4: fixed file rate with a capped reservoir

Version 4 sets a positive target bitrate R and appends a uint32 reservoir capacity C after the band edges. Header size is `H=40+2*(B+1)` (92 bytes without BWE, 94 with BWE). Frame payload syntax and optional coding flags are unchanged. Each frame has a uint16 payload-length prefix as in version 3, but version 4 permits canonical whole-byte zero padding to preserve the fixed total rate.

Let `T=floor(L/48000*R/8)` and `P=T-H-2*F`. Frame f has nominal payload capacity `n(f)=floor(f*P/F)-floor((f-1)*P/F)`. Every n(f) must fit the mandatory band-width/BWE fields. C must be at most `floor(100*P/F)`, and `max(n)+C` must fit uint16. The byte balance starts at zero.

For each frame, available bytes are `a=n(f)+balance`. Read a prefixed payload length l between the mandatory minimum and a. Decode its ordinary payload, require all trailing padding bits zero, and let `m=ceil(usedBits/8)`. The canonical stored length is:

```text
l = max(m, a-C)       for frames before the last
l = a                for the last frame
balance = a-l
```

Thus spare bytes carry forward up to C; overflow becomes padding, and the final frame empties the bucket with padding. Enforce this exact length rule, total file size T, and EOF after F frames. These checks establish causal credit conservation without requiring the encoder's PAM, NMR targets, saving ratios, sidecar, or original audio. The encoder may spend previously saved capacity but never borrow from future frames. Earlier versions are unchanged. Piecewise allocation alone requires no new syntax: without a bucket it uses versions 1/2 in fixed-rate mode or version 3 in VBR.

## Version 5: optional codec experiments

All header fields through offset 36 retain their types. Version is 5, sample rate is 48000, nominal N is 1024, F is `ceil(L/1024)+1`. Rate zero denotes VBR; positive rate denotes a fixed total file size. The version-5 flags are a bitmask:

| Bit value | Meaning |
| ---: | --- |
| 1 | Category Huffman available (fixed book unless overridden) |
| 2 | BWE enabled |
| 4 | Zero-run coding available |
| 8 | Sixteen canonical code lengths in the global header |
| 16 | Variable-window syntax enabled |
| 32 | Fixed-rate reservoir enabled |
| 64 | Per-frame local Huffman books permitted |

No other bits are allowed. Flags 8/64 require flag 1; flag 32 requires positive rate. PE and smart-search decisions need no decoder flags.

After the B+1 long band edges, store:

1. uint16 short-band count S. It is zero without flag 16; otherwise 1–128.
2. If S>0, S+1 uint16 zero-based short band edges, strictly increasing from 0 to 128.
3. uint32 reservoir capacity C. It must be zero without flag 32.
4. If flag 8, sixteen uint8 Huffman code lengths for categories 0–15.

The stored header size must equal the actual size: `42+2*(B+1)+2*(S+1)*(S>0)+16*(flag8)`. Long edges remain increasing from 0 to 1024. BWE requires boundaries at 512 for long and 64 for short transforms. Each book length is an integer 1–15, and `sum(2^(15-length))=2^15`; this validates a complete prefix tree. Codes are canonical, ordered by length then category. The fixed book remains the version-2 book. No external books are read.

### Framing and reservoir

Every frame is uint16 payload byte length followed by that payload. Frame count remains F, including start/stop and short macroframes. The two-byte prefix excludes itself. VBR payloads have only 0–7 zero alignment bits, with a supported maximum of 5000 payload bytes. Total file size is H+2F+sum(payload lengths).

For fixed rate, total size T is `floor(L/48000*R/8)` and pool P is T−H−2F. Nominal payload n(f) follows the same floor-difference schedule as version 4. Without the reservoir, each payload length equals n(f). With it, the canonical length/balance rule is exactly version 4; C must not exceed `floor(100*P/F)`, and `max(n)+C` must fit uint16. All padding bits are zero. Lengths, total bytes, final balance, and EOF are validated. Fixed-rate budgets that cannot fit actual short-frame metadata are rejected by the encoder.

### Payload order

1. Eight-bit frame mode: low two bits are 0=long, 1=start, 2=eight-short, 3=stop; bit value 4 means a local book follows. Other bits are zero. Nonzero sequence mode requires flag 16. Local books require flag 64.
2. If local-book bit set, sixteen eight-bit code lengths replace the inherited book for this frame only.
3. Four-bit band widths, all bands in chronological subtransform order. Long/start/stop use the stored long edges once. Eight-short uses the stored short edges eight times, offset by 128 coefficients each. Width 1 is invalid; width zero omits all coefficients. With BWE, bands in each transform's upper half must have width zero.
4. If BWE enabled, for each subtransform store four eight-bit envelope/two-bit noise pairs. This is 40 bits in long/start/stop frames and 320 bits in eight-short frames.
5. For every nonzero-width band, eight-bit step code followed by a two-bit representation selector if either flag 1 or flag 4 is set. Otherwise direct packing is implicit.
6. Representation 0: signed two's-complement integers, each at the band width. Representation 1: category Huffman plus raw sign/magnitude suffix, as in version 2 but with the active book. Representation 2: zero-run tokens described below. Selector 3 is invalid. Representation 1 requires flag 1; representation 2 requires flag 4.
7. Zero padding to the declared payload byte boundary.

A zero-run token starts with zero, then `ceil(log2(bandCount))` bits holding run length minus one. A nonzero token starts with one, then a Huffman symbol if flag 1 is set, otherwise a directly packed signed value. A nonzero token decoding to zero is invalid. Runs must end within the band and exactly bandCount symbols must be reconstructed. Category/width/signed-range checks are unchanged. Width/step fields and selectors count as side information; symbol/run/sign fields count as coefficient bits. Mode bytes and local books also count as side information.

### Reconstruction and transitions

Step reconstruction is unchanged. In a short frame, coefficients are eight chronological vectors of 128 values; other frames contain one vector of 1024. BWE operates independently on each vector, mirroring its lower half and splitting its upper half into four equal groups (128 coefficients for long, 16 for short). Noise seeds use ordinal `(frame−1)*8+subtransform`, with subtransform 1 for long frames, in the existing deterministic formula. Envelope units and normalization otherwise follow version 2.

Let the macroframe origin be `(frame−1)*1024` in the stream padded by 1024 zeros at its start. A short transform u begins at origin+448+(u−1)*128 and has length 256. Long/start/stop transforms have length 2048 and begin at the origin. The normalized MDCT/IMDCT basis uses its own N (1024 or 128). Long windows are the original sine. Start is long rising half, 448 ones, short falling half, 448 zeros. Stop is its time reverse. Short windows use the full short sine.

Legal transitions are long→long/start, start→short, short→short/stop, stop→long/start. The first mode is long/start and the last long/stop. These constraints are checked before synthesis. Apply the matching synthesis windows, overlap-add at the specified offsets, remove 1024 leading samples, and return L samples. No PAM, detector, PE metric, or quantizer-search setting is needed at decode time.


## Version 6: expanded SBR

This is a custom LAC container, not ISO SBR syntax. The fixed 48-byte outer header is:

| Offset | Type | Value |
| --- | --- | --- |
| 0 | 4 bytes | `LAC1` |
| 4 | uint16 | 6 |
| 6 | uint16 | 0 = fixed bitrate, 1 = VBR; other values invalid |
| 8 | uint32 | 48000 Hz |
| 12 | uint64 | Original sample count L |
| 20 | uint32 | Complete-file target bits/s; zero for VBR |
| 24 | uint32 | Embedded core byte count C |
| 28 | uint32 | Used SBR side bits S |
| 32 | uint16 | Complex analysis length: 512 |
| 34 | uint16 | Subband hop: 128 |
| 36 | uint16 | First reconstructed high bin, zero-based: 128 (12 kHz) |
| 38 | uint16 | High-band group count: 8 |
| 40 | float64, little-endian | Core amplitude restoration scale, finite and in [1,4] |

Follow with `ceil(S/8)` side bytes, C embedded core bytes, then zero outer padding. The embedded file must be version 1–5 with its legacy bandwidth-extension flag off. Nested version 6 is rejected. Sample counts, sample rate and CBR/VBR mode must match between the outer header and decoded core. Core flags, framing, checks and coding modes are otherwise those of its own version.

The subband frame count is `F = ceil((L+384)/128)`; block count is `B = ceil(F/8)`. Side fields are MSB-first:

1. B one-bit split flags, in block order. A zero flag gives one envelope for up to eight frames; one gives consecutive envelopes of up to two frames. Clip the last block/envelope to F. All envelope boundaries follow from these flags and F.
2. For each envelope in time order, for each of eight high groups in frequency order:
   - Envelope update: one flag. Zero means a four-bit delta code 0–14, giving a change of -7 through +7 from the same group's previous envelope code; code 15 is invalid. One means an absolute eight-bit envelope code. Initial previous codes are zero. Reconstructed codes must lie in 0–255.
   - Code zero denotes silence and ends this group's fields. Otherwise, target mean normalized FFT-bin power in dB is `-126 + (code-1)/2`.
   - Three-bit patch index 0–6; 7 is invalid. Source bins are `16 + 16*index` through `31 + 16*index`, zero-based.
   - Two-bit inverse-filter strength 0–3, interpreted as value/3.
   - Three-bit noise fraction 0–7, interpreted as value/7 of the non-tonal target energy.
   - One-bit explicit-tone flag. If set, an eight-bit frequency code and three-bit energy-share code follow. Frequency is `128 + 16*group + floor(code/16) + (mod(code,16)-8)/16`, for zero-based group 0–7. Tone energy share is `(shareCode+1)/8`.
3. Zero bits align S to a byte boundary. The parser must consume exactly S bits and reject nonzero remaining bits.

Bounds `41*B <= S <= 929*B` reject impossible counts before allocating side structures. The decoder also checks available bytes, dimensions, core magic/version, nested-mode restrictions, all field ranges, exact payload consumption and zero padding. This format has no checksum; syntax validation does not detect every possible corruption that changes one legal value to another.

CBR total bytes are `floor(L/48000 * targetBitsPerSecond/8)`. The encoder reserves the outer header and side bytes first, then selects the highest representable integer core bit/s rate that fits. The core stores its own smaller rate. Rounding leftovers are zero outer padding, limited by the reader to `ceil(L/48000/8)+1` bytes. VBR has no outer padding: total bytes equal `48 + ceil(S/8) + C`.

The decoder reconstructs the embedded core, restores the stored scale, analyzes it with the custom complex filter bank, reconstructs the high bands and synthesizes exactly L output samples. Algorithm constants, patch phase correction, deterministic noise and harmonic/gain rules are specified by `src/+pac/sbr_reconstruct.m` and described in [EXPANDED_SBR.md](EXPANDED_SBR.md). Neither the PAM nor encoder diagnostics are used.
