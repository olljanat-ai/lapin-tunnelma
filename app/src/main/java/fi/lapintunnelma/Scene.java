package fi.lapintunnelma;

/**
 * One mood scene. To add a scene, put its files in res/raw, its name in strings.xml
 * and one line in ALL. All videos of a scene must be the same length, because changing
 * the variant carries on from the same moment.
 */
final class Scene {
    /** Saved settings use this, so never change the id of a published scene. */
    final String id;
    final int name;
    final int sound;
    final int[] videos;
    /** Names of the variants, or null when the scene has only one. */
    final int[] variants;
    /**
     * A video that is played now and then instead of the normal one, or 0. It must have the same length and
     * encoding settings, and begin and end with the same pictures.
     */
    final int rare;

    private Scene(String id, int name, int sound, int[] videos, int[] variants) {
        this(id, name, sound, videos, variants, 0);
    }

    private Scene(String id, int name, int sound, int[] videos, int[] variants, int rare) {
        this.rare = rare;
        this.id = id;
        this.name = name;
        this.sound = sound;
        this.videos = videos;
        this.variants = variants;
    }

    static final Scene[] ALL = {
            new Scene("aurora", R.string.scene_aurora, R.raw.wind,
                    new int[]{R.raw.aurora_lake}, null),
            new Scene("fire", R.string.scene_fire, R.raw.fire_crackle,
                    new int[]{R.raw.fire_far},
                    new int[]{R.string.fire_far}),
            new Scene("snowfall", R.string.scene_snowfall, R.raw.snow_hush,
                    new int[]{R.raw.snowfall}, null, R.raw.snowfall_hare),
    };
}
