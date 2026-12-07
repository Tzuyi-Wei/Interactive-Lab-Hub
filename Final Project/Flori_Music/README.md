# Flori: Emotion-Responsive Music

Flori is an interactive flower installation that listens to a visitor and responds through movement, projected visuals, and music. This folder contains a curated selection of **20 tracks**, their source and attribution information, and a Python downloader for reproducing the selection.

## Musical direction

The categories describe the **visitor's input emotion**. The music is chosen to offer the response below, rather than simply mirror that emotion.

| Input emotion | Intended musical response | Tracks | Folder |
| --- | --- | --- | --- |
| Happy | Playful, lighthearted, and bright; celebrate the visitor's positive mood. | 5 | `01_happy_playful` |
| Sad | Calm and reassuring, with warmth and a gentle sense of hope. | 5 | `02_sad_calm_hopeful` |
| Angry | Calming and meditative; slow pacing, spacious textures, and low rhythmic intensity. | 5 | `03_angry_meditative` |
| Bored | Playful jazz, bossa nova, and lounge rhythms that invite curiosity. | 5 | `04_bored_playful_jazz` |

These are design intentions for the installation, not measured therapeutic outcomes. Audition the tracks with the flower's movement and projection before deciding which excerpts to use. The current selection includes some stylistic variety: Dream Culture has percussion, while Easy Lemon is a bright alternative alongside the jazz and lounge tracks.

## Track selection

| Input emotion | Current tracks |
| --- | --- |
| Happy | Carefree; Life of Riley; Sunshine; Wholesome; Wallpaper |
| Sad | Dreamer; Heartwarming; Luminous Rain; Eternal Hope; Fresh Air |
| Angry | Meditation Impromptu 01; Dream Culture; Almost in F; Peace of Mind; Ethereal Relaxation |
| Bored | Easy Lemon; Airport Lounge; Lobby Time; Local Forecast; Bossa Antigua |

The four new additions were selected from official descriptions and mood tags and await team audition. Eternal Hope builds in intensity, so choose a gentle excerpt for the installation.

## Download and setup

Requires **Python 3.8+** and an internet connection. No additional packages are needed.

From this folder:

```sh
python3 download_music.py
```

From the repository root:

```sh
python3 "Final Project/Flori_Music/download_music.py"
```

On Windows, use `py -3` instead of `python3` if necessary.

Download one category:

```sh
python3 download_music.py --emotion angry
```

Inspect the selection without downloading:

```sh
python3 download_music.py --check
python3 download_music.py --emotion bored --check
```

Paths are resolved relative to the script, so the project can be cloned into any directory. The downloader creates the category folders, skips existing MP3s that pass basic format checks, and writes `download_report.json` (or a category-specific report when `--emotion` is used). Re-run after a failed download to retry missing tracks. Almost in F, Peace of Mind, and Ethereal Relaxation are long tracks and may take longer to download.

Source URLs may change. If a download fails, use the official source page in `tracklist.csv` and save the track using its listed filename.

## Project files

- `playlist.json`: the source of truth for the 20-track selection, including `emotion`, `response_style`, `response_intent`, and `relative_path`.
- `download_music.py`: downloads the selection or a single category.
- `tracklist.csv`: a readable track list with source links, selection notes, and license information.
- `CREDITS.txt`: track-by-track attribution for the installation and documentation.
- Category folders: local MP3s and short descriptions of their intended response.

Commit the script, manifest, track list, credits, README, and category descriptions together so teammates can reproduce the same selection. To remove a track permanently, update the manifest, track list, and credits; deleting only its MP3 will cause the downloader to restore it next time.

## TouchDesigner integration

Keep using the input labels `happy`, `sad`, `angry`, and `bored` to select tracks. Resolve each track's `relative_path` against this folder, then provide that path to the audio playback system.

The category folders have been renamed to English. Update any manually configured TouchDesigner file paths that still point to the previous folder names. The MP3 filenames are unchanged.

## Attribution

Music by **Kevin MacLeod (incompetech.com)**. Source and CC BY 4.0 attribution information are recorded in the manifest, track list, and `CREDITS.txt`. Include appropriate credits and the license link in the installation documentation and any published video. Disclose later edits such as trimming, looping, fades, or volume processing. This update renames folders and revises metadata; it does not edit the recordings.
