# FlameCapture

**FlameCapture** is a client-side Fabric mod for recording Minecraft Java gameplay to MP4 from inside the game, without OBS or a desktop recording application.

## Current version

- Minecraft Java Edition **1.21.11**
- Fabric Loader **0.18.2 or newer**
- Fabric API **0.139.4+1.21.11**
- Java **21**
- Mod version **0.4.0**
- Mod ID: `flamecapture`

## Install

1. Install Fabric Loader for Minecraft 1.21.11.
2. Install Fabric API 0.139.4+1.21.11.
3. Download the `FlameCapture-Fabric-1.21.11.jar` artifact from the latest successful [GitHub Actions run](https://github.com/hsudais201-ops/-mod-jar/actions).
4. Put the JAR in the Minecraft instance's `mods` folder.
5. Install FFmpeg separately and make its executable available on PATH, or place it at `config/flamecapture/bin/ffmpeg` (Windows: `ffmpeg.exe`). You can also set an explicit path in `config/flamecapture.properties`.

The mod is client-side; the server does not need it.

## Controls

- **F8** — start or stop recording.
- **F9** — pause or resume recording.

Client commands:

- `/flamecapture start`
- `/flamecapture countdown <1..10>`
- `/flamecapture cancel`
- `/flamecapture stop`
- `/flamecapture status`
- `/flamecapture disk` — show output folder and available disk space.
- `/flamecapture pause`
- `/flamecapture resume`
- `/flamecapture preset low|balanced|high|ultra|native`
- `/flamecapture fps <15..120>`
- `/flamecapture bitrate <2..100>`
- `/flamecapture resolution <width> <height>`
- `/flamecapture native`
- `/flamecapture audio help` — show supported audio input formats.
- `/flamecapture audio off` — disable audio capture.
- `/flamecapture audio FORMAT:DEVICE` — configure audio for the next recording.

Videos are saved in the Minecraft game directory's `flamecapture/` folder. FFmpeg diagnostic logs are kept beside the output video.

## Features in 0.4.0

- Captures rendered gameplay frames and encodes MP4/H.264 through FFmpeg.
- Automatically checks available H.264 encoders and prefers supported hardware encoders, with libx264 fallback.
- Uses a bounded frame mailbox and background encoder thread to limit memory growth.
- Supports pause/resume, countdown, quality presets, configurable FPS, bitrate and output resolution.
- Stops safely on game resolution changes and low disk space.
- Includes disk-space diagnostics and FFmpeg failure-log hints.
- Adds optional FFmpeg AAC audio input capture, disabled by default.

## Optional audio setup

Audio is off by default. Examples: `/flamecapture audio pulse:@DEFAULT_MONITOR@` on many Linux PipeWire/PulseAudio systems, `/flamecapture audio wasapi:default` for Windows WASAPI loopback, `/flamecapture audio dshow:DEVICE` for a Windows microphone, or `/flamecapture audio avfoundation:DEVICE` on macOS. Game audio requires an OS loopback/monitor source; a normal microphone captures microphone input. Device names and permissions vary. Audio is encoded as AAC at 192 kbps. If FFmpeg cannot open the device, use `/flamecapture audio off` and inspect the `.ffmpeg.log` file.

## Important limitations

- FFmpeg is required and is not bundled or automatically installed.
- Audio capture is optional and requires a working FFmpeg input device. Configure an OS loopback/monitor device for game audio, or a microphone/input device for microphone capture.
- Replay buffer, webcam overlay, editing tools, and a graphical settings screen are not implemented.
- The mod captures the game's actual main framebuffer. Selecting 4K output does not make Minecraft render in 4K; genuine 4K detail requires a 3840x2160 game framebuffer.
- 4K at 120 FPS is a target, not a guarantee. The game must render at that rate and the device must sustain capture and encoding. Lower-end devices should start at 720p/1080p and 30/60 FPS.
- If capture falls behind, stale frames may be replaced or the latest frame repeated to maintain the output timing. This does not create new motion detail.
- GitHub Actions verifies compilation, unit tests, and JAR structure. A live Minecraft client test is still required to validate actual gameplay capture on each device and graphics setup.

## Suggested low-end settings

```text
/flamecapture preset low
/flamecapture native
/flamecapture fps 30
/flamecapture bitrate 8
```

The `native` command restores the game's framebuffer size. Presets apply to the next recording.
