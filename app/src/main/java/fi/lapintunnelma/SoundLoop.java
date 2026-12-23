package fi.lapintunnelma;

import android.content.Context;
import android.media.AudioAttributes;
import android.media.AudioFormat;
import android.media.AudioTrack;
import android.util.Log;

import java.io.DataInputStream;
import java.io.IOException;

/** Plays a WAV resource (48 kHz, stereo, 16-bit, 44-byte header) forever with no gap at the loop point. */
final class SoundLoop {
    private static final int RATE = 48000;
    private static final int WAV_HEADER = 44;

    private final Context context;
    private final int resource;
    private volatile boolean running = true;
    private volatile float volume;

    SoundLoop(Context context, int resource, float volume) {
        this.context = context.getApplicationContext();
        this.resource = resource;
        this.volume = volume;
        new Thread(this::run, "sound").start();
    }

    void setVolume(float value) {
        volume = value;
    }

    void stop() {
        running = false;
    }

    private void run() {
        byte[] pcm;
        try (DataInputStream in = new DataInputStream(
                context.getResources().openRawResource(resource))) {
            pcm = new byte[in.available() - WAV_HEADER];
            in.readFully(new byte[WAV_HEADER]);
            in.readFully(pcm);
        } catch (IOException e) {
            Log.e("LapinTunnelma", "Cannot read sound", e);
            return;
        }

        int min = AudioTrack.getMinBufferSize(
                RATE, AudioFormat.CHANNEL_OUT_STEREO, AudioFormat.ENCODING_PCM_16BIT);
        AudioTrack track = new AudioTrack.Builder()
                .setAudioAttributes(new AudioAttributes.Builder()
                        .setUsage(AudioAttributes.USAGE_MEDIA)
                        .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC)
                        .build())
                .setAudioFormat(new AudioFormat.Builder()
                        .setSampleRate(RATE)
                        .setChannelMask(AudioFormat.CHANNEL_OUT_STEREO)
                        .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                        .build())
                .setBufferSizeInBytes(Math.max(min, RATE))
                .setTransferMode(AudioTrack.MODE_STREAM)
                .build();
        try {
            track.play();
            int at = 0;
            while (running) {
                track.setVolume(volume);
                int written = track.write(pcm, at, Math.min(9600, pcm.length - at));
                if (written < 0) {
                    Log.e("LapinTunnelma", "Sound stopped, code " + written);
                    break;
                }
                at = (at + written) % pcm.length;
            }
            track.pause();
            track.flush();
        } finally {
            track.release();
        }
    }
}
