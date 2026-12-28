# longform-narration-test

GitHub Actions workflow that builds MP4s with ffmpeg on a free runner. Run it from Actions > longform-build > Run workflow.

## Inputs
- `mode`: `shorts` or `longform`.
- `voice`: edge-tts voice (default `ko-KR-SunHiNeural`).
- `rate`: edge-tts rate (default `+15%`); pitch is fixed at +2Hz.

## Files
- `clips.json`: public direct-download URLs keyed by clip number (416-427).
- `narration.txt`: 12 Korean narration lines, one per clip, in longform order.
- `.github/workflows/longform.yml`: the workflow.

## Outputs (GitHub Releases)
- `shorts`: release `shorts-run-N` with `short_417.mp4` … `short_427.mp4` (re-encoded individually, each under 15 MB).
- `longform`: release `longform-run-N` with `longform_ep1_v2.mp4` (v2: edge-tts voice, falls back to Google TTS with atempo 1.18) (clips joined in order 416, 418-427, 417; narration mixed over clip audio; 4 s freeze at end; target under 19 MB).

## Recipe: 20 clips x 15 s
1. Upload each clip to a public Drive folder, set anyone-with-link, and build `https://drive.google.com/uc?export=download&id=FILEID&confirm=t`.
2. Replace `clips.json` with 20 entries (keys "1" … "20").
3. Replace `narration.txt` with 20 lines.
4. In the longform steps, change the clip order list and the loop bounds from 12 to 20; the narration per line uses the same TTS step.
5. Run `mode=longform`. Expect about 5 minutes of video; 19 MB target gives about 500 kbps video.

## Notes
- TTS uses edge-tts (free Microsoft neural voices). If edge-tts fails for a chunk, that chunk falls back to Google Translate TTS, sped up with atempo=1.18.
- Drive links above about 25 MB need the `confirm=t` parameter.
