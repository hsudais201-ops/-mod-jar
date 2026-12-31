# FlameCapture

FlameCapture is a client-side Fabric mod for recording Minecraft Java gameplay to MP4 without OBS.

## Current build

- Minecraft: Java 1.21.11
- Loader: Fabric
- Java: 21
- Mod ID: `flamecapture`
- Current mod version: `0.2.0`
- Build: GitHub Actions workflow `.github/workflows/build-flamecapture.yml`

## Install

1. Install Fabric Loader for Minecraft 1.21.11.
2. Install Fabric API 0.139.4+1.21.11 or newer. The current build declares compatibility with Fabric Loader 0.18.2 or newer.
3. Download the `FlameCapture-Fabric-1.21.11.jar` artifact from the latest successful [Actions run](https://github.com/hsudais201-ops/-mod-jar/actions).
4. Put the JAR in the Minecraft instance's `mods` folder.
5. Install FFmpeg separately and make its executable available on PATH, or place it at `config/flamecapture/bin/ffmpeg` (Windows: `ffmpeg.exe`). You can also set an explicit path in `config/flamecapture.properties`.

## Controls

- **F8** — start or stop recording.
- **F9** — pause or resume recording.

Client commands:

- `/flamecapture start`
- `/flamecapture countdown <seconds>` (1–10)
- `/flamecapture cancel`
- `/flamecapture stop`
- `/flamecapture pause`
- `/flamecapture resume`
- `/flamecapture status`
- `/flamecapture preset low|balanced|high|ultra|native`
- `/flamecapture fps <15–120>`
- `/flamecapture bitrate <2–100>`
- `/flamecapture resolution <width> <height>`
- `/flamecapture native`

Videos are written to the Minecraft game directory's `flamecapture/` folder. FFmpeg diagnostic logs are kept beside the output video.

## Important limitations

This is an early recording implementation, not a fully validated creator suite.

- The mod captures rendered frames and pipes them to FFmpeg as H.264 MP4 video.
- The recorder uses the game's screenshot/readback path; high resolutions and high frame rates can create substantial GPU readback, memory-bandwidth, and CPU load.
- 4K at 120 FPS is a configurable target, **not a performance guarantee**. Actual results depend on the GPU, CPU, drivers, FFmpeg build, and Minecraft frame rate.
- Automatic hardware encoder selection is attempted, with software H.264 as a fallback.
- Audio capture/microphone mixing, webcam overlays, replay buffer, editing tools, and cross-device performance validation are not implemented/verified in this build.
- No claim is made that recording works on every graphics driver or platform until it has been tested in a live Minecraft client.

If another mod reports that it requires Java 22 while your launcher is using Java 21 (as C2ME did in the supplied screenshot), remove that incompatible mod or install a release built for your Java/Minecraft setup; this is separate from FlameCapture. Please report the Minecraft version, operating system, graphics hardware, and the `.ffmpeg.log` file if recording fails.
