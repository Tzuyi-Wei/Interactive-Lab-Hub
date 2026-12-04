#!/usr/bin/env python3
"""Download the curated Flori tracks; Python standard library only."""
import concurrent.futures
import json
import pathlib
import urllib.parse
import urllib.request
import sys

ROOT = pathlib.Path(__file__).resolve().parent

def is_mp3(data):
    return data.startswith(b'ID3') or any(data[i] == 255 and data[i+1] & 224 == 224 for i in range(min(len(data)-1, 4096)))

def download(track):
    dest = ROOT / track['relative_path']
    if dest.exists() and dest.stat().st_size > 10000:
        with dest.open('rb') as stream:
            if is_mp3(stream.read(4096)):
                return track['title'], 'already_present', dest.stat().st_size
    encoded = urllib.parse.quote(track['title'] + '.mp3')
    candidates = [
        'https://incompetech.com/music/royalty-free/mp3-royaltyfree/' + encoded,
        'https://www.incompetech.com/music/royalty-free/mp3-royaltyfree/' + encoded,
        'https://commons.wikimedia.org/wiki/Special:Redirect/file/' + urllib.parse.quote(track['title'] + ' (ISRC ' + track['isrc'] + ').mp3'),
    ]
    errors = []
    tmp = dest.with_suffix('.mp3.part')
    for url in candidates:
        try:
            request = urllib.request.Request(url, headers={'User-Agent': 'FloriMusicDownloader/1.0 (student art installation; licensed music)'})
            with urllib.request.urlopen(request, timeout=40) as response:
                mime = response.headers.get('Content-Type', '').lower()
                if 'text/' in mime or 'application/json' in mime:
                    raise ValueError('Source returned a webpage rather than audio')
                first = response.read(16384)
                if not is_mp3(first) or first.lstrip().startswith((b'<', b'{')):
                    raise ValueError('Response does not look like an MP3')
                size = len(first)
                with tmp.open('wb') as output:
                    output.write(first)
                    while True:
                        block = response.read(1024 * 256)
                        if not block:
                            break
                        size += len(block)
                        if size > 200 * 1024 * 1024:
                            raise ValueError('Unexpected file size over 200 MB')
                        output.write(block)
                if size < 10000:
                    raise ValueError('Audio file is unexpectedly small')
                length = response.headers.get('Content-Length')
                if length and int(length) != size:
                    raise ValueError('Incomplete download')
            tmp.replace(dest)
            return track['title'], 'downloaded', size
        except Exception as exc:
            tmp.unlink(missing_ok=True)
            errors.append(str(exc))
    return track['title'], 'failed', '; '.join(errors)

def main():
    tracks = json.loads((ROOT / 'playlist.json').read_text(encoding='utf-8'))
    for track in tracks:
        (ROOT / track['folder']).mkdir(exist_ok=True)
    if '--check' in sys.argv:
        print(f'{len(tracks)} tracks; ' + ', '.join(f'{folder}: {sum(t["folder"] == folder for t in tracks)}' for folder in sorted({t['folder'] for t in tracks})))
        print('MP3 files present:', len(list(ROOT.glob('*/*.mp3'))))
        return 0
    print('Downloading 20 tracks. Long ambient tracks may take several minutes.', flush=True)
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        for title, status, detail in pool.map(download, tracks):
            print(f'{status}: {title}', flush=True)
            results.append({'title': title, 'status': status, 'detail': detail})
    (ROOT / 'download_report.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
    failures = sum(row['status'] == 'failed' for row in results)
    print(f'Finished: {len(results)-failures}/20 tracks available. See download_report.json.')
    return 1 if failures else 0

if __name__ == '__main__':
    raise SystemExit(main())
