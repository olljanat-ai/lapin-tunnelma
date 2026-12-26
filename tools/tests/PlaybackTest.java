package fi.lapintunnelma;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

/** Run on the host JVM with assertions enabled. */
public final class PlaybackTest {
    public static void main(String[] args) throws InterruptedException {
        switchScenes();
        Visit visit = new Visit();
        assert visit.pending() == 0;
        visit.start(42);
        visit.rendered(29_966_667); // still draining the preceding normal loop
        assert visit.pending() == 42;
        visit.returningToSnow(60_000_000);
        visit.rendered(59_966_667);
        assert visit.pending() == 42;
        visit.rendered(60_000_000);
        assert visit.pending() == 0;
        visit.start(43);
        visit.rendered(90_000_000);
        assert visit.pending() == 43;
        visit.clear();
        assert visit.pending() == 0;
        visit.start(44);
        visit.returningToSnow(150_000_000);
        visit.rendered(150_033_333); // first normal frame dropped
        assert visit.pending() == 0;
    }

    private static void switchScenes() throws InterruptedException {
        PlaybackTask first = new PlaybackTask();
        PlaybackTask skipped = new PlaybackTask();
        PlaybackTask last = new PlaybackTask();
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        CountDownLatch finished = new CountDownLatch(1);
        AtomicBoolean stale = new AtomicBoolean();
        AtomicBoolean released = new AtomicBoolean();
        first.start(() -> {
            started.countDown();
            try {
                release.await();
                released.set(!first.running());
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });
        assert started.await(5, TimeUnit.SECONDS);
        first.stop();
        skipped.start(() -> stale.set(true));
        skipped.stop();
        last.start(() -> {
            if (released.get()) finished.countDown();
        });
        assert !first.awaitRelease(1);
        assert !skipped.awaitRelease(1);
        release.countDown();
        assert finished.await(5, TimeUnit.SECONDS);
        assert last.awaitRelease(5000);
        assert skipped.awaitRelease(5000);
        assert !stale.get();
    }
}
