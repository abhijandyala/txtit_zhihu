# Demo video style notes (from 9 saved Instagram references)

Method: each post was opened logged-out in the built-in browser (sign-up prompt closed with its own X; no sign-in, nothing downloaded). Frames were sampled in-page by seeking the `<video>` and drawing it to a canvas contact sheet. #9 sampled every 0.4 s plus 0.08–0.1 s bursts at every change; others 16 evenly spaced frames plus 4 enlarged frames for the relevant ones. Pixel colours for #9 were read from the canvas. Sizes are estimates scaled to 1920×1080. Frame counts are at 60 fps.

## (a) The references

| # | Format | Style in one line | Relevance |
|---|---|---|---|
| **9 (favourite)** | 16:9, 12.6 s, no person | Warm, light motion-designer intro. Opens with an orange "fire" blob that bursts out of black and reveals a sunny landscape. A white chat-input box draws itself and types a bio, then the camera punches in on the send button as a cursor clicks it. Hard cut to a cream page of word-by-word kinetic type, then a grid with a rapid-fire project card, a fan of floating 3D cards, and a dark end card with a peach horizon glow. | **Primary.** Pacing, type and transitions all carry over |
| 8 | 16:9, 63 s, SaaS product promo | Dark (#0b0b10-ish) with magenta/violet glows at the edges. Kinetic headlines where one word sits in a solid blue highlight block. The app UI is shown big, tilted in 3D perspective (rotateX ~20°), with a thin border and rounded corners. Floating cards and media orbit it, plus a cursor clicking the real buttons and a typed search bar. | **Primary for app footage.** The closest analogue to our product demo |
| 4 | 16:9, 48 s, motion reel | Fast mix of white type-on screens ("Eve▌" with a caret), a giant outline word behind a small search pill, quote typography with italic serif marks, a map with a pin card, a talking head on a blue backdrop with huge pale letters behind him, and a split screen. | How to do talking head + type layering |
| 5 | 9:16, 21.6 s, studio promo | Off-white paper texture, small black centred words that pop one at a time, polaroid images drifting in. Then 3D rooms, oversized black words cropped by the frame edge ("…meth / …n so"), and a mascot logo on grass. | Restraint: tiny type on lots of negative space |
| 6 | 16:9, 36 s, brand teaser | Acid lime (#C6F432-ish) + cobalt (#2B3BE6) + grey. Monospace caps inside bracket corners `[ THAT ]`, pixel-block wipes, glitchy echo text, a dashed-line network diagram. | Bracketed mono labels and the corner-tick viewfinder only |
| 1 | 9:16, 32 s, filmed laptop | A phone films a laptop under blue light. White rounded caption box at the top with black text. The screen plays a dark → loader ring → colourful product burst → illustrated tree sequence. | Low: hook-caption format only |
| 2 | 9:16, 36.5 s, filmed screen | Teaser for an After Effects tutorial on a dot-matrix particle logo reveal. | Low: dot-particle field idea (also seen in #9's intro) |
| 3 | 9:16, 39 s, filmed laptop | Same caption-box hook under green light. The screen shows a dark glassy SaaS UI: tilted 3D icon cards, green glows, a cursor ring on click, a dashboard with charts, an animated gradient grid. | Medium: cursor click ring, glass cards |
| 7 | 9:16, 19 s, filmed monitor | A monitor filmed at a desk. The screen shows a dark UI type animation (text resolving from light streaks). | Low |

### #9 timeline (60 fps frames)
| t (s) | Beat | Detail |
|---|---|---|
| 0.00–0.10 | Black | 6 f of pure black before anything moves |
| 0.10–0.42 | Blob burst | An orange/amber textured blob scales from a point (≈0 → 70% of frame width) over ~19 f, with a faint white dot-matrix particle field spreading outward behind it |
| 0.42–0.80 | Organic reveal | The blob's edge grows past the frame, revealing the landscape. A warm orange tint over the landscape fades to neutral over ~20 f |
| 0.80–1.20 | Selection box | 4 small black square handles appear at a point, then spread horizontally like a Figma selection. A white pill fills between them (~24 f) |
| 1.20–2.80 | Typed bio | The text types in one character at a time (~25 chars/s). Key words (name, role, "ideas to life") are orange. The box grows in height to 3 lines and the whole card tilts ~5–8° in 3D, then settles |
| 2.90–3.60 | Punch-in + click | The camera scales ~3× onto the send button in ~6 f (very fast ease-out). A black cursor arrow slides in and clicks; the button turns gold/orange (3.6) |
| 3.80–4.30 | Pull-back | Zoom back out to show the full card, then a **hard cut** |
| 4.32–5.70 | Kinetic type, cream page | "I" → "turn" → "ideas": one word per ~0.15–0.25 s. Each new word arrives **orange then sweeps to near-black left→right** over ~18 f. At 4.9 small glyph particles (`* < > /`) burst outward. "into" enters at ~2× scale, blurred, at 30% opacity and resolves in ~8 f |
| 5.70–5.94 | Collapse | The line scales down to nothing in ~10 f, and a thin beige grid draws in |
| 5.94–6.80 | Rapid-fire card | A centred 16:9 card (~45% frame width) inside the grid swaps project thumbnails every ~6–10 f (7 images in 0.8 s). A soft peach gradient wave sits along the bottom |
| 6.90–7.50 | Kinetic type again | "And visuals into", same orange→black sweep |
| 7.60–8.30 | Hero word | Blank for ~6 f, then "Motion" appears big and orange. Over ~36 f it scales down ~2.2× → 1× while the colour sweeps to black |
| 8.40–9.60 | Card fan | White background with a peach radial glow at the top-left and a perspective grid. ~10 thumbnails fly out of the centre into a loose 3D cluster (~48 f), then fold back in |
| 9.80–12.6 | End card | Near-black (#020002) with a large warm arc of light at the bottom (peach #F0BB95, very soft edge). Small white type builds word by word: "Let's / Make / Things / Move". The last word pops ~1.3× |

Average shot/beat length is ~0.9 s, and nothing static holds longer than 1.6 s. Something is always moving: either a slow scale drift (~2–4% per second) or a new element arriving.

## (b) Spec for our video (1920×1080, 60 fps, brand: charcoal #27292D, page #EDEFF2, accent #D4401D, Geist)

### Palette mapping
| Role | Reference (#9) | Ours |
|---|---|---|
| Light page | #FFF4DD cream | #EDEFF2 (optional warm variant #F4F1EC for the hero beats) |
| Ink | #000000 | #27292D |
| Accent word / new word | #DD7800 orange | #D4401D vermilion |
| Warm glow | #F0BB95 / #FCD8B7 peach | #F2B7A3 (vermilion at ~35% on white), blur radius 300–400 px |
| Dark end card | #020002 | #121315 (charcoal darkened) with a vermilion→peach horizon arc |
| Grid lines | beige ~#E6DCC8 at 1 px | #27292D at 8% opacity, 1.5 px, 240 px cells |

### Captions / kinetic type
- **Font:** Geist Medium (500) for headlines, Geist Regular (400) for small lines, Geist Mono 500 caps for labels. Tracking −0.02em on headlines, +0.08em on mono labels.
- **Sizes at 1080p:** hero word 200 px (cap height ≈ 13% of frame); headline line 120 px; end-card line 72 px; subtitle/caption 44 px; mono label 22 px.
- **Position:** headline centred, optically 2–3% above centre. Subtitles bottom-centre with baseline at y = 980 px, max width 1400 px.
- **Build:** one word at a time, 9–15 f apart (fast speech: on the word's audio onset). The line re-centres as words arrive, with a 12 f ease-out horizontal slide.
- **Word in:** opacity 0→1 over 10 f, translateY 24 px→0, blur 12 px→0, scale 1.15→1, `cubic-bezier(0.16, 1, 0.3, 1)` (expo-out). Hero variant: scale 2.0→1, blur 20→0, over 36 f.
- **Accent sweep:** the new word starts in #D4401D. After 12 f a left→right gradient mask turns it to #27292D over 18 f (CSS: `background: linear-gradient(90deg, #27292D 50%, #D4401D 50%)`, `background-size: 200%`, `background-clip: text`, animate `background-position` 100%→0%). Keep 1–2 key words per line permanently vermilion.
- **Out:** the whole line scales to 0.6 with opacity 0 over 10 f (`cubic-bezier(0.7, 0, 0.84, 0)` expo-in), or a hard cut.
- **Glyph burst:** 6–10 tiny glyphs (`* / < >`, 28–36 px, Geist Mono, 50% #D4401D / 50% #27292D) shoot radially 80–220 px from the line centre over 20 f, then fade over the last 8 f.
- **Typed UI text:** 25 chars/s (one char every 2–3 f), with a 2 px × 1em vermilion caret blinking at 530 ms.
- **Highlight block (from #8):** a solid #D4401D rectangle behind one word, with padding 0.08em × 0.18em, radius 6 px, white text. It wipes in left→right over 8 f.

### App screen-recording framing
- **Canvas:** #EDEFF2 with a soft radial glow of #D4401D at 18% opacity, 900 px radius, anchored off-frame at the top-left or bottom. Optional 1.5 px grid at 8% opacity.
- **Window:** browser frame with a 44 px top bar (#F7F8FA, three 12 px dots in #D9DCE1, an 8% border line). Content width 1440 px (75% of frame), centred, **border-radius 20 px**, border 1 px rgba(39,41,45,.10).
- **Shadow:** `0 2px 4px rgba(39,41,45,.06), 0 24px 48px -12px rgba(39,41,45,.18), 0 60px 120px -24px rgba(212,64,29,.12)`.
- **Entry:** from `perspective(2400px) rotateX(18deg) translateY(120px) scale(.92)`, opacity 0, to flat over 40 f with expo-out. #8 holds a residual tilt of ~8–12° for "hero" UI shots, which is worth doing on 1–2 shots only.
- **Idle:** a continuous push-in of 1.00→1.04 over the hold (≈2.5% per second, linear), so the frame never freezes.
- **Cursor:** a recorded or synthetic macOS arrow at 1.5× size (36 px) with a 0 2px 6px rgba(0,0,0,.25) shadow. Moves use bezier paths, never straight lines, 18–30 f each, ease-in-out. On click: the cursor scales to 0.85 for 6 f, and a ring (#D4401D, 2 px stroke) expands 0→48 px while fading over 18 f. The clicked button gets a 6 f colour flash (#9 turns its button gold).

### Zooms / punch-ins
- **Punch-in to an element:** scale 1→2.5–3× centred on the target in 10–14 f, `cubic-bezier(0.22, 1, 0.36, 1)`, with 4–6 px motion blur during the move. Hold ≥ 30 f. Pull back in 18 f.
- **Hero word scale-down:** 2.2→1 over 36 f.
- **Ambient drift:** every static beat drifts 2–4% scale per second.
- No talking-head punch-ins were observed in #9. In #4 the speaker is a static medium close-up (chest-up, eyes at the upper third) in front of an oversized pale wordmark (opacity ~25%, 600+ px tall) on a saturated plain backdrop.

### Transitions
- **Hard cut** is the default (more than 70% of the changes in #9). Cut on the audio beat or word onset.
- **Collapse-to-grid:** content scales to 0 over 10 f, then grid lines draw in from the centre over 12 f (stroke-dashoffset).
- **Organic blob reveal (opener):** a textured accent-colour blob grows from a point over 20 f, then its alpha mask expands past the frame over 20 f to reveal the scene, with the tint fading over 20 f.
- **Rapid-fire card montage:** a fixed card swaps content every 6–10 f (hard cuts inside the card only).
- **Card fan:** 6–10 screenshots (radius 12 px, small shadow) fly from the centre to scattered 3D positions (z −200…+300 px, rotateY ±15°) over 48 f, then fold back in.
- No whip pans, light leaks or white flashes in #9. #6 uses pixel-block wipes (8×8 grid of squares toggling over 12 f), which suits only a glitchy look.

### Overlays / finish
- **Selection-handle box:** 4 squares (10 px, #27292D) appear at one point and spread to an element's bounds over 18 f, then fill white. Good for introducing UI cards.
- **Corner ticks / brackets** (#6, #4): 24 px L-shaped ticks, 2 px, #27292D at 60%, around a framed element; mono caps label inside `[ ]`.
- **Grain:** very light (#9 has almost none). If used, 3% monochrome noise. No vignette on light scenes; a 20% vignette on the dark end card only.
- **End card:** #121315 with a huge ellipse (≈3000×1200 px) of #F2B7A3→#D4401D at the bottom, blur 120 px, so only a glowing arc shows. White Geist 72 px words build one by one, and the final word pops 1→1.3→1.2 (overshoot) in 14 f.
- What makes it look premium rather than templated: one accent colour only; generous empty space (text never wider than ~40% of the frame in #9); constant micro-motion; expo-out easing everywhere (no linear or bounce, except one overshoot at the end); real product UI at full sharpness; and beats synced to audio.

## (c) Top 12 effects ranked by impact

| Rank | Effect | Build with |
|---|---|---|
| 1 | Word-by-word kinetic headline (blur + rise + scale in, expo-out) | HTML/CSS + headless render |
| 2 | Accent→ink left-to-right colour sweep on each new word | HTML/CSS (background-clip text) |
| 3 | App recording in a rounded browser frame with layered shadow on the #EDEFF2 + glow canvas | ffmpeg possible (overlay + geq mask), but HTML/CSS is much easier |
| 4 | Fast punch-in zoom onto the clicked element (3× in 12 f) and pull-back | ffmpeg `zoompan`/`scale+crop` with expressions; HTML/CSS for easing control |
| 5 | Cursor path + click ring + button flash | HTML/CSS (SVG cursor), composited over footage |
| 6 | Constant slow push-in on every hold (1.00→1.04) | ffmpeg `zoompan` or `scale` with a time expression |
| 7 | 3D tilt-in of the app window (rotateX 18°→0) | HTML/CSS (perspective) |
| 8 | Hard cuts on audio beats / word onsets | ffmpeg (concat / trim) |
| 9 | Dark end card with horizon glow arc + word build + overshoot pop | HTML/CSS |
| 10 | Rapid-fire card montage inside a fixed grid frame (6–10 f per image) | ffmpeg (overlay + concat of stills) or HTML |
| 11 | Selection-handle box that draws a UI card into existence; typed text with caret | HTML/CSS |
| 12 | Glyph-particle burst + organic blob reveal opener | HTML/CSS (+canvas); the blob is easiest as a pre-rendered clip or CSS radial mask |

ffmpeg alone covers 6, 8 and 10 cleanly, and 3 and 4 with effort. Everything typographic (1, 2, 5, 7, 9, 11, 12) should be rendered as HTML/CSS frames (Puppeteer/Playwright at 60 fps, deterministic time stepping) and composited with ffmpeg `overlay` (PNG sequence with alpha, or ProRes 4444/WebM VP9 alpha).
