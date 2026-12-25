package fi.lapintunnelma;

/**
 * One mood scene. To add a scene, put its files in res/raw, its name in strings.xml
 * and one line in ALL. All videos of a scene must be the same length, because changing
 * the variant carries on from the same moment.
 */
final class Scene {
    /** The rare video that comes at most once in 30 minutes: a bear should be a surprise. See VideoLoop. */
    static final int SELDOM = R.raw.snowfall_bear;

    /** Saved settings use this, so never change the id of a published scene. */
    final String id;
    final int name;
    final int[] videos;
    /** Names of the variants, or null when the scene has only one. */
    final int[] variants;
    /**
     * Videos of which one is played now and then instead of the normal one. May be empty. They must have the same
     * length and encoding settings as the normal one, and begin and end with the same pictures.
     */
    final int[] rare;

    private Scene(String id, int name, int[] videos, int[] variants, int... rare) {
        this.rare = rare;
        this.id = id;
        this.name = name;
        this.videos = videos;
        this.variants = variants;
    }

    static final Scene[] ALL = {
            new Scene("aurora", R.string.scene_aurora,
                    new int[]{R.raw.aurora_lake}, null),
            new Scene("fire", R.string.scene_fire,
                    new int[]{R.raw.fire_far}, null),
            new Scene("snowfall", R.string.scene_snowfall,
                    new int[]{R.raw.snowfall}, null,
                    R.raw.snowfall_hare, R.raw.snowfall_reindeer, R.raw.snowfall_fox, R.raw.snowfall_lynx, SELDOM),
    };
}
