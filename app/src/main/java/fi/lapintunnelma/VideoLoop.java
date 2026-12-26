package fi.lapintunnelma;

import android.content.Context;
import android.content.res.AssetFileDescriptor;
import android.media.MediaCodec;
import android.media.MediaExtractor;
import android.media.MediaFormat;
import android.os.Handler;
import android.os.SystemClock;
import android.util.Log;
import android.view.Surface;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * Plays a video resource forever with no pause at the loop point. MediaPlayer empties and restarts its
 * decoder there, which shows as a jump. Here the first frame simply follows the last one: the decoder
 * never notices the end of the file, because the timestamps keep growing.
 * The file must have no sound track and must start with a key frame.
 *
 * A scene may also have rare videos. Now and then one of them is played once instead of the normal one, in the
 * same way: its first frame follows the last frame of the normal video. One that cannot be played is left out,
 * and the others go on.
 */
final class VideoLoop {
    /** Both are called on the thread of the given handler. */
    interface Listener {
        void onVideoStarted(VideoLoop video);

        void onVideoError(VideoLoop video);
    }

    private static final String TAG = "LapinTunnelma";
    private static final long WAIT_US = 10_000;
    /** Frames are handed to the screen this much before their time. */
    private static final long AHEAD_NS = 20_000_000;
    /** When a frame is later than this, the clock is moved instead of hurrying to catch up. */
    private static final long LATE_NS = 50_000_000;

    // Shortest and longest wait for a rare video, in seconds. It then starts at the next loop point, up to 30 s
    // later: 3-5 minutes after the start, and 8-12 minutes after the last time. Debug builds do not wait for long.
    private static final int[] FIRST_WAIT = BuildConfig.DEBUG ? new int[]{15, 20} : new int[]{180, 270};
    private static final int[] NEXT_WAIT = BuildConfig.DEBUG ? new int[]{45, 50} : new int[]{480, 690};

    /** The same rare video is played at most this many times in a row. A debug build always takes another one. */
    private static final int MOST_IN_A_ROW = BuildConfig.DEBUG ? 1 : 2;

    /** Shortest time from one visit of Scene.SELDOM to the next: 30 minutes, 2 in a debug build. */
    private static final long SELDOM_WAIT_MS = (BuildConfig.DEBUG ? 2 : 30) * 60_000L;

    // The rare video played last, how many times in a row, and when Scene.SELDOM may come again. Remembered when
    // the scene changes, but not when the app is closed. Used only by the video thread, and there is one at a time.
    private static int lastRare;
    private static int timesInARow;
    private static long seldomAtMs;

    private final Context context;
    private final int resource;
    private final Surface surface;
    private final int startMs;
    private final Handler handler;
    private final Listener listener;
    private final PlaybackTask task = new PlaybackTask();
    private volatile int positionMs;

    // Used only by the video thread.
    private MediaExtractor normal;
    /** The rare videos that can still be used. */
    private final List<Integer> rareResources = new ArrayList<>();
    /** The same videos, opened, by resource. */
    private final Map<Integer, MediaExtractor> rare = new HashMap<>();
    /** The one of all these that is being played. */
    private MediaExtractor file;
    private final Visit visit = new Visit();
    private long rareAtMs;
    private long offsetUs;
    private long firstUs;
    private long lastUs;
    private int frames;

    /** rareVideos is empty when the scene has none. */
    VideoLoop(Context context, int resource, int[] rareVideos, Surface surface, int startMs,
              Handler handler, Listener listener) {
        this.context = context.getApplicationContext();
        this.resource = resource;
        for (int video : rareVideos) rareResources.add(video);
        this.surface = surface;
        this.startMs = startMs;
        this.handler = handler;
        this.listener = listener;
        positionMs = startMs;
        task.start(this::run);
    }

    /** Position in the file, so that another variant can carry on from the same moment. */
    int getPosition() {
        return positionMs;
    }

    /** The next task runs only after playFiles has released the old decoder. */
    void stop() {
        task.stop();
    }

    void awaitRelease() {
        if (!task.awaitRelease(2000)) Log.w(TAG, "Still releasing video after surface destruction");
    }

    private void run() {
        int fromMs = startMs;
        while (task.running()) {
            try {
                playFiles(fromMs);
            } catch (IOException | RuntimeException e) {
                if (!task.running()) return;
                if (visit.pending() == 0) {
                    Log.e(TAG, "Cannot play video", e);
                    handler.post(() -> listener.onVideoError(this));
                    return;
                }
                // Retry only when a visitor is still in flight.
                Log.w(TAG, "A rare video stopped the player, going on without it", e);
                rareResources.remove(Integer.valueOf(visit.pending()));
                visit.clear();
                fromMs = 0;
            }
        }
    }

    private void playFiles(int fromMs) throws IOException {
        MediaCodec decoder = null;
        normal = new MediaExtractor();
        file = normal;
        offsetUs = 0;
        frames = 0;
        try {
            MediaFormat format = open(normal, resource);
            openRare(format);
            if (!task.running()) return;
            decoder = MediaCodec.createDecoderByType(format.getString(MediaFormat.KEY_MIME));
            if (!task.running()) return;
            decoder.configure(format, surface, null, 0);
            if (!task.running()) return;
            decoder.start();
            if (!task.running()) return;
            fillScreen(decoder);
            if (fromMs > 0) normal.seekTo(fromMs * 1000L, MediaExtractor.SEEK_TO_PREVIOUS_SYNC);
            play(decoder, format.getLong(MediaFormat.KEY_DURATION));
        } finally {
            if (decoder != null) decoder.release();
            normal.release();
            closeRare();
        }
    }

    private MediaFormat open(MediaExtractor file, int resource) throws IOException {
        try (AssetFileDescriptor source = context.getResources().openRawResourceFd(resource)) {
            file.setDataSource(source.getFileDescriptor(), source.getStartOffset(), source.getLength());
        }
        for (int i = 0; i < file.getTrackCount(); i++) {
            MediaFormat format = file.getTrackFormat(i);
            String type = format.getString(MediaFormat.KEY_MIME);
            if (type != null && type.startsWith("video/")) {
                file.selectTrack(i);
                return format;
            }
        }
        throw new IOException("No video track");
    }

    private static void fillScreen(MediaCodec decoder) {
        decoder.setVideoScalingMode(MediaCodec.VIDEO_SCALING_MODE_SCALE_TO_FIT_WITH_CROPPING);
    }

    private void play(MediaCodec decoder, long durationUs) throws IOException {
        MediaCodec.BufferInfo frame = new MediaCodec.BufferInfo();
        boolean started = false;
        long clockNs = 0;
        while (task.running()) {
            int in;
            while (task.running() && (in = decoder.dequeueInputBuffer(0)) >= 0) feed(decoder, in);
            if (!task.running()) return;

            int out = decoder.dequeueOutputBuffer(frame, WAIT_US);
            if (!task.running()) return;
            if (out == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) fillScreen(decoder);
            if (out < 0) continue;

            long frameNs = frame.presentationTimeUs * 1000;
            long now = System.nanoTime();
            if (!started) clockNs = now + AHEAD_NS - frameNs;
            else if (now - clockNs - frameNs > LATE_NS) clockNs = now - frameNs;
            long due = clockNs + frameNs;
            long wait;
            while (task.running() && (wait = due - AHEAD_NS - System.nanoTime()) > 0) {
                SystemClock.sleep(Math.min(wait / 1_000_000 + 1, 20));
            }
            if (!task.running()) return;
            decoder.releaseOutputBuffer(out, due);
            visit.rendered(frame.presentationTimeUs);
            positionMs = (int) (frame.presentationTimeUs % durationUs / 1000);
            if (!started) {
                started = true;
                handler.post(() -> listener.onVideoStarted(this));
            }
        }
    }

    /** Gives the decoder the next frame of the file. After the last frame comes the first one of the next file. */
    private void feed(MediaCodec decoder, int in) throws IOException {
        ByteBuffer buffer = decoder.getInputBuffer(in);
        if (buffer == null) throw new IOException("No input buffer");
        try {
            readAndQueue(decoder, in, buffer);
        } catch (IOException | RuntimeException e) {
            // Normal extractor failures belong to the base clip even while a visit drains.
            if (file == normal && !(e instanceof MediaCodec.CodecException)) visit.clear();
            throw e;
        }
    }

    private void readAndQueue(MediaCodec decoder, int in, ByteBuffer buffer) throws IOException {
        int size = file.readSampleData(buffer, 0);
        if (size < 0) {
            if (frames < 2) throw new IOException("Video is empty");
            long frameUs = Math.round((lastUs - firstUs) / (double) (frames - 1));
            size = startNext(buffer);
            // The first frame of the file is shown one frame after the last one.
            offsetUs += lastUs + frameUs - file.getSampleTime();
            if (file == normal && visit.pending() != 0) {
                visit.returningToSnow(offsetUs + file.getSampleTime());
            }
            frames = 0;
        }
        long time = file.getSampleTime();
        // Frames are stored in decoding order, so the last one read is not always the last one shown.
        firstUs = frames == 0 ? time : Math.min(firstUs, time);
        lastUs = frames == 0 ? time : Math.max(lastUs, time);
        frames++;
        decoder.queueInputBuffer(in, 0, size, offsetUs + time, 0);
        file.advance();
    }

    /** Goes to the start of the next file, usually the same one again, and reads its first frame. */
    private int startNext(ByteBuffer buffer) throws IOException {
        int video = file == normal && SystemClock.elapsedRealtime() >= rareAtMs ? chooseRare() : 0;
        if (video != 0) {
            planRare(NEXT_WAIT);
            visit.start(video);
            file = rare.get(video);
            int size = readFirst(file, buffer);
            if (size >= 0) {
                Log.i(TAG, "Rare video " + context.getResources().getResourceEntryName(video));
                timesInARow = video == lastRare ? timesInARow + 1 : 1;
                lastRare = video;
                if (video == Scene.SELDOM) seldomAtMs = SystemClock.elapsedRealtime() + SELDOM_WAIT_MS;
                return size;
            }
            Log.w(TAG, "Cannot read a rare video");
            rare.remove(video).release();
            rareResources.remove(Integer.valueOf(video));
            visit.clear();
        }
        file = normal;
        int size = readFirst(normal, buffer);
        if (size < 0) throw new IOException("Cannot return to the start of the video");
        return size;
    }

    private static int readFirst(MediaExtractor file, ByteBuffer buffer) {
        file.seekTo(0, MediaExtractor.SEEK_TO_PREVIOUS_SYNC);
        return file.readSampleData(buffer, 0);
    }

    // ---- The rare videos ----

    /** Opened before they are needed. One is left out when the decoder would have to be set up again for it. */
    private void openRare(MediaFormat format) {
        for (int video : rareResources) {
            MediaExtractor one = new MediaExtractor();
            try {
                MediaFormat other = open(one, video);
                if (sameSetup(format, other)) {
                    // The decoder's buffers must have room for the largest frame of all files.
                    String key = MediaFormat.KEY_MAX_INPUT_SIZE;
                    if (format.containsKey(key) && other.containsKey(key)) {
                        format.setInteger(key, Math.max(format.getInteger(key), other.getInteger(key)));
                    }
                    rare.put(video, one);
                    continue;
                }
                Log.w(TAG, "A rare video has different settings");
            } catch (IOException | RuntimeException e) {
                Log.w(TAG, "Cannot open a rare video", e);
            }
            one.release();
        }
        planRare(FIRST_WAIT);
    }

    /**
     * Any of them, but not Scene.SELDOM too soon, and not the same one too many times in a row, unless it is the
     * only one. 0 when none may come now.
     */
    private int chooseRare() {
        List<Integer> choices = new ArrayList<>(rare.keySet());
        if (SystemClock.elapsedRealtime() < seldomAtMs) choices.remove(Integer.valueOf(Scene.SELDOM));
        if (choices.size() > 1 && timesInARow >= MOST_IN_A_ROW) choices.remove(Integer.valueOf(lastRare));
        return choices.isEmpty() ? 0 : choices.get((int) (Math.random() * choices.size()));
    }

    private static boolean sameSetup(MediaFormat a, MediaFormat b) {
        for (String key : new String[]{"csd-0", "csd-1"}) {
            ByteBuffer one = a.getByteBuffer(key);
            if (one == null || !one.equals(b.getByteBuffer(key))) return false;
        }
        return a.getString(MediaFormat.KEY_MIME).equals(b.getString(MediaFormat.KEY_MIME));
    }

    private void planRare(int[] seconds) {
        long span = (seconds[1] - seconds[0]) * 1000L;
        rareAtMs = SystemClock.elapsedRealtime() + seconds[0] * 1000L + (long) (Math.random() * span);
    }

    private void closeRare() {
        for (MediaExtractor one : rare.values()) one.release();
        rare.clear();
    }
}
