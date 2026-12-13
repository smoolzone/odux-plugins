---
name: social-pro-video
description: Make one vertical 9:16 video for Instagram Reels or TikTok with ffmpeg on the person's computer — convert a finished video, turn photos into a slideshow, join clips, or put animated text on a colour or photo — check it, upload it with create_upload_link, and hand the post to social-pro-draft. Use when the person asks for a video, a reel, a TikTok video, a slideshow, clips joined, or a vertical version of a video.
---

# A vertical video, made on the person's computer

This skill turns what the person already has — a finished video, some photos, a few clips — into one vertical MP4,
checks it with `ffprobe`, uploads it with **`create_upload_link`**, and hands the post to `social-pro-draft`.

Two rules before anything else:

- **Run commands only with the person's OK.** Say what you are about to run and why. A video encode can take minutes
  and writes files to their disk.
- **Never download media or music.** Work with the files they point you at.

## 1. Check the tools

```bash
ffmpeg -version
ffprobe -version
```

If either is missing, stop and say so plainly; on macOS the usual fix is `brew install ffmpeg`. **Ask before
installing anything** — that is the person's decision, not yours.

### Text on video, and why it is not `drawtext`

`ffmpeg -hide_banner -filters | grep -w drawtext` tells you whether this build has the `drawtext` filter. Since January
2026 the Homebrew `ffmpeg` formula ships **without it** (it moved to `ffmpeg-full`, which may compile from source), so on
most Macs there is no `drawtext`. The normal path here draws the text into a **transparent PNG** and overlays that on
the video — it needs no ffmpeg text support and works with any build (recipe D). If this build does have `drawtext`,
you may use it instead; the overlay path is what this skill was tested with.

## 2. The target

- **MP4**, **H.264** (`libx264`) in **`yuv420p`**, **AAC** audio, **1080×1920** (9:16), **30 fps**,
  `-movflags +faststart` so it starts playing before it has all arrived.
- At least **3 seconds**. At most the `max_video` that `create_upload_link` returns (**100 MB** by default).
- The shared output options for every recipe:

```bash
-c:v libx264 -crf 21 -preset medium -c:a aac -b:a 128k -movflags +faststart
```

**`yuv420p` is not automatic.** A JPEG or a full-range phone clip can still come out tagged `yuvj420p`, which some
players and platforms handle badly. Where the source is a photo or a full-range video, end the filter chain with
`scale=out_range=tv,format=yuv420p` (recipes B, C and D do; recipe A's tested command uses `format=yuv420p` — switch it
to `scale=out_range=tv,format=yuv420p` if that video came out full-range).

**CRF 20–23.** 21 is the default here. If the file is over `max_video`, raise it to 23 and encode again; only then
consider 26. Do not cut the video short to fit.

## 3. The recipes

Every command below was run on macOS 14.5 with **ffmpeg 8.1.2** and checked with `ffprobe`: 1080×1920, h264, yuv420p,
30/1, with an AAC track (a silent one where the source had no sound).

### A. A finished video → vertical

Fit the whole frame inside 1080×1920 and pad the rest with black — nothing is cropped:

```bash
ffmpeg -i input.mp4 \
  -vf "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black,fps=30,format=yuv420p" \
  -c:v libx264 -crf 21 -preset medium -profile:v high \
  -c:a aac -b:a 128k -ar 44100 -movflags +faststart out.mp4
```

If the video has **no sound**, give it a silent track (a video with no audio stream may be refused, so this avoids the
risk):

```bash
ffmpeg -i input.mp4 -f lavfi -i anullsrc=channel_layout=stereo:sample_rate=44100 \
  -vf "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black,fps=30,format=yuv420p" \
  -map 0:v -map 1:a -c:v libx264 -crf 21 -preset medium \
  -c:a aac -b:a 128k -shortest -movflags +faststart out.mp4
```

**A phone clip shot in HDR** (most recent iPhones record HDR by default) can look washed out after these commands,
because they make an ordinary (SDR) video and do not convert the colours. Check first:
`ffprobe -v error -select_streams v:0 -show_entries stream=color_transfer -of csv=p=0 input.mp4` — `arib-std-b67`
(HLG) or `smpte2084` (PQ) means HDR. Then compare the still (section 5) with the original; if it looks washed out, ask
the person for an SDR copy of the clip rather than guessing at a colour conversion.

Do they want it cropped to fill the screen instead of letterboxed? Replace `force_original_aspect_ratio=decrease` with
`increase` and swap `pad=…` for `crop=1080:1920`; say that the edges will be cut.

### B. Photos → a slideshow

Each photo is shown for N seconds (3 here), scaled to **fill** 9:16 and centre-cropped:

```bash
ffmpeg -loop 1 -t 3 -i photo1.jpg -loop 1 -t 3 -i photo2.jpg \
  -f lavfi -i anullsrc=channel_layout=stereo:sample_rate=44100 \
  -filter_complex "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=30[v0];[1:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=30[v1];[v0][v1]concat=n=2:v=1:a=0,scale=out_range=tv,format=yuv420p[v]" \
  -map "[v]" -map 2:a -c:v libx264 -crf 21 -preset medium \
  -c:a aac -b:a 128k -shortest -movflags +faststart out.mp4
```

For more photos, add `-loop 1 -t 3 -i photo3.jpg` and one `[2:v]…[v2]` chain, then `concat=n=3`. Two things change
with each extra photo: the silent track moves to the **last** input (`-map 3:a` for three photos, `-map 4:a` for four),
and every photo must use the same `-t`.

With a **cross-fade** instead of hard cuts (1 s fade, 3 s per photo → 5 s for two photos):

```bash
ffmpeg -loop 1 -t 3 -i photo1.jpg -loop 1 -t 3 -i photo2.jpg \
  -f lavfi -i anullsrc=channel_layout=stereo:sample_rate=44100 \
  -filter_complex "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=30,settb=AVTB[v0];[1:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=30,settb=AVTB[v1];[v0][v1]xfade=transition=fade:duration=1:offset=2,scale=out_range=tv,format=yuv420p[v]" \
  -map "[v]" -map 2:a -c:v libx264 -crf 21 -preset medium \
  -c:a aac -b:a 128k -shortest -movflags +faststart out.mp4
```

`offset` is "when the fade starts" = (photo length − fade). `settb=AVTB` is required: xfade refuses inputs with
different timebases.

### C. Join clips → one video

Clips rarely match: different sizes, frame rates, some with sound and some without. Normalise each one first, then
join without re-encoding the video again.

Normalise a clip that **has audio**:

```bash
ffmpeg -i clip1.mp4 \
  -vf "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,fps=30,scale=out_range=tv,format=yuv420p" \
  -c:v libx264 -crf 21 -preset medium -c:a aac -b:a 128k -ar 44100 -ac 2 \
  -movflags +faststart norm_1.mp4
```

Normalise a clip with **no audio** (a silent track is added):

```bash
ffmpeg -i clip2.mp4 -f lavfi -i anullsrc=channel_layout=stereo:sample_rate=44100 \
  -vf "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,fps=30,scale=out_range=tv,format=yuv420p" \
  -map 0:v -map 1:a -c:v libx264 -crf 21 -preset medium \
  -c:a aac -b:a 128k -ar 44100 -ac 2 -shortest -movflags +faststart norm_2.mp4
```

`ffprobe -v error -select_streams a -show_entries stream=index -of csv=p=0 clip.mp4` prints a line when the clip has
audio — use that to pick the right command.

Then join them, in order, without re-encoding:

```bash
printf "file '%s'\n" norm_1.mp4 norm_2.mp4 > concat.txt
ffmpeg -f concat -safe 0 -i concat.txt -c copy -movflags +faststart out.mp4
```

Every normalised file must have the same codecs, size, frame rate, sample rate and channel count — exactly what the two
commands above produce, which is why `-c copy` is safe.

### D. Animated text on a colour or a photo

**1. Find a font file** — use what the machine has, by full path; never download a font:

```bash
find /System/Library/Fonts /Library/Fonts ~/Library/Fonts -iname '*.ttf' 2>/dev/null | head
```

A good default on macOS: `/System/Library/Fonts/Supplemental/Arial.ttf`.

**2. Render the text into a transparent 1080×1920 PNG.** Try these in order and stop at the first that works:

a. Python can already import Pillow (`python3 -c "import PIL"`) — run the script below with `python3`.

b. `uv` is installed (`uv --version`) — nothing is installed globally; uv fetches Pillow into a throwaway
   environment. **This is what was tested here:**

```bash
uv run --no-project --with pillow python text_png.py "Your words here" title.png /System/Library/Fonts/Supplemental/Arial.ttf 96
```

   with `text_png.py` saved next to it:

```python
import sys
from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT, MARGIN = 1080, 1920, 100

text, out, font_path = sys.argv[1], sys.argv[2], sys.argv[3]
size = int(sys.argv[4]) if len(sys.argv) > 4 else 96
font = ImageFont.truetype(font_path, size)
image = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
draw = ImageDraw.Draw(image)

lines, line = [], ""
for word in text.split():
    trial = f"{line} {word}".strip()
    if draw.textlength(trial, font=font) <= WIDTH - 2 * MARGIN:
        line = trial
    else:
        if line:
            lines.append(line)
        line = word
if line:
    lines.append(line)

block, spacing = "\n".join(lines), int(size * 0.25)
left, top, right, bottom = draw.multiline_textbbox((0, 0), block, font=font, align="center", spacing=spacing)
draw.multiline_text(((WIDTH - (right - left)) / 2 - left, (HEIGHT - (bottom - top)) / 2 - top),
                    block, font=font, fill=(255, 255, 255, 255), align="center", spacing=spacing)
image.save(out)
```

c. macOS with Swift (it ships with the Command Line Tools Homebrew needs): `swift --version` says whether the compiler
   is there. **This path is untested here**: on the Mac this skill was written on, the Command Line Tools compiler and
   SDK disagree (`swiftlang-6.0.3.1.10` vs `…1.5`) and `swift text_png.swift` fails with "this SDK is not supported by
   the compiler". If `swift --version` works and a test render succeeds, use it:

```swift
// swift text_png.swift "Your words here" title.png /System/Library/Fonts/Supplemental/Arial.ttf 96
import AppKit
import CoreText

let args = CommandLine.arguments
guard args.count >= 4 else { exit(2) }
let (text, outPath, fontPath) = (args[1], args[2], args[3])
let size = args.count > 4 ? CGFloat(Double(args[4]) ?? 96) : 96

var font = NSFont.systemFont(ofSize: size)
let url = URL(fileURLWithPath: fontPath) as CFURL
CTFontManagerRegisterFontsForURL(url, .process, nil)
if let d = (CTFontManagerCreateFontDescriptorsFromURL(url) as? [CTFontDescriptor])?.first,
   let name = CTFontDescriptorCopyAttribute(d, kCTFontNameAttribute) as? String,
   let loaded = NSFont(name: name, size: size) { font = loaded }

guard let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: 1080, pixelsHigh: 1920,
                                 bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
                                 colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0) else { exit(1) }
NSGraphicsContext.saveGraphicsState()
NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
NSColor.clear.setFill()
NSRect(x: 0, y: 0, width: 1080, height: 1920).fill()
let paragraph = NSMutableParagraphStyle()
paragraph.alignment = .center
paragraph.lineSpacing = size * 0.25
let attrs: [NSAttributedString.Key: Any] = [.font: font, .foregroundColor: NSColor.white, .paragraphStyle: paragraph]
let box = NSSize(width: 880, height: .greatestFiniteMagnitude)
let measured = (text as NSString).boundingRect(with: box, options: [.usesLineFragmentOrigin, .usesFontLeading], attributes: attrs)
(text as NSString).draw(with: NSRect(x: 100, y: (1920 - measured.height) / 2, width: box.width, height: measured.height),
                        options: [.usesLineFragmentOrigin, .usesFontLeading], attributes: attrs)
NSGraphicsContext.restoreGraphicsState()
try rep.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: outPath))
```

d. None of them: say so, and mention `brew install ffmpeg-full` (it has `drawtext`); on an older macOS it compiles
   from source and can take a long time. Ask before installing.

**3. Overlay the PNG with a fade-in** — on a colour:

```bash
ffmpeg -f lavfi -i color=c=0x0b0906:size=1080x1920:rate=30:duration=6 \
  -loop 1 -t 6 -i title.png -f lavfi -i anullsrc=channel_layout=stereo:sample_rate=44100 \
  -filter_complex "[1:v]format=rgba,fade=in:st=0:d=1:alpha=1[t];[0:v][t]overlay=0:0,scale=out_range=tv,format=yuv420p[v]" \
  -map "[v]" -map 2:a -c:v libx264 -crf 21 -preset medium \
  -c:a aac -b:a 128k -t 6 -movflags +faststart out.mp4
```

or on a photo:

```bash
ffmpeg -loop 1 -t 6 -i photo.jpg -loop 1 -t 6 -i title.png \
  -f lavfi -i anullsrc=channel_layout=stereo:sample_rate=44100 \
  -filter_complex "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=30,scale=out_range=tv[bg];[1:v]format=rgba,fade=in:st=0:d=1:alpha=1[t];[bg][t]overlay=0:0,format=yuv420p[v]" \
  -map "[v]" -map 2:a -c:v libx264 -crf 21 -preset medium \
  -c:a aac -b:a 128k -t 6 -movflags +faststart out.mp4
```

`-t 6` on the **PNG input** is not optional: `-loop 1` makes the image endless, `overlay` repeats its last frame, and
without a limit the encode never finishes. Keep the output `-t` the same. `fade=in:st=0:d=1:alpha=1` fades the text
layer in over the first second; make `d` longer for a slower fade.

## 4. Sound and music

- **No audio at all?** Add a silent track, as recipes A and C show (`anullsrc` + `-shortest`). A video with no audio
  stream may be refused or handled badly by a platform; a silent track avoids that.
- **Replacing the sound with music?** Use only audio the person owns or has the rights to — their own recording, or a
  track they can show a licence for. **Never download music** or pull it from a streaming service, and never assume a
  track is free because it is popular.
- TikTok asks the person to confirm the **Music Usage Confirmation** on the approval page; that is their promise that
  they may use the track. Say so when they pick music.

## 5. Check it before uploading

```bash
ffprobe -v error \
  -show_entries stream=codec_name,width,height,r_frame_rate,pix_fmt \
  -show_entries format=duration,size -of default=nw=1 out.mp4
```

Read it back to the person: H.264 + AAC, **1080×1920**, **30/1**, **yuv420p**, duration ≥ 3 s, and size under
`max_video`. If anything is off, fix it before uploading rather than after.

Then look at one frame, so the video is not a black or frozen rectangle:

```bash
ffmpeg -y -v error -ss 1 -i out.mp4 -frames:v 1 still.png
```

Open `still.png` (or show it) and check the picture and any text are there. `-ss 1` seeks to 1 second, so a fade-in
has finished.

## 6. Upload it

Call **`create_upload_link`**. It returns:

- `upload_url` — one link for one file, good for an hour;
- `expires_at` — when it stops working;
- `curl` — the ready command for a shell;
- `max_video` and `max_image` — the caps right now (100 MB for video by default, 8 MB for an image).

**With a shell**, run the `curl` it gave you with the file's path:

```bash
curl --fail-with-body --upload-file out.mp4 "<upload_url>"
```

It prints JSON — `{"url": "https://social.odux.io/m/…", "contentType": "video/mp4", "size": 12345678}`. Take `url`
from that JSON; that is the hosted file to post. If `curl` fails, read the body: it says what was wrong (too large, not
an allowed type, link already used).

**Without a shell** (the person's machine has no terminal): give them `upload_url`, ask them to open it in a browser and
pick the file. The page shows the hosted URL when it is done, and says when it fails. When they say it is uploaded, find
it with **`list_media`** — the newest item with `contentType` `video/mp4` (and the size they mentioned) is theirs; use
that `url`.

The link works **once**, for **an hour**. If it expired, call `create_upload_link` again — that is normal, not an error.

## 7. Hand the post over

Do not create the post here. Use **`social-pro-draft`**:

- **Instagram** → `kind: "reel"`, `media: [<the hosted url>]`, the caption in their voice.
- **TikTok** → `platform: "tiktok"`, `kind: "reel"`, the same URL, caption at most 2,200 characters with hashtags at the
  end.

Never set the TikTok privacy, comments, Duet, Stitch or brand disclosure: the person chooses those on the approval page.
That skill then calls `request_approval` and gives the person the link.

## 8. What this cannot do yet

**AI-generated video is not supported.** There is no tool that turns a prompt into footage. If the person asks for it,
say so plainly: they can bring a video they made elsewhere (or an AI video they generated in another tool) and this
skill will make it vertical, check it and upload it. Do not promise a generator.

