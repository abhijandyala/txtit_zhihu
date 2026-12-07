# Recording guide: the Txtit出海 demo video

About **20 minutes**: 7 short screen recordings, then one command. You don't speak; the voice-over and subtitles are already made.
What to show in each scene, with the exact narration: [shot-list.md](shot-list.md).

## 1. Set up (5 min)

1. **Use the live site** (`https://txtit.up.railway.app`) once Cards 6.2–6.4 are done. Before that, `http://localhost:3001` looks the same.
2. **Chrome:** open a new **guest or incognito window**, which gives a fresh demo visitor with full daily limits. Close other tabs. Hide the bookmarks bar (⌘⇧B). Zoom at **100%** (⌘0).
3. **Window size 1440×900:** with the window in front, run this in Terminal:
   ```bash
   osascript -e 'tell application "Google Chrome" to set bounds of front window to {0, 25, 1440, 925}'
   ```
4. **Quiet Mac:** turn on Do Not Disturb, and hide the Dock (⌥⌘D).
5. **Get to the start:** open the site, set the language to **中文** (bottom-left switch), and keep the page on the landing page.
   - If you already used the demo in this window: **设置 (Settings) → 重置演示 (Reset demo)**, then sign out.
6. Make a folder for the clips, e.g. `~/Desktop/bridge-recording/`.

## 2. Record each scene (10–15 min)

For each scene, from 1 to 7:

1. Play that scene's voice-over in headphones so your pace matches, e.g. `docs/video/per-scene/scene-2-zh.m4a`.
2. Start a screen recording: **⌘⇧5 → Record Selected Portion**, and drag the box over the Chrome window (about 1440×900; the box shows its size). The selection is remembered for the next scenes. Options → Microphone: **None**.
3. Do what the shot list says for that scene, **moving the cursor slowly**. Pause for a second on what the narration talks about.
4. Stop (⌘⌃⎋, or the stop button in the menu bar) and save the file as **`scene-N.mov`** in your folder.

Don't worry about exact lengths: a clip that's too short holds its last frame, and one that's too long is cut. Aim for the scene's length, or a few seconds more.

| Scene | Length | Notes |
|---|---|---|
| 1 | 12 s | Landing page, don't click. |
| 2 | 25 s | Click 「立即体验」. When the tour appears, click **「跳过导览」** immediately, then go through Today. |
| 3 | 25 s | 发现 (Discover) → 历史搜索 (Past searches) → the **Japan** search; don't start a new one (it takes a minute). The Zhihu panel is 「知乎上的中国出海经验」. |
| 4 | 30 s | Contacts → **Grupo Saltoki team**: Spanish email → 中文 → reply → meeting and invite. |
| 5 | 35 s | Contacts → **葛西 真一** → 「与 AI 买家演练」. Record the first ~40 s of the call, then stop recording but **let the call finish** (about 2 minutes). |
| 6 | 30 s | Start recording once the call has ended and the summary shows: lessons applied → what it taught → 经验库 (Playbook), where the learning moment glows. |
| 7 | 15 s | 设置 (Settings): the 「演示数据」 card with today's limits, then 今日 (Today). |

A retake is just a new recording of that one scene with the same file name.

## 3. Make the video (1 command, about 20 s)

```bash
scripts/make_video.sh ~/Desktop/bridge-recording
```

This gives you `docs/video/out/bridge-demo-zh.mp4`: 1920×1080, about 2:52, with the Chinese voice-over, Chinese + English subtitles burned in, both subtitle languages as switchable tracks, and a size well under 100 MB.

For an English version from the same clips:

```bash
scripts/make_video.sh ~/Desktop/bridge-recording en
```

**One take instead of 7 clips?** Record the whole thing once while listening to `docs/video/narration-zh.m4a`, then run `scripts/make_video.sh ~/Desktop/demo.mov`.

**Change the words?** Edit `docs/video/scenes.json`, run `backend/.venv/bin/python scripts/video_narration.py` (about 1 minute), then run `make_video.sh` again.
