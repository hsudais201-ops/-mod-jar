from pathlib import Path
import re

root = Path("FlameCapture")
if not root.exists():
    root = Path("flamecapture-src/FlameCapture")
base = root / "src/main/java/dev/flamelabs/flamecapture"

# FFmpeg encoder listing: redirect to a file so a full stdout pipe cannot deadlock waitFor().
p = base / "recording/FfmpegLocator.java"
s = p.read_text()
pattern = r'(?ms)^\s*Process process = new ProcessBuilder\(ffmpeg, "-hide_banner", "-encoders"\).*?^\s*String encoders = new String\(output, java\.nio\.charset\.StandardCharsets\.UTF_8\);'
replacement = """        Path encoderListing = Files.createTempFile("flamecapture-ffmpeg-encoders-", ".txt");
        String encoders;
        try {
            Process process = new ProcessBuilder(ffmpeg, "-hide_banner", "-encoders")
                    .redirectErrorStream(true)
                    .redirectOutput(encoderListing.toFile())
                    .start();
            if (!process.waitFor(5, TimeUnit.SECONDS)) {
                process.destroyForcibly();
                process.waitFor(2, TimeUnit.SECONDS);
                throw new IOException("Timed out while checking available FFmpeg encoders.");
            }
            if (process.exitValue() != 0) {
                throw new IOException("FFmpeg could not list its available encoders.");
            }
            encoders = Files.readString(encoderListing, java.nio.charset.StandardCharsets.UTF_8);
        } finally {
            Files.deleteIfExists(encoderListing);
        }"""
s, n = re.subn(pattern, replacement, s, count=1)
if n != 1:
    raise SystemExit("FFmpeg encoder listing patch did not match exactly once")
old = """        boolean finished = process.waitFor(6, TimeUnit.SECONDS);
        if (!finished) {
            process.destroyForcibly();
            return false;
        }
        return process.exitValue() == 0;"""
new = """        try {
            boolean finished = process.waitFor(6, TimeUnit.SECONDS);
            if (!finished) {
                process.destroyForcibly();
                process.waitFor(2, TimeUnit.SECONDS);
                return false;
            }
            return process.exitValue() == 0;
        } catch (InterruptedException interrupted) {
            process.destroyForcibly();
            Thread.currentThread().interrupt();
            throw interrupted;
        } finally {
            if (process.isAlive()) process.destroyForcibly();
        }"""
if old not in s:
    raise SystemExit("FFmpeg encoder probe block did not match")
s = s.replace(old, new, 1)
p.write_text(s)

# Session lifecycle, low-disk safety, stop reason, and FFmpeg log diagnostics.
p = base / "recording/RecordingSession.java"
s = p.read_text()
s = s.replace("""    private final CountDownLatch finished = new CountDownLatch(1);

    private volatile boolean acceptingFrames = true;""", """    private final CountDownLatch finished = new CountDownLatch(1);
    private final AtomicReference<String> stopReason = new AtomicReference<>("");

    private volatile boolean acceptingFrames = true;""", 1)
s = s.replace("""    private Process process;
    private OutputStream encoderInput;""", """    private Process process;
    private Path logFile;
    private OutputStream encoderInput;""", 1)
s = s.replace("""        Path logFile = outputFile.resolveSibling(outputFile.getFileName() + ".ffmpeg.log");
        List<String> command = buildCommand();""", """        logFile = outputFile.resolveSibling(outputFile.getFileName() + ".ffmpeg.log");
        List<String> command = buildCommand();""", 1)
s = s.replace("""    public void requestStop(String reason) {
        acceptingFrames = false;
        stopRequested = true;
    }
""", """    public void requestStop(String reason) {
        if (reason != null && !reason.isBlank()) stopReason.compareAndSet("", reason.trim());
        acceptingFrames = false;
        stopRequested = true;
    }

    /** Emergency shutdown to unblock a stuck encoder pipe. */
    public void forceStop() {
        acceptingFrames = false;
        stopRequested = true;
        Process current = process;
        if (current != null && current.isAlive()) current.destroyForcibly();
    }

    public String stopReason() {
        return stopReason.get();
    }
""", 1)
s = s.replace("""        boolean wasPaused = false;

        try {
            while (true) {""", """        boolean wasPaused = false;
        long lastDiskCheck = System.nanoTime();

        try {
            while (true) {
                long now = System.nanoTime();
                if (!stopRequested && now - lastDiskCheck >= TimeUnit.SECONDS.toNanos(5)) {
                    lastDiskCheck = now;
                    try {
                        if (Files.getFileStore(outputFile.getParent()).getUsableSpace() < 256L * 1024L * 1024L) {
                            requestStop("Recording stopped automatically because less than 256 MB of disk space remains.");
                        }
                    } catch (IOException ignored) {
                        // A transient disk query failure must not interrupt recording.
                    }
                }""", 1)
s = s.replace("""failure = new IOException("FFmpeg did not finish the MP4 in time; check the FFmpeg log next to the video.");""", """failure = new IOException("FFmpeg did not finish the MP4 in time. " + logHint());""", 1)
s = s.replace("""failure = new IOException("FFmpeg exited with code " + process.exitValue() + ". Check the FFmpeg log next to the video.");""", """failure = new IOException("FFmpeg exited with code " + process.exitValue() + ". " + logHint() + logTail());""", 1)
s = s.replace("""            } catch (InterruptedException interruptedException) {
                Thread.currentThread().interrupt();
                if (failure == null) {
                    failure = interruptedException;
                }
            }

            if (failure == null && !Files.isRegularFile(outputFile)) {""", """            } catch (InterruptedException interruptedException) {
                Thread.currentThread().interrupt();
                if (process != null && process.isAlive()) process.destroyForcibly();
                if (failure == null) failure = interruptedException;
            }

            if (failure == null && !Files.isRegularFile(outputFile)) {""", 1)
s = s.replace("""    private static String safeMessage(Throwable throwable) {""", """    private String logHint() {
        return logFile == null ? "FFmpeg log is unavailable." : "FFmpeg log: " + logFile.toAbsolutePath();
    }

    private String logTail() {
        if (logFile == null || !Files.isRegularFile(logFile)) return "";
        try {
            List<String> lines = Files.readAllLines(logFile);
            int start = Math.max(0, lines.size() - 12);
            String tail = String.join("\\\\n", lines.subList(start, lines.size())).trim();
            return tail.isEmpty() ? "" : "\\\\nFFmpeg output:\\\\n" + tail;
        } catch (IOException ignored) {
            return "";
        }
    }

    private static String safeMessage(Throwable throwable) {""", 1)
p.write_text(s)

# Disk-space preflight and /flamecapture disk diagnostic.
p = base / "recording/RecordingManager.java"
s = p.read_text()
s = s.replace("""        Path gameDirectory = client.gameDirectory.toPath();
        CaptureConfig.load(gameDirectory);""", """        Path gameDirectory = client.gameDirectory.toPath();
        Path outputDirectory = gameDirectory.resolve("flamecapture");
        try {
            Files.createDirectories(outputDirectory);
            long free = Files.getFileStore(outputDirectory).getUsableSpace();
            if (free < 512L * 1024L * 1024L) return "Not enough disk space. Keep at least 512 MB free before recording.";
        } catch (IOException exception) {
            return "Cannot check recording storage: " + safeMessage(exception);
        }
        CaptureConfig.load(gameDirectory);""", 1)
s = s.replace("""        Path outputDirectory = gameDirectory.resolve("flamecapture");
        Path output = outputDirectory.resolve""", """        Path output = outputDirectory.resolve""", 1)
s = s.replace("""        if (current != null) {
            current.awaitFinished(15, TimeUnit.SECONDS);
        }
        if (preparing != null && preparing.isAlive()) {""", """        if (current != null && !current.awaitFinished(15, TimeUnit.SECONDS)) {
            current.forceStop();
            current.awaitFinished(3, TimeUnit.SECONDS);
        }
        if (preparing != null && preparing.isAlive()) {""", 1)
insert = """    public static synchronized String diskStatus() {
        try {
            Path directory = Minecraft.getInstance().gameDirectory.toPath().resolve("flamecapture");
            Files.createDirectories(directory);
            var store = Files.getFileStore(directory);
            return "Recording folder: " + directory.toAbsolutePath()
                    + "; free: " + formatBytes(store.getUsableSpace())
                    + " of " + formatBytes(store.getTotalSpace());
        } catch (IOException exception) {
            return "Could not read disk space: " + safeMessage(exception);
        }
    }

    private static String formatBytes(long bytes) {
        if (bytes >= 1024L * 1024L * 1024L) {
            return String.format(java.util.Locale.ROOT, "%.2f GB", bytes / (1024.0 * 1024.0 * 1024.0));
        }
        return String.format(java.util.Locale.ROOT, "%.0f MB", bytes / (1024.0 * 1024.0));
    }

"""
if "public static synchronized String diskStatus()" not in s:
    s = s.replace("    public static synchronized String status() {", insert + "    public static synchronized String status() {", 1)
p.write_text(s)

p = base / "FlameCaptureClient.java"
s = p.read_text()
needle = """                        .then(ClientCommandManager.literal("status")
                                .executes(context -> respond(RecordingManager.status())))"""
replacement = needle + """
                        .then(ClientCommandManager.literal("disk")
                                .executes(context -> respond(RecordingManager.diskStatus())))"""
if 'literal("disk")' not in s:
    if needle not in s: raise SystemExit("Could not find status command for disk command insertion")
    s = s.replace(needle, replacement, 1)
p.write_text(s)


# Keep source metadata and user documentation aligned with the supported client profile.
props = root / "gradle.properties"
if props.exists():
    value = props.read_text()
    value = re.sub(r"(?m)^mod_version=.*$", "mod_version=0.3.0", value)
    props.write_text(value)
metadata = root / "src/main/resources/fabric.mod.json"
if metadata.exists():
    value = metadata.read_text()
    value = value.replace('"description": "A lightweight in-game Minecraft recorder with bounded asynchronous capture and hardware encoder detection."',
                          '"description": "Client-side Minecraft gameplay video recorder with bounded capture, FFmpeg encoding, and recording diagnostics."')
    metadata.write_text(value)
readme = root / "README.md"
if readme.exists():
    value = readme.read_text()
    value = value.replace("Fabric Loader **0.18.4 or newer**", "Fabric Loader **0.18.2 or newer**")
    value = value.replace("Fabric API **0.141.7+1.21.11**", "Fabric API **0.139.4+1.21.11**")
    value = value.replace("Install Fabric API 0.141.7+1.21.11.", "Install Fabric API 0.139.4+1.21.11.")
    value = value.replace("flamecapture-0.2.0.jar", "flamecapture-0.3.0.jar")
    value = value.replace("- /flamecapture start, /flamecapture stop, /flamecapture status",
                          "- /flamecapture start, /flamecapture stop, /flamecapture status, and /flamecapture disk (free-space diagnostics)")
    tick = chr(96)
    old_commands = "- " + tick + "/flamecapture start" + tick + ", " + tick + "/flamecapture stop" + tick + ", " + tick + "/flamecapture status" + tick
    new_commands = old_commands + ", and " + tick + "/flamecapture disk" + tick + " (free-space diagnostics)"
    value = value.replace(old_commands, new_commands)
    readme.write_text(value)

# Add focused unit tests for configuration validation and quality presets.
build = root / "build.gradle"
if build.exists():
    value = build.read_text()
    if "junit-jupiter" not in value:
        lines = value.splitlines()
        for index, line in enumerate(lines):
            if "modImplementation" in line and "fabric-api" in line:
                lines.insert(index + 1, '    testImplementation "org.junit.jupiter:junit-jupiter:5.11.4"')
                break
        value = "\n".join(lines) + "\n"
    if "junit-platform-launcher" not in value:
        lines = value.splitlines()
        for index, line in enumerate(lines):
            if "testImplementation" in line and "junit-jupiter" in line:
                lines.insert(index + 1, '    testRuntimeOnly "org.junit.platform:junit-platform-launcher:1.11.4"')
                break
        value = "\n".join(lines) + "\n"
    if "useJUnitPlatform()" not in value:
        value += "\n\ntest {\n    useJUnitPlatform()\n}\n"
    build.write_text(value)

test = root / "src/test/java/dev/flamelabs/flamecapture/recording/CaptureConfigTest.java"
test.parent.mkdir(parents=True, exist_ok=True)
test.write_text("""package dev.flamelabs.flamecapture.recording;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

import static org.junit.jupiter.api.Assertions.*;

class CaptureConfigTest {
    @TempDir Path tempDir;

    @Test
    void loadsSafeDefaults() {
        CaptureConfig.load(tempDir);
        assertEquals(60, CaptureConfig.fps());
        assertEquals(24, CaptureConfig.bitrateMbps());
        assertEquals(2, CaptureConfig.maxInflightCaptures());
    }

    @Test
    void clampsInvalidConfigurationValues() throws Exception {
        Path config = tempDir.resolve("config/flamecapture.properties");
        Files.createDirectories(config.getParent());
        Properties values = new Properties();
        values.setProperty("fps", "999");
        values.setProperty("bitrateMbps", "-4");
        values.setProperty("maxInflightCaptures", "20");
        try (var writer = Files.newBufferedWriter(config)) { values.store(writer, "test"); }
        CaptureConfig.load(tempDir);
        assertEquals(120, CaptureConfig.fps());
        assertEquals(2, CaptureConfig.bitrateMbps());
        assertEquals(3, CaptureConfig.maxInflightCaptures());
    }

    @Test
    void roundsOutputDimensionsDownToEvenValues() {
        CaptureConfig.load(tempDir);
        CaptureConfig.setOutputSize(1921, 1081);
        assertEquals(1920, CaptureConfig.outputWidth(800));
        assertEquals(1080, CaptureConfig.outputHeight(600));
    }

    @Test
    void qualityPresetsSetExpectedTargets() {
        CaptureConfig.load(tempDir);
        CaptureConfig.setPreset("low");
        assertEquals(30, CaptureConfig.fps());
        assertEquals(8, CaptureConfig.bitrateMbps());
        assertEquals(1280, CaptureConfig.outputWidth(1920));
        CaptureConfig.setPreset("ultra");
        assertEquals(120, CaptureConfig.fps());
        assertEquals(60, CaptureConfig.bitrateMbps());
        assertEquals(3840, CaptureConfig.outputWidth(1920));
    }

    @Test
    void rejectsInvalidResolution() {
        CaptureConfig.load(tempDir);
        assertThrows(IllegalArgumentException.class, () -> CaptureConfig.setOutputSize(0, 720));
    }
}
""")
changelog = root / "CHANGELOG.md"
if changelog.exists():
    value = changelog.read_text()
    if "## 0.3.0" not in value:
        value = value.replace("# Changelog\n", "# Changelog\n\n## 0.3.0\n\n- Fixed FFmpeg encoder-listing pipe deadlock and ensured timed-out probe processes are terminated.\n- Added recording disk-space preflight, low-space auto-stop, and /flamecapture disk.\n- Added forced encoder cleanup on client shutdown timeout and richer FFmpeg failure diagnostics.\n- Added automated configuration and preset unit tests.\n- Aligned metadata and documentation with the supported Fabric client versions.\n\n")
        changelog.write_text(value)


# Surface automatic stop causes in the final status and save notification.
manager = base / "recording/RecordingManager.java"
s = manager.read_text()
old_finish = """        Runnable task = () -> {
            synchronized (RecordingManager.class) {
                session = null;
                capturing = false;
                paused = false;
                finalizing = false;
                if (failure == null) {
                    lastStatus = "Saved: " + output.getFileName();
                } else {
                    lastStatus = "Recording failed: " + safeMessage(failure);
                }
            }
            if (!shuttingDown) {
                if (failure == null) {
                    tell(client, "Saved video: " + output.toAbsolutePath());
                } else {
                    tell(client, "Recording export failed: " + safeMessage(failure));
                }
            }
        };"""
new_finish = """        Runnable task = () -> {
            String stopReason = "";
            synchronized (RecordingManager.class) {
                if (session != null) stopReason = session.stopReason();
                session = null;
                capturing = false;
                paused = false;
                finalizing = false;
                if (failure == null) {
                    lastStatus = "Saved: " + output.getFileName()
                            + (stopReason.isBlank() ? "" : " (" + stopReason + ")");
                } else {
                    lastStatus = "Recording failed: " + safeMessage(failure);
                }
            }
            if (!shuttingDown) {
                if (failure == null) {
                    tell(client, "Saved video: " + output.toAbsolutePath()
                            + (stopReason.isBlank() ? "" : " (" + stopReason + ")"));
                } else {
                    tell(client, "Recording export failed: " + safeMessage(failure));
                }
            }
        };"""
if old_finish in s:
    s = s.replace(old_finish, new_finish, 1)
manager.write_text(s)

print("FlameCapture source repairs applied successfully.")
