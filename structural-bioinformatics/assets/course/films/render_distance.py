"""Build the original distance dialogue using local eSpeak, librsvg and FFmpeg."""

import hashlib
import json
import subprocess
import tempfile
import wave
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parent
BASE = "distance-demo.fa"
FPS = 12
RATE = 22050
DIALOGUE = [
    ("شاگرد", "اگر ترتیب اسیدهای آمینه را بدانم، فاصلهٔ دو اتم را هم می‌دانم؟"),
    ("استاد", "توالی فقط ترتیب را می‌دهد. برای فاصله، جای دو اتم را در یک دستگاه مختصات بخوان."),
    (
        "استاد",
        "دو اتم فرضی داریم. اولی در مبدأ است. "
        "دومی سه آنگستروم به راست و چهار آنگستروم بالاتر است. ارتفاع هر دو در محور سوم صفر است.",
    ),
    (
        "شاگرد",
        "پس فاصلهٔ مستقیم همان وتر است. سه به توان دو، به اضافهٔ چهار به توان دو، "
        "می‌شود بیست و پنج. ریشه‌اش پنج آنگستروم است!",
    ),
    (
        "استاد",
        "دقیقاً. اگر هر دو اتم را ده آنگستروم به راست ببریم، "
        "اختلاف مختصات همان است. فاصله باز هم پنج است.",
    ),
    ("شاگرد", "پس با همین پنج آنگستروم می‌توانم بگویم این پروتئین به مولکول دیگری وصل می‌شود؟"),
    (
        "استاد",
        "این فاصله فقط یک سرنخ است. برای سنجیدن اتصال، باید در شرایط مشخص "
        "آزمایش اتصال انجام دهیم و نتیجه را با کنترل مقایسه کنیم.",
    ),
]
TITLES = [
    "ترتیب اسیدهای آمینه",
    "از توالی به مختصات",
    "دو اتم فرضی در یک صفحه",
    "فاصلهٔ مستقیم",
    "جابه‌جایی هر دو نقطه",
    "آیا فاصله، اتصال را نشان می‌دهد؟",
    "چگونه اتصال را بسنجیم؟",
]


def run(*args):
    subprocess.run(args, check=True)


def label(x, y, value, size=32, color="#f3f1dc"):
    return (
        f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
        f'text-anchor="middle" font-family="Vazirmatn, sans-serif">{escape(value)}</text>'
    )


def circle(x, y, r, color):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>'


def scene(i):
    mint, gold = "#74dec0", "#ffc678"
    body = label(480, 78, TITLES[i], 44)
    if i < 2:
        body += '<path d="M235 244H725" stroke="#647e88" stroke-width="8"/>'
        for x, residue in zip([240, 400, 560, 720], ["Ala", "Gly", "Ser", "Val"], strict=True):
            body += circle(x, 244, 52, mint) + label(x, 258, residue, 36, "#123036")
        body += label(480, 405, "N → C" if i == 0 else "A (x₁, y₁, z₁)     B (x₂, y₂, z₂)")
    elif i < 6:
        x = 290 if i == 4 else 200
        y = 360
        body += f'<path d="M{x} {y}h150v-200" fill="none" stroke="{mint}" stroke-width="4"/>'
        if i >= 3:
            body += f'<path d="M{x} {y}l150 -200" stroke="{gold}" stroke-width="6"/>'
        body += circle(x, y, 9, mint) + circle(x + 150, y - 200, 9, gold)
        body += label(x + 75, 398, "3 Å") + label(x + 192, 270, "4 Å")
        body += label(x - 30, y - 8, "A") + label(x + 150, 140, "B")
        values = ["A (0, 0, 0)", "B (3, 4, 0)"]
        if i == 4:
            values = ["A (10, 0, 0)", "B (13, 4, 0)"]
        if i in (3, 5):
            values = ["3² + 4² = 25", "d = 5 Å"]
        body += label(730, 245, values[0]) + label(730, 312, values[1], 36, gold)
    else:
        for x, name, dots in [(315, "نمونه", 4), (645, "کنترل", 0)]:
            body += (
                f'<path d="M{x - 55} 155v120q0 55 55 55t55 -55V155" '
                f'fill="#204758" stroke="{mint}" stroke-width="4"/>'
            )
            for n in range(dots):
                body += circle(x - 30 + n * 18, 273 + (n % 2) * 13, 6, gold)
            body += label(x, 392, name)
    body += label(480, 482, DIALOGUE[i][0], 25, mint)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="960" height="540">'
        '<rect width="960" height="540" fill="#112b37"/>' + body + "</svg>"
    )


def timestamp(frames):
    ms = round(frames * 1000 / FPS)
    return f"00:{ms // 60000:02}:{ms // 1000 % 60:02}.{ms % 1000:03}"


def artifact(path):
    return dict(
        path=path.name,
        bytes=path.stat().st_size,
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
    )


def build(tmp):
    cues, chapters, audio, playlist = [], [], bytearray(), []
    frame = 0
    for i, (role, line) in enumerate(DIALOGUE):
        wav = tmp / "speech.wav"
        run(
            "espeak",
            "-v",
            "fa",
            "-p",
            "43" if role == "استاد" else "62",
            "-s",
            "148" if role == "استاد" else "157",
            "-w",
            str(wav),
            line,
        )
        with wave.open(str(wav)) as speech:
            assert (speech.getframerate(), speech.getsampwidth(), speech.getnchannels()) == (
                RATE,
                2,
                1,
            )
            samples = speech.readframes(speech.getnframes())
        # Round up to an even frame count so every boundary is a whole PCM sample.
        frames = 2 * ((len(samples) * FPS // (4 * RATE)) + 3)
        audio.extend(samples.ljust(frames * RATE * 2 // FPS, b"\0"))
        chapters.append(dict(time=frame / FPS, label_fa=TITLES[i]))
        cues.append(f"{timestamp(frame)} --> {timestamp(frame + frames)}\n{role}: {line}")
        frame += frames
        svg, png = tmp / "scene.svg", tmp / f"{i}.png"
        svg.write_text(scene(i))
        run("rsvg-convert", "-o", str(png), str(svg))
        clip = tmp / f"{i}.mp4"
        run(
            "ffmpeg",
            "-loglevel",
            "error",
            "-loop",
            "1",
            "-framerate",
            str(FPS),
            "-i",
            str(png),
            "-frames:v",
            str(frames),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(clip),
        )
        playlist.append(f"file '{clip.name}'")
    tracks = tmp / "scenes.txt"
    tracks.write_text("\n".join(playlist))
    narration = tmp / "narration.wav"
    with wave.open(str(narration), "wb") as wav:
        wav.setparams((1, 2, RATE, 0, "NONE", ""))
        wav.writeframes(audio)
    captions, video = OUT / f"{BASE}.vtt", OUT / f"{BASE}.mp4"
    captions.write_text("WEBVTT\n\n" + "\n\n".join(cues) + "\n")
    run(
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        "-f",
        "concat",
        "-i",
        str(tracks),
        "-i",
        str(narration),
        "-i",
        str(captions),
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-c:s",
        "mov_text",
        "-metadata:s:a:0",
        "language=fas",
        "-metadata:s:s:0",
        "language=fas",
        "-movflags",
        "+faststart",
        str(video),
    )
    record = dict(
        id="distance-demo",
        title_fa="از توالی تا سنجش اتصال",
        source="../../../docs/course/session-01.fa.md#مثال-آموزشی",
        graphics="Original diagrams; hypothetical coordinates, illustrative assay.",
        video=artifact(video),
        captions=artifact(captions),
        duration_seconds=frame / FPS,
        transcript_fa=[f"{r}: {s}" for r, s in DIALOGUE],
        chapters=chapters,
        render=dict(
            engine="eSpeak Persian (fa), librsvg, FFmpeg",
            fps=FPS,
            resolution=[960, 540],
            script=Path(__file__).name,
        ),
    )
    (OUT / f"{BASE}.record.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n"
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        build(Path(temp))
