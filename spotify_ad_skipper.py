#!/usr/bin/env python3
"""Spotify Ad Skipper for macOS 🎵"""
from __future__ import annotations

import subprocess
import time
import sys

POLL_INTERVAL = 0.2
AD_POLL_INTERVAL = 0.3
QUIT_TIMEOUT = 5
LAUNCH_TIMEOUT = 15
READY_TIMEOUT = 15


def run_as(script: str, timeout: float = 3) -> tuple[str, int]:
    try:
        r = subprocess.run(["osascript", "-e", script],
                           capture_output=True, text=True, timeout=timeout)
        return r.stdout.strip(), r.returncode
    except subprocess.TimeoutExpired:
        return "", 1


def process_alive() -> bool:
    return subprocess.run(["pgrep", "-x", "Spotify"],
                          stdout=subprocess.DEVNULL).returncode == 0


def guarded(cmd: str) -> tuple[str, int]:
    return run_as(f'if application "Spotify" is running then\n'
                  f'tell application "Spotify" to {cmd}\nend if')


def current_track_id() -> str | None:
    out, code = guarded("return id of current track")
    return out if code == 0 and out else None


def is_ad_playing() -> bool:
    tid = current_track_id()
    return tid is not None and tid.startswith("spotify:ad:")


def quit_spotify() -> bool:
    subprocess.run(["pkill", "-x", "Spotify"], stderr=subprocess.DEVNULL)
    subprocess.run(["pkill", "-f", "Spotify Helper"], stderr=subprocess.DEVNULL)
    deadline = time.monotonic() + QUIT_TIMEOUT
    while time.monotonic() < deadline:
        if not process_alive():
            time.sleep(0.3)  # let macOS finish cleaning up
            return True
        time.sleep(0.1)
    subprocess.run(["pkill", "-9", "-x", "Spotify"], stderr=subprocess.DEVNULL)
    time.sleep(0.5)
    return not process_alive()


def launch_spotify() -> bool:
    subprocess.Popen(["open", "-g", "-a", "Spotify"],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    deadline = time.monotonic() + LAUNCH_TIMEOUT
    while time.monotonic() < deadline:
        if process_alive():
            return True
        time.sleep(0.2)
    return False


def wait_and_play() -> bool:
    deadline = time.monotonic() + READY_TIMEOUT
    while time.monotonic() < deadline:
        state, code = guarded("return player state as string")
        if code == 0 and state in ("paused", "playing", "stopped"):
            if state == "playing":
                return True
            guarded("play")
            time.sleep(0.5)
            state, _ = guarded("return player state as string")
            if state == "playing":
                return True
        time.sleep(0.3)
    return False


def main() -> None:
    print("Spotify Ad Skipper 🎵 — running (Ctrl+C to stop)\n")
    skipped = 0

    while True:
        try:
            if not process_alive():
                time.sleep(1)
                continue

            if is_ad_playing():
                skipped += 1
                print(f"Ad detected — restarting Spotify (#{skipped})")
                t0 = time.monotonic()

                if not quit_spotify():
                    print("  Couldn't quit Spotify, retrying...")
                    continue
                if not launch_spotify():
                    print("  Spotify failed to launch, retrying...")
                    continue
                if wait_and_play():
                    print(f"  Resumed in {time.monotonic() - t0:.2f}s\n")
                else:
                    print("  Launched, but couldn't start playback\n")

                time.sleep(AD_POLL_INTERVAL)
                continue

            time.sleep(POLL_INTERVAL)

        except KeyboardInterrupt:
            print(f"\nStopped. Ads skipped this session: {skipped}.\nHave a good day :D")
            sys.exit(0)
        except Exception as e:
            print(f"  error: {e}")
            time.sleep(1)


if __name__ == "__main__":
    main()
