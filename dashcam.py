"""Record short Veement V300 clips and upload a completed session to R2."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.request import ProxyHandler, build_opener
from uuid import uuid4


CAMERA = "192.168.169.1"
SESSION_NAME = re.compile(r"v300-\d{8}T\d{6}Z-[0-9a-f]{12}")
CLIP_NAME = re.compile(r"clip-\d{3}\.mp4")
BUCKET_NAME = re.compile(r"[a-z0-9][a-z0-9-]{1,61}[a-z0-9]")
PREFIX_COMPONENT = re.compile(r"[a-zA-Z0-9._-]+")


def require_tools(*names):
    missing = [name for name in names if not shutil.which(name)]
    if missing:
        raise RuntimeError(f"Install these tools or add them to PATH: {', '.join(missing)}")


def camera_command(command):
    opener = build_opener(ProxyHandler({}))
    with opener.open(f"http://{CAMERA}/app/{command}", timeout=3) as response:
        reply = json.load(response)
    if not isinstance(reply, dict) or reply.get("result") != 0:
        raise RuntimeError(f"Camera rejected {command}")


def capture(source, directory, seconds, segment_seconds, live):
    # The V300 negotiated both RTSP tracks in the working probe. Map only its video.
    options = ["-rtsp_transport", "tcp", "-timeout", "4000000"] if live else []
    subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", *options, "-i", str(source),
         "-t", str(seconds), "-map", "0:v:0", "-an", "-c:v", "copy",
         "-f", "segment", "-segment_time", str(segment_seconds),
         "-reset_timestamps", "1", "-segment_format_options", "movflags=+faststart",
         str(directory / "clip-%03d.mp4")],
        check=True, timeout=seconds + 15,
    )


def clip_duration(clip):
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_name,codec_type",
         "-of", "json", str(clip)],
        check=True, capture_output=True, text=True, timeout=10,
    )
    info = json.loads(result.stdout)
    if info.get("streams") != [{"codec_name": "h264", "codec_type": "video"}]:
        raise RuntimeError(f"{clip.name} must contain one H.264 video stream")
    duration = float(info.get("format", {}).get("duration", 0))
    if not duration > 0:
        raise RuntimeError(f"{clip.name} has no video duration")
    return duration


def session_clips(directory):
    clips = sorted(directory.iterdir())
    if not clips or any(
        not CLIP_NAME.fullmatch(clip.name) or clip.is_symlink() or not clip.is_file()
        for clip in clips
    ):
        raise RuntimeError(f"Expected only completed V300 clips in {directory}")
    return clips


def record(args):
    require_tools("ffmpeg", "ffprobe")
    source = args.input.expanduser().resolve() if args.input else None
    if source and not source.is_file():
        raise RuntimeError(f"Local input does not exist: {source}")
    root = args.output.expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    session = root / f"v300-{stamp}-{uuid4().hex[:12]}"
    pending = session.with_name(f".{session.name}.partial")
    pending.mkdir(mode=0o700)
    try:
        if source:
            capture(source, pending, args.seconds, args.segment_seconds, live=False)
        else:
            try:
                camera_command("enterrecorder")
                time.sleep(1.5)
                capture(f"rtsp://{CAMERA}", pending, args.seconds, args.segment_seconds, live=True)
            finally:
                try:
                    camera_command("exitrecorder")
                except (OSError, ValueError, RuntimeError) as error:
                    print(f"Could not confirm exitrecorder: {error}", file=sys.stderr)

        clips = session_clips(pending)
        duration = sum(clip_duration(clip) for clip in clips)
        if duration < args.seconds - 1:
            raise RuntimeError(f"Capture ended early after {duration:.1f} of {args.seconds} seconds")
        # Publish the directory only after FFmpeg closes and ffprobe checks each clip.
        pending.rename(session)
    finally:
        if pending.exists():
            print(f"Unfinished session kept at {pending}", file=sys.stderr)
    print(f"Recorded {len(clips)} clips ({duration:.1f} seconds)")
    print(session)


def digest(path):
    sha256 = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            sha256.update(chunk)
    return sha256.digest()


def transfer_object(wrangler, action, object_path, file_path, *options):
    subprocess.run(
        [wrangler, "r2", "object", action, object_path, "--remote", "--file", str(file_path),
         *options],
        check=True, timeout=120, stdin=subprocess.DEVNULL,
    )


def upload(args):
    require_tools(args.wrangler, "ffmpeg")
    if not BUCKET_NAME.fullmatch(args.bucket):
        raise RuntimeError("Supply an R2 bucket name with 3–63 lowercase letters, digits or hyphens")
    prefix_parts = args.prefix.split("/") if args.prefix else []
    if any(not PREFIX_COMPONENT.fullmatch(part) or part in (".", "..") for part in prefix_parts):
        raise RuntimeError("Use a prefix such as v300/bench with letters, digits, dots, underscores or hyphens")

    session = args.session.expanduser().resolve()
    if not SESSION_NAME.fullmatch(session.name) or not session.is_dir():
        raise RuntimeError("Supply the completed session directory printed by the record command")
    clips = session_clips(session)
    key_prefix = "/".join([*prefix_parts, session.name])
    if len(f"{key_prefix}/{clips[-1].name}") > 1024:
        raise RuntimeError("The R2 prefix is too long for the generated object keys")
    prefix = f"{args.bucket}/{key_prefix}"
    for clip in clips:
        transfer_object(args.wrangler, "put", f"{prefix}/{clip.name}", clip,
                        "--content-type", "video/mp4")

    sample = clips[0]
    sample_path = f"{prefix}/{sample.name}"
    with tempfile.TemporaryDirectory(prefix="v300-verify-") as tmp:
        downloaded = Path(tmp) / sample.name
        transfer_object(args.wrangler, "get", sample_path, downloaded)
        if digest(downloaded) != digest(sample):
            raise RuntimeError(f"Downloaded object did not match the local clip: {sample_path}")
        subprocess.run(
            ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(downloaded), "-f", "null", "-"],
            check=True, timeout=30,
        )
    print(f"Uploaded {len(clips)} clips to {prefix}/")
    print(f"Verified SHA-256 and playback by downloading {sample_path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    recorder = commands.add_parser("record", help="Capture card-free video to a local session")
    recorder.add_argument("--seconds", type=int, default=15, help="Capture duration, 2–90 seconds")
    recorder.add_argument("--segment-seconds", type=int, default=5, help="Approximate clip length")
    recorder.add_argument("--output", type=Path, default=Path.home() / "Movies" / "V300")
    recorder.add_argument("--input", type=Path, help="Replay a local H.264 video in place of the camera")
    uploader = commands.add_parser("upload", help="Copy an existing session to R2 and verify one clip")
    uploader.add_argument("session", type=Path)
    uploader.add_argument("--bucket", required=True, help="Existing private R2 bucket")
    uploader.add_argument("--prefix", default="v300", help="Object key prefix (default: v300)")
    uploader.add_argument("--wrangler", default="wrangler", help="Path to an installed Wrangler executable")
    args = parser.parse_args()
    if args.command == "record":
        if not 2 <= args.seconds <= 90:
            parser.error("--seconds must be between 2 and 90")
        if not 1 <= args.segment_seconds <= args.seconds:
            parser.error("--segment-seconds must be between 1 and --seconds")
    try:
        if args.command == "record":
            record(args)
        else:
            upload(args)
    except KeyboardInterrupt:
        print("Interrupted", file=sys.stderr)
        return 130
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        print(f"{args.command} failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
