# Fablestick production rules (read by every daily run)

Also read learning/daily_report.md first: Gemini's fresh report on every video's numbers (updated each morning). Treat its "Do next" list as suggestions to test, and check them against our own rules before using them.

Brand: Fablestick, English stickman stories across genres. Portrait 9:16 shorts for YouTube Shorts + Instagram Reels.
Made with the `stickman-short-reels` skill. Never mix in the Urdu/Hindi cartoon style, voice or music.

## Story
- Original, second-person ("you") stories. Niches: money, you-decide thrillers, history, true crime, horror, psychology, survival.
- Trends give the *topic or angle*, never a copied format. No loop stories (ending restarts the story).
- Every reel a distinct idea: no templated series of near-identical videos (YouTube inauthentic-content rule).
- Modern story arc: open ~70% intensity mid-story, spike ~90% in the first 3 s, then mini peaks every 6-10 s.
- Hook stronger every time. Plant the twist object early. Every rule, motive and twist said or shown on screen.
- Silence 0.4-1.2 s before big reveals. End on the natural ending (twist or resolution). No A/B choice, no lecture.
- 45-90 s, 10-18 narration lines.

## Hook lessons from real numbers
- 2026-12-05 "212 people getting rich" (group-chat scam): YouTube 20 views in 7 h, only 25% stayed and 75% swiped away; Instagram 9 likes, 30 shares. The idea was shareable, but the opening lost people: a static phone screen full of small text, and a slow first line.
- So from now on, the first second shows a big moving character or creature, ONE huge word or number, and a question. No phone UI or small text in the first 2 s. The first spoken line is under 2 s.
- Broad, emotional topics (fear, mystery, animals, money shocks) beat niche explainers like scam awareness.
- 2026-12-05 "four lines on the wall" (flooded tunnel survival): YouTube 727 views in about 3 h, 36x the scam reel. A concrete physical stake in line 1 plus a counter works. But 0 comments anywhere: end on a detail people need to point out or argue about ("did you see it?"), not only on a fact.
- 2026-12-07 after 4 reels: question + creature in frame 1 (Patrick, 1,175 YT) and number + physical stake (tunnel, 1,099) both beat the 693 median; a dated historical setup (canary, 287 at ~4 h) starts slower. Comments are still 0 on all 4, so every reel now ends with an on-screen comment trigger tied to a planted detail ("DID YOU SEE THE WINDOW?"), not only a caption ask. EXP-01 now tests QUESTION vs NUMBER as the first spoken line.

## Look and motion
- No static screens (breathing camera, push-ins, moving elements). No jitter on text or elements.
- Walking in side profile with foot-planted gait. Real sitting. Small realistic stairs.
- Arms bend correctly, reaches within arm length, no hand jumps; `render.py armqa 30` = 0 issues.
- Back view at a desk: arms forward, mostly hidden by the body.
- Detailed instantly readable sets, no abstract blobs. Doors only where drawn. Stickman smaller than vehicles.
- Vibrant mood colours. Text never overflows its box. Captions never under a text element.
- Phone safe zones: action y 250-1300, nothing important in the bottom 380 px, right 140 px or top 120 px.

## Motion graphics kit (use on every reel, more on hero reels)
- Kinetic typography: key words pop in with scale overshoot (0.6 -> 1.1 -> 1.0 in ~0.25 s), never jitter after landing.
- Animated counters and HUD (days, money, views, battery) that tick up/down with a soft click.
- Transitions: zoom-punch, whip-pan with motion blur, or a hard cut on a beat; never a plain fade between every scene.
- Reveal hits: 2-4 frames of glitch/RGB split or static plus a short impact shake, then silence.
- Depth: parallax background layers, light rays, floating dust/particles, rain or snow where the set fits.
- Light: vignette, glow on screens/eyes, a colour shift (warm -> cold) as tension rises.
- Every 2-3 seconds something new moves on screen; first 1.5 s must contain motion, a face/creature and a big word.

## Sound
- Narrator am_michael, fast and natural. Other characters different voices.
- Always the subtle tension score (never no music, never songs). Varied restrained SFX, no spam, nothing childish.
- -14 LUFS, peak about -1 dBTP, no freeze or black frames.

## Posting pack
- Cover 1080x1920 with a bold 2-5 word title, no Hindi text.
- YouTube title under 70 chars with a hook, short description, 3-5 hashtags.
- Instagram caption via ig-caption + ig-human (one ask, max 5 specific hashtags, no em dashes, no AI slop words).

## Schedule
- 2 reels a day: 20:30 Pakistan time (10:30 AM New York) and 05:30 Pakistan time (7:30 PM New York).
- The two reels of a day must be different genres.
