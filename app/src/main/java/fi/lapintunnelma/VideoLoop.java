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

/**
 * Plays a video resource forever with no pause at the loop point. MediaPlayer empties and restarts its
 * decoder there, which shows as a jump. Here the first frame simply follows the last one: the decoder
 * never notices the end of the file, because the timestamps keep growing.
 * The file must have no sound track and must start with a key frame.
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

    private final Context context;
    private final int resource;
    private final Surface surface;
    private final int startMs;
    private final Handler handler;
    private final Listener listener;
    private final Thread thread;
    private volatile boolean running = true;
    private volatile int positionMs;

    // Used only by the video thread.
    private long offsetUs;
    private long firstUs;
    private long lastUs;
    private int frames;

    VideoLoop(Context context, int resource, Surface surface, int startMs, Handler handler,
              Listener listener) {
        this.context = context.getApplicationContext();
        this.resource = resource;
        this.surface = surface;
        this.startMs = startMs;
        this.handler = handler;
        this.listener = listener;
        positionMs = startMs;
        thread = new Thread(this::run, "video");
        thread.start();
    }

    /** Position in the file, so that another variant can carry on from the same moment. */
    int getPosition() {
        return positionMs;
    }

    /** Returns when the surface is free for the next video. */
    void stop() {
        running = false;
        try {
            thread.join(2000);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    private void run() {
        MediaExtractor file = new MediaExtractor();
        MediaCodec decoder = null;
        try {
            MediaFormat format = open(file);
            decoder = MediaCodec.createDecoderByType(format.getString(MediaFormat.KEY_MIME));
            decoder.configure(format, surface, null, 0);
            decoder.start();
            fillScreen(decoder);
            if (startMs > 0) file.seekTo(startMs * 1000L, MediaExtractor.SEEK_TO_PREVIOUS_SYNC);
            play(file, decoder, format.getLong(MediaFormat.KEY_DURATION));
        } catch (IOException | RuntimeException e) {
            if (running) {
                Log.e(TAG, "Cannot play video", e);
                handler.post(() -> listener.onVideoError(this));
            }
        } finally {
            if (decoder != null) decoder.release();
            file.release();
        }
    }

    private MediaFormat open(MediaExtractor file) throws IOException {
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

    private void play(MediaExtractor file, MediaCodec decoder, long durationUs) throws IOException {
        MediaCodec.BufferInfo frame = new MediaCodec.BufferInfo();
        boolean started = false;
        long clockNs = 0;
        while (running) {
            int in;
            while (running && (in = decoder.dequeueInputBuffer(0)) >= 0) feed(file, decoder, in);

            int out = decoder.dequeueOutputBuffer(frame, WAIT_US);
            if (out == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) fillScreen(decoder);
            if (out < 0) continue;

            long frameNs = frame.presentationTimeUs * 1000;
            long now = System.nanoTime();
            if (!started) clockNs = now + AHEAD_NS - frameNs;
            else if (now - clockNs - frameNs > LATE_NS) clockNs = now - frameNs;
            long due = clockNs + frameNs;
            long wait;
            while (running && (wait = due - AHEAD_NS - System.nanoTime()) > 0) {
                SystemClock.sleep(Math.min(wait / 1_000_000 + 1, 20));
            }
            if (!running) return;
            decoder.releaseOutputBuffer(out, due);
            positionMs = (int) (frame.presentationTimeUs % durationUs / 1000);
            if (!started) {
                started = true;
                handler.post(() -> listener.onVideoStarted(this));
            }
        }
    }

    /** Gives the decoder the next frame of the file. After the last frame comes the first one again. */
    private void feed(MediaExtractor file, MediaCodec decoder, int in) throws IOException {
        ByteBuffer buffer = decoder.getInputBuffer(in);
        if (buffer == null) throw new IOException("No input buffer");
        int size = file.readSampleData(buffer, 0);
        if (size < 0) {
            if (frames < 2) throw new IOException("Video is empty");
            long frameUs = Math.round((lastUs - firstUs) / (double) (frames - 1));
            file.seekTo(0, MediaExtractor.SEEK_TO_PREVIOUS_SYNC);
            size = file.readSampleData(buffer, 0);
            if (size < 0) throw new IOException("Cannot return to the start of the video");
            // The first frame of the file is shown one frame after the last one.
            offsetUs += lastUs + frameUs - file.getSampleTime();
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
}
