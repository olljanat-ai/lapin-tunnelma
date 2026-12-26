package fi.lapintunnelma;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

/** Serialize codec ownership across scene changes and activity recreation. */
final class PlaybackTask {
    private static final ExecutorService VIDEO = Executors.newSingleThreadExecutor(r -> {
        Thread thread = new Thread(r, "video");
        thread.setDaemon(true);
        return thread;
    });

    private final CountDownLatch finished = new CountDownLatch(1);
    private volatile boolean stopped;

    void start(Runnable play) {
        VIDEO.execute(() -> {
            try {
                if (!stopped) play.run();
            } finally {
                finished.countDown();
            }
        });
    }

    boolean running() {
        return !stopped;
    }

    void stop() {
        stopped = true;
    }

    /** A wedged driver must not block Home indefinitely. Even after timeout the queue stays serial. */
    boolean awaitRelease(long timeoutMs) {
        try {
            return finished.await(timeoutMs, TimeUnit.MILLISECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return false;
        }
    }
}
