from pathlib import Path
import json, re

root = Path("flamecapture-src/FlameCapture")
if not root.exists(): root = Path("FlameCapture")
base = root / "src/main/java/dev/flamelabs/flamecapture"

p = base / "recording/CaptureConfig.java"
s = p.read_text()
if "audioInput()" not in s:
    s = s.replace('VALUES.setProperty("maxInflightCaptures", "2");',
        'VALUES.setProperty("maxInflightCaptures", "2");\n        VALUES.setProperty("audioInput", "none");\n        VALUES.setProperty("audioBitrateKbps", "192");', 1)
    s = s.replace('setIntInRange("maxInflightCaptures", 2, 1, 3);',
        'setIntInRange("maxInflightCaptures", 2, 1, 3);\n        setIntInRange("audioBitrateKbps", 192, 96, 320);', 1)
    marker = "    public static synchronized String encoder() {"
    methods = """    public static synchronized String audioInput() {
        return VALUES.getProperty("audioInput", "none").trim();
    }
    public static synchronized int audioBitrateKbps() {
        return integer("audioBitrateKbps", 192);
    }
    public static synchronized void setAudioInput(String input) {
        String value = input == null ? "none" : input.trim();
        if (value.equalsIgnoreCase("off") || value.equalsIgnoreCase("none")) value = "none";
        if (!value.equals("none")) {
            int separator = value.indexOf(':');
            if (separator < 1 || separator == value.length() - 1)
                throw new IllegalArgumentException("Audio input must be none or FORMAT:DEVICE. See audio help.");
            String format = value.substring(0, separator).toLowerCase(java.util.Locale.ROOT);
            if (!java.util.Set.of("pulse", "alsa", "wasapi", "dshow", "avfoundation").contains(format))
                throw new IllegalArgumentException("Use pulse, alsa, wasapi, dshow, or avfoundation.");
            value = format + ":" + value.substring(separator + 1).trim();
            if (value.endsWith(":")) throw new IllegalArgumentException("Audio device name cannot be empty.");
        }
        VALUES.setProperty("audioInput", value);
        save();
    }

"""
    if marker not in s: raise SystemExit("CaptureConfig marker missing")
    p.write_text(s.replace(marker, methods + marker, 1))

p = base / "recording/RecordingSession.java"
s = p.read_text()
if "private final String audioInput;" not in s:
    s = s.replace("    private final int bitrateMbps;\n", "    private final int bitrateMbps;\n    private final String audioInput;\n    private final int audioBitrateKbps;\n", 1)
    s = s.replace("            int bitrateMbps,\n            int maxInflight,", "            int bitrateMbps,\n            String audioInput,\n            int audioBitrateKbps,\n            int maxInflight,", 1)
    s = s.replace("        this.bitrateMbps = bitrateMbps;\n", "        this.bitrateMbps = bitrateMbps;\n        this.audioInput = audioInput;\n        this.audioBitrateKbps = audioBitrateKbps;\n", 1)
    old = '                "-i", "pipe:0",\n                "-an"\n        ));'
    new = '''                "-i", "pipe:0"
        ));
        if (audioInput != null && !audioInput.equalsIgnoreCase("none")) {
            String[] audio = audioInput.split(":", 2);
            if (audio.length != 2 || audio[1].isBlank()) throw new IllegalArgumentException("Invalid audio input.");
            String format = audio[0].toLowerCase(java.util.Locale.ROOT);
            command.addAll(List.of("-thread_queue_size", "512", "-f", format));
            if (format.equals("wasapi")) command.addAll(List.of("-loopback", "1"));
            String device = format.equals("dshow") && !audio[1].startsWith("audio=") ? "audio=" + audio[1] : audio[1];
            command.addAll(List.of("-i", device, "-c:a", "aac", "-b:a", audioBitrateKbps + "k", "-ar", "48000", "-ac", "2"));
        } else {
            command.add("-an");
        }'''
    if old not in s: raise SystemExit("RecordingSession FFmpeg marker missing")
    p.write_text(s.replace(old, new, 1))
elif 'if (format.equals("wasapi"))' not in s:
    s = s.replace('            command.addAll(List.of("-thread_queue_size", "512", "-f", format));',
        '            command.addAll(List.of("-thread_queue_size", "512", "-f", format));\n            if (format.equals("wasapi")) command.addAll(List.of("-loopback", "1"));', 1)
    p.write_text(s)

p = base / "recording/RecordingManager.java"
s = p.read_text()
if "CaptureConfig.audioInput()" not in s:
    s = s.replace("outputWidth, outputHeight, fps, bitrate, maxInflight",
        "outputWidth, outputHeight, fps, bitrate, CaptureConfig.audioInput(), CaptureConfig.audioBitrateKbps(), maxInflight", 1)
    s = s.replace("            int bitrate,\n            int maxInflight", "            int bitrate,\n            String audioInput,\n            int audioBitrateKbps,\n            int maxInflight", 1)
    s = s.replace("                    bitrate,\n                    maxInflight,", "                    bitrate,\n                    audioInput,\n                    audioBitrateKbps,\n                    maxInflight,", 1)
    marker = "    public static synchronized String setBitrate(int bitrateMbps) {"
    method = """    public static synchronized String setAudioInput(String input) {
        if (capturing || starting || finalizing) return "Stop recording before changing audio input.";
        try {
            CaptureConfig.setAudioInput(input);
            return "Audio input set to " + CaptureConfig.audioInput() + ". Applies to the next recording.";
        } catch (IllegalArgumentException exception) { return exception.getMessage(); }
    }

"""
    if marker not in s: raise SystemExit("RecordingManager marker missing")
    p.write_text(s.replace(marker, method + marker, 1))

p = base / "FlameCaptureClient.java"
s = p.read_text()
if "StringArgumentType" not in s:
    s = s.replace("import com.mojang.brigadier.arguments.IntegerArgumentType;",
        "import com.mojang.brigadier.arguments.IntegerArgumentType;\nimport com.mojang.brigadier.arguments.StringArgumentType;", 1)
if 'literal("audio")' not in s:
    marker = '''                        .then(ClientCommandManager.literal("disk")
                                .executes(context -> respond(RecordingManager.diskStatus())))'''
    replacement = marker + '''
                        .then(ClientCommandManager.literal("audio")
                                .then(ClientCommandManager.literal("off")
                                        .executes(context -> respond(RecordingManager.setAudioInput("none"))))
                                .then(ClientCommandManager.literal("help")
                                        .executes(context -> respond("Use pulse:DEVICE, alsa:DEVICE, wasapi:DEVICE, dshow:DEVICE, or avfoundation:DEVICE. Select an OS loopback/monitor source for game audio.")))
                                .then(ClientCommandManager.argument("format_device", StringArgumentType.greedyString())
                                        .executes(context -> respond(RecordingManager.setAudioInput(
                                                StringArgumentType.getString(context, "format_device"))))))'''
    if marker not in s: raise SystemExit("Client command marker missing")
    p.write_text(s.replace(marker, replacement, 1))

p = root / "src/test/java/dev/flamelabs/flamecapture/recording/CaptureConfigTest.java"
s = p.read_text()
if "audioInputDefaultsToOff" not in s:
    tests = """
    @Test void audioInputDefaultsToOff() {
        CaptureConfig.load(tempDir);
        assertEquals("none", CaptureConfig.audioInput());
        assertEquals(192, CaptureConfig.audioBitrateKbps());
    }
    @Test void acceptsConfiguredLoopbackAudioInput() {
        CaptureConfig.load(tempDir);
        CaptureConfig.setAudioInput("pulse:@DEFAULT_MONITOR@");
        assertEquals("pulse:@DEFAULT_MONITOR@", CaptureConfig.audioInput());
    }
    @Test void rejectsMalformedAudioInput() {
        CaptureConfig.load(tempDir);
        assertThrows(IllegalArgumentException.class, () -> CaptureConfig.setAudioInput("unknown:device"));
        assertThrows(IllegalArgumentException.class, () -> CaptureConfig.setAudioInput("pulse:"));
    }
"""
    p.write_text(s.rsplit("}", 1)[0] + tests + "}\n")

p = root / "gradle.properties"
p.write_text(re.sub(r"(?m)^mod_version=.*$", "mod_version=0.4.0", p.read_text()))
p = root / "src/main/resources/fabric.mod.json"
if p.exists():
    data = json.loads(p.read_text())
    data["description"] = "Client-side Minecraft gameplay recorder with FFmpeg video encoding and optional audio input capture."
    p.write_text(json.dumps(data, indent=2) + "\n")

p = root / "README.md"
s = p.read_text()
s = s.replace("0.3.0", "0.4.0")
s = s.replace("No audio stream.", "Optional AAC audio capture is available when an FFmpeg input device is configured.")
s = s.replace("Game audio, microphone capture, replay buffer", "Replay buffer")
if "## Optional audio capture" not in s:
    s += """
## Optional audio capture

Audio is off by default. Configure a device before recording with /flamecapture audio FORMAT:DEVICE. Examples: pulse:@DEFAULT_MONITOR@ for many Linux PipeWire/PulseAudio setups, wasapi:default for Windows WASAPI loopback, dshow:DEVICE for a Windows microphone, or avfoundation:DEVICE on macOS. Game audio requires an OS loopback/monitor source; a normal microphone captures microphone input. Device names and permissions vary. Use /flamecapture audio off to disable it. Audio is AAC at 192 kbps.
"""
p.write_text(s)

p = root / "CHANGELOG.md"
s = p.read_text()
if "## 0.4.0" not in s:
    s = s.replace("# Changelog", "# Changelog\n\n## 0.4.0\n\n- Added optional FFmpeg AAC audio input capture.\n- Added audio device validation, off/help commands and regression tests.\n- Audio is disabled by default for compatibility.\n", 1)
p.write_text(s)
print("FlameCapture 0.4.0 optional audio support applied.")
