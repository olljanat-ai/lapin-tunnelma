package fi.lapintunnelma;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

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

    /** SurfaceHolder requires rendering to have stopped before surfaceDestroyed returns. */
    void awaitRelease() {
        boolean interrupted = false;
        while (true) {
            try {
                finished.await();
                break;
            } catch (InterruptedException e) {
                interrupted = true;
            }
        }
        if (interrupted) Thread.currentThread().interrupt();
    }
}
