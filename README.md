# Fablestick Autopost

Posts Fablestick videos to YouTube and Instagram automatically with GitHub Actions. No server, no card.

## How a post works

1. Each post is a folder in `queue/`, for example `queue/2026-12-06-zombie-day1/`, holding:
   - `video.mp4` (under 100 MB, 9:16 for Reels/Shorts)
   - `post.json` (copy `example-post.json`)
   - `cover.jpg` (optional)
2. To approve, open `post.json` on GitHub, click the pencil, change `"approved": false` to `"approved": true`, and commit.
3. Every 30 minutes (and right after any change in `queue/`) the workflow posts approved videos whose `post_after` time has passed.
4. Results go into `status.json`. When every platform succeeds the folder moves to `posted/` and the video file is deleted.
5. A platform that fails is retried up to 3 times, then left for you to check in `status.json` and the Actions log.

## post.json fields

| Field | Meaning |
|---|---|
| `approved` | `true` = allowed to post |
| `post_after` | Earliest time to post, Pakistan time if no zone is given. Leave empty to post now |
| `platforms` | `["youtube", "instagram"]` or just one |
| `youtube.privacy` | `public`, `unlisted` or `private`. Until the YouTube API audit is approved, uploads stay private anyway |
| `youtube.publish_at` | Optional: YouTube schedules the video for this time |
| `youtube.ai_generated` | Sets YouTube's altered or synthetic content flag (default true) |
| `instagram.caption` | Reel caption with hashtags |

## Secrets (Settings > Secrets and variables > Actions)

| Name | Value |
|---|---|
| `YT_CLIENT_ID` | From your Google Cloud OAuth client |
| `YT_CLIENT_SECRET` | From your Google Cloud OAuth client |
| `YT_REFRESH_TOKEN` | Printed by `get_youtube_token.py` |
| `IG_ACCESS_TOKEN` | Instagram Unified login system-user token |
| `IG_USER_ID` | Optional. Found automatically if empty |

## Notes

- The repo must stay public: Instagram downloads the video from its public GitHub link, and Actions minutes are free for public repos.
- GitHub pauses scheduled workflows after 60 days with no commits. Posting creates commits, so this only matters if you stop posting.
- Video files stay in git history, so the repo grows over time. After roughly 150 posts, start a fresh repo.
- Run a post by hand: Actions tab > Post approved videos > Run workflow.

## Daily reel machine (added Dec 2026)

- A daily Claude run makes 2 reels and puts each in `queue/<slug>/` with `"approved": true` and a `post_after` slot.
- `notify.py` opens a GitHub issue per new reel, so you get an email preview with the video link and caption.
- Do nothing and it posts at its slot. Reply `/stop` to hold it, or `/fix what to change` to hold it and get a remake.
- `stats.py` runs daily and saves views and likes to `learning/analytics.json`.
- `learning/rules.md`, `feedback.md` and `topics.md` are what the daily run learns from.
