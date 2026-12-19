"""Build the walkthrough from local media and a final-timeline SRT."""

import argparse
import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path

DECK = Path(__file__).resolve().parents[2] / "deck/AU-Voice-Assist.pptx"


def run(*args, cwd):
    subprocess.run(args, cwd=cwd, check=True)


def render(slides, work):
    if not slides:
        return
    run(
        "libreoffice",
        "-env:UserInstallation=" + (work / "profile").as_uri(),
        "--headless",
        "--convert-to",
        "pdf",
        "--outdir",
        work,
        DECK,
        cwd=work,
    )
    for page in slides:
        run(
            "pdftoppm",
            "-png",
            "-singlefile",
            "-scale-to",
            "1920",
            "-f",
            str(page),
            "-l",
            str(page),
            DECK.stem + ".pdf",
            f"slide{page}",
            cwd=work,
        )


def seconds(value):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError(f"Invalid time in seconds: {value}")
    return value


def edit(plan, output, work):
    spec = json.loads(plan.read_text(encoding="utf8"))
    cuts = spec["cuts"]
    if not cuts:
        raise ValueError("No cuts supplied")
    shutil.copyfile(plan.parent / spec["captions"], work / "captions.srt")
    args, filters, pairs, pages = [], [], [], set()
    index = 0
    for i, cut in enumerate(cuts):
        video = audio = index
        index += 1
        start = seconds(cut.get("in", 0))
        if "slide" in cut:
            page = cut["slide"]
            if type(page) is not int or not 1 <= page <= 14:
                raise ValueError("Expected slide 1 through 14")
            pages.add(page)
            length = seconds(cut["duration"])
            args.extend(
                [
                    "-loop",
                    "1",
                    "-framerate",
                    "30",
                    "-t",
                    str(length),
                    "-i",
                    f"slide{page}.png",
                ]
            )
            audio = index
            index += 1
            if "audio" in cut:
                args.extend(
                    [
                        "-ss",
                        str(start),
                        "-t",
                        str(length),
                        "-i",
                        plan.parent / cut["audio"],
                    ]
                )
            else:
                args.extend(
                    [
                        "-f",
                        "lavfi",
                        "-t",
                        str(length),
                        "-i",
                        "anullsrc=r=48000:cl=stereo",
                    ]
                )
        else:
            length = seconds(cut["out"]) - start
            media = plan.parent / cut["file"]
            duration = float(
                subprocess.check_output(
                    [
                        "ffprobe",
                        "-v",
                        "error",
                        "-show_entries",
                        "format=duration",
                        "-of",
                        "csv=p=0",
                        media,
                    ]
                )
            )
            if cut["out"] > duration + 0.04:
                raise ValueError(f"Cut exceeds {media} ({duration}s)")
            args.extend(["-ss", str(start), "-t", str(length), "-i", media])
        if length < 0.25:
            raise ValueError(f"Cut {i + 1} too short or reversed")
        filters.extend(
            [
                (
                    f"[{video}:v:0]setpts=PTS-STARTPTS,fps=30,"
                    "scale=1920:1080:force_original_aspect_ratio=decrease:force_divisible_by=2,"
                    "pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p,"
                    f"fade=in:d=0.1,fade=out:st={length - 0.1}:d=0.1[v{i}]"
                ),
                (
                    f"[{audio}:a:0]asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,"
                    f"apad,atrim=duration={length},afade=in:d=0.04,afade=out:st={length - 0.04}:d=0.04[a{i}]"
                ),
            ]
        )
        pairs.append(f"[v{i}][a{i}]")
    render(pages, work)
    filters.extend(
        [
            "".join(pairs) + f"concat=n={len(cuts)}:v=1:a=1[movie][sound]",
            "[movie]subtitles=captions.srt:force_style='FontSize=20,Outline=2,MarginV=22'[v]",
            "[sound]loudnorm=I=-16:TP=-1.5:LRA=11:print_format=summary[a]",
        ]
    )
    run(
        "ffmpeg",
        "-hide_banner",
        "-nostdin",
        "-n",
        *args,
        "-filter_complex",
        ";".join(filters),
        "-map",
        "[v]",
        "-map",
        "[a]",
        "-r",
        "30",
        "-c:v",
        "libx264",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-ar",
        "48000",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        "-f",
        "mp4",
        output,
        cwd=work,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        edit(args.plan.resolve(), args.output.resolve(), Path(tmp))
