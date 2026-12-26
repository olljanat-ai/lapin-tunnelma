package fi.lapintunnelma;

/** A visitor can still be in the decoder after input has switched back to snow. */
final class Visit {
    private int resource;
    private long normalFromUs;

    void start(int video) {
        resource = video;
        normalFromUs = Long.MAX_VALUE;
    }

    void returningToSnow(long firstNormalUs) {
        normalFromUs = firstNormalUs;
    }

    void rendered(long timeUs) {
        if (timeUs >= normalFromUs) clear();
    }

    void clear() {
        resource = 0;
        normalFromUs = Long.MAX_VALUE;
    }

    int pending() {
        return resource;
    }
}
