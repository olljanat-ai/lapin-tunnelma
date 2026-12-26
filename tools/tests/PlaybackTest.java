package fi.lapintunnelma;

/** Run on the host JVM with assertions enabled. */
public final class PlaybackTest {
    public static void main(String[] args) {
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
}
