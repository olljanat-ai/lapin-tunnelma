package fi.lapintunnelma;

import android.app.Activity;
import android.content.Context;
import android.content.SharedPreferences;
import android.content.pm.ActivityInfo;
import android.content.res.AssetFileDescriptor;
import android.graphics.Color;
import android.graphics.Rect;
import android.media.AudioManager;
import android.media.MediaPlayer;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.GestureDetector;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.SurfaceHolder;
import android.view.SurfaceView;
import android.view.View;
import android.view.ViewGroup.LayoutParams;
import android.view.WindowManager;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextClock;
import android.widget.TextView;

import java.io.IOException;

public class MainActivity extends Activity implements SurfaceHolder.Callback {
    private static final String TAG = "LapinTunnelma";
    private static final int[] VOLUMES = {0, 20, 40, 60, 80, 100};
    private static final int[] DIMS = {0, 20, 40, 60, 80};
    private static final int[] TIMERS = {0, 15, 30, 60, 90, 120};
    private static final int VOLUME = 0;
    private static final int DIM = 1;
    private static final int TIMER = 2;
    private static final int CLOCK = 3;
    private static final int ROWS = 4;
    private static final long CLOCK_MOVE_MS = 5 * 60 * 1000;

    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Runnable sleep = this::fadeOutAndExit;
    private final Runnable moveClock = this::moveClock;

    private SharedPreferences prefs;
    private AudioManager audio;
    private SurfaceHolder surface;
    private MediaPlayer player;
    private SoundLoop sound;

    private View dimmer;
    private View curtain;
    private TextClock clock;
    private TextView label;
    private LinearLayout menu;
    private final TextView[] rows = new TextView[ROWS];

    private int scene;
    private int variant;
    private int volume;
    private int dim;
    private int timer;
    private boolean clockOn;
    private int clockCorner;
    private int selectedRow;
    private boolean menuOpen;
    private boolean started;
    private boolean hasFocus;
    /** Null unless the build has PHONE_SUPPORT. */
    private GestureDetector touch;

    private final AudioManager.OnAudioFocusChangeListener focusListener = change -> {
        hasFocus = change == AudioManager.AUDIOFOCUS_GAIN;
        applyVolume();
    };

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        prefs = getPreferences(MODE_PRIVATE);
        audio = (AudioManager) getSystemService(Context.AUDIO_SERVICE);
        loadSettings();
        buildViews();
        applyDim();
        applyClock();
        if (BuildConfig.PHONE_SUPPORT) enablePhoneSupport();
        showHint();
    }

    private void loadSettings() {
        String saved = prefs.getString("scene", Scene.ALL[0].id);
        for (int i = 0; i < Scene.ALL.length; i++) {
            if (Scene.ALL[i].id.equals(saved)) scene = i;
        }
        loadVariant();
        volume = clamp(prefs.getInt("volume", 3), VOLUMES.length);
        dim = clamp(prefs.getInt("dim", 0), DIMS.length);
        clockOn = prefs.getBoolean("clock", false);
    }

    private void loadVariant() {
        Scene now = Scene.ALL[scene];
        variant = clamp(prefs.getInt("variant_" + now.id, 0), now.videos.length);
    }

    private static int clamp(int value, int size) {
        return Math.max(0, Math.min(size - 1, value));
    }

    // ---- Views ----

    private void buildViews() {
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Color.BLACK);

        SurfaceView video = new SurfaceView(this);
        video.getHolder().addCallback(this);
        root.addView(video, fill());

        dimmer = new View(this);
        dimmer.setBackgroundColor(Color.BLACK);
        root.addView(dimmer, fill());

        clock = new TextClock(this);
        clock.setFormat24Hour("H.mm");
        clock.setFormat12Hour("H.mm");
        clock.setTextColor(0xB0FFFFFF);
        clock.setTextSize(40);
        clock.setShadowLayer(dp(4), 0, 0, Color.BLACK);
        root.addView(clock, corner(0));

        curtain = new View(this);
        curtain.setBackgroundColor(Color.BLACK);
        root.addView(curtain, fill());

        label = text(20);
        label.setGravity(Gravity.CENTER);
        label.setBackgroundColor(0xB0000000);
        label.setPadding(dp(24), dp(12), dp(24), dp(12));
        FrameLayout.LayoutParams labelAt = new FrameLayout.LayoutParams(
                LayoutParams.WRAP_CONTENT, LayoutParams.WRAP_CONTENT,
                Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL);
        labelAt.bottomMargin = dp(40);
        root.addView(label, labelAt);

        menu = new LinearLayout(this);
        menu.setOrientation(LinearLayout.VERTICAL);
        menu.setBackgroundColor(0xE0101820);
        menu.setPadding(dp(24), dp(27), dp(48), dp(27));
        menu.setGravity(Gravity.CENTER_VERTICAL);
        TextView title = text(26);
        title.setText(R.string.menu_title);
        title.setPadding(dp(16), 0, dp(16), dp(16));
        menu.addView(title);
        for (int i = 0; i < ROWS; i++) {
            rows[i] = text(20);
            rows[i].setPadding(dp(16), dp(12), dp(16), dp(12));
            menu.addView(rows[i], new LinearLayout.LayoutParams(
                    LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT));
        }
        TextView help = text(16);
        help.setTextColor(0xFFB8C4CC);
        help.setText(R.string.menu_help);
        help.setPadding(dp(16), dp(16), dp(16), 0);
        menu.addView(help);
        menu.setVisibility(View.GONE);
        root.addView(menu, new FrameLayout.LayoutParams(
                dp(400), LayoutParams.MATCH_PARENT, Gravity.END));

        setContentView(root);
    }

    private TextView text(int size) {
        TextView view = new TextView(this);
        view.setTextColor(Color.WHITE);
        view.setTextSize(size);
        return view;
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private static FrameLayout.LayoutParams fill() {
        return new FrameLayout.LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.MATCH_PARENT);
    }

    private FrameLayout.LayoutParams corner(int index) {
        int[] corners = {Gravity.TOP | Gravity.END, Gravity.BOTTOM | Gravity.END,
                Gravity.BOTTOM | Gravity.START, Gravity.TOP | Gravity.START};
        FrameLayout.LayoutParams at = new FrameLayout.LayoutParams(
                LayoutParams.WRAP_CONTENT, LayoutParams.WRAP_CONTENT, corners[index]);
        at.setMargins(dp(48), dp(27), dp(48), dp(27));
        return at;
    }

    // ---- Life cycle ----

    @Override
    @SuppressWarnings("deprecation")
    protected void onStart() {
        super.onStart();
        started = true;
        hasFocus = audio.requestAudioFocus(focusListener, AudioManager.STREAM_MUSIC,
                AudioManager.AUDIOFOCUS_GAIN) == AudioManager.AUDIOFOCUS_REQUEST_GRANTED;
        startSound();
    }

    @Override
    @SuppressWarnings("deprecation")
    protected void onStop() {
        started = false;
        stopSound();
        audio.abandonAudioFocus(focusListener);
        super.onStop();
    }

    @Override
    protected void onDestroy() {
        handler.removeCallbacksAndMessages(null);
        super.onDestroy();
    }

    @Override
    public void surfaceCreated(SurfaceHolder holder) {
        surface = holder;
        curtain.setAlpha(1f);
        playVideo(0);
    }

    @Override
    public void surfaceChanged(SurfaceHolder holder, int format, int width, int height) {
    }

    @Override
    public void surfaceDestroyed(SurfaceHolder holder) {
        surface = null;
        releasePlayer();
    }

    // ---- Remote control ----

    @Override
    public boolean onKeyDown(int key, KeyEvent event) {
        boolean first = event.getRepeatCount() == 0;
        switch (key) {
            case KeyEvent.KEYCODE_DPAD_LEFT:
            case KeyEvent.KEYCODE_DPAD_RIGHT:
                if (first) {
                    int step = key == KeyEvent.KEYCODE_DPAD_RIGHT ? 1 : -1;
                    if (menuOpen) changeSetting(step);
                    else changeScene(step);
                }
                return true;
            case KeyEvent.KEYCODE_DPAD_UP:
            case KeyEvent.KEYCODE_DPAD_DOWN:
                if (first) {
                    int step = key == KeyEvent.KEYCODE_DPAD_DOWN ? 1 : -1;
                    if (menuOpen) selectRow(step);
                    else changeVariant(step);
                }
                return true;
            case KeyEvent.KEYCODE_DPAD_CENTER:
            case KeyEvent.KEYCODE_ENTER:
            case KeyEvent.KEYCODE_MENU:
                if (first) setMenuOpen(!menuOpen);
                return true;
            case KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE:
                if (first) toggleMute();
                return true;
            case KeyEvent.KEYCODE_BACK:
                if (menuOpen) {
                    setMenuOpen(false);
                } else {
                    finish();
                }
                return true;
            default:
                return super.onKeyDown(key, event);
        }
    }

    // ---- Touch control, only in builds with PHONE_SUPPORT ----

    @SuppressWarnings("deprecation")
    private void enablePhoneSupport() {
        setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE);
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_FULLSCREEN
                | View.SYSTEM_UI_FLAG_LAYOUT_STABLE | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN);
        touch = new GestureDetector(this, new GestureDetector.SimpleOnGestureListener() {
            @Override
            public boolean onSingleTapUp(MotionEvent event) {
                tap((int) event.getX(), (int) event.getY());
                return true;
            }

            @Override
            public boolean onFling(MotionEvent from, MotionEvent to, float vx, float vy) {
                if (menuOpen) return false;
                if (Math.abs(vx) > Math.abs(vy)) changeScene(vx < 0 ? 1 : -1);
                else changeVariant(vy < 0 ? 1 : -1);
                return true;
            }
        });
        touch.setIsLongpressEnabled(false);
    }

    @Override
    public boolean onTouchEvent(MotionEvent event) {
        return touch != null ? touch.onTouchEvent(event) : super.onTouchEvent(event);
    }

    /** Opens the menu, or closes it when tapped outside. The two halves of a row are left and right. */
    private void tap(int x, int y) {
        if (!menuOpen || x < menu.getLeft()) {
            setMenuOpen(!menuOpen);
            return;
        }
        Rect area = new Rect();
        for (int i = 0; i < ROWS; i++) {
            if (rows[i].getGlobalVisibleRect(area) && area.contains(x, y)) {
                selectedRow = i;
                changeSetting(x < area.centerX() ? -1 : 1);
            }
        }
    }

    // ---- Actions ----

    private void changeScene(int step) {
        int count = Scene.ALL.length;
        scene = (scene + step + count) % count;
        prefs.edit().putString("scene", Scene.ALL[scene].id).apply();
        loadVariant();
        curtain.animate().cancel();
        curtain.setAlpha(1f);
        playVideo(0);
        startSound();
        showHint();
    }

    private void changeVariant(int step) {
        Scene now = Scene.ALL[scene];
        if (now.variants == null) {
            showHint();
            return;
        }
        variant = (variant + step + now.videos.length) % now.videos.length;
        prefs.edit().putInt("variant_" + now.id, variant).apply();
        int position = 0;
        if (player != null) {
            try {
                position = player.getCurrentPosition();
            } catch (IllegalStateException ignored) {
                // The previous video had not finished loading; start from the beginning.
            }
        }
        playVideo(position);
        show(getString(now.variants[variant]), 2500);
    }

    private void toggleMute() {
        volume = volume == 0 ? 3 : 0;
        prefs.edit().putInt("volume", volume).apply();
        applyVolume();
        drawMenu();
        show(getString(R.string.menu_volume) + ": " + value(VOLUME), 2500);
    }

    // ---- Settings menu ----

    private void setMenuOpen(boolean open) {
        menuOpen = open;
        menu.setVisibility(open ? View.VISIBLE : View.GONE);
        if (open) {
            label.animate().cancel();
            label.setAlpha(0f);
            drawMenu();
        }
    }

    private void selectRow(int step) {
        selectedRow = (selectedRow + step + ROWS) % ROWS;
        drawMenu();
    }

    private void changeSetting(int step) {
        switch (selectedRow) {
            case VOLUME:
                volume = clamp(volume + step, VOLUMES.length);
                prefs.edit().putInt("volume", volume).apply();
                applyVolume();
                break;
            case DIM:
                dim = clamp(dim + step, DIMS.length);
                prefs.edit().putInt("dim", dim).apply();
                applyDim();
                break;
            case TIMER:
                timer = clamp(timer + step, TIMERS.length);
                applyTimer();
                break;
            default:
                clockOn = !clockOn;
                prefs.edit().putBoolean("clock", clockOn).apply();
                applyClock();
                break;
        }
        drawMenu();
    }

    private void drawMenu() {
        int[] names = {R.string.menu_volume, R.string.menu_dim, R.string.menu_timer,
                R.string.menu_clock};
        for (int i = 0; i < ROWS; i++) {
            boolean selected = i == selectedRow;
            rows[i].setText(getString(names[i]) + ": " + value(i));
            rows[i].setBackgroundColor(selected ? 0xFFE8F4EE : Color.TRANSPARENT);
            rows[i].setTextColor(selected ? 0xFF101820 : Color.WHITE);
        }
    }

    private String value(int row) {
        switch (row) {
            case VOLUME:
                return volume == 0 ? getString(R.string.off)
                        : getString(R.string.percent, VOLUMES[volume]);
            case DIM:
                return dim == 0 ? getString(R.string.off)
                        : getString(R.string.percent, DIMS[dim]);
            case TIMER:
                return timer == 0 ? getString(R.string.off)
                        : getString(R.string.minutes, TIMERS[timer]);
            default:
                return getString(clockOn ? R.string.on : R.string.off);
        }
    }

    private void applyDim() {
        dimmer.setAlpha(DIMS[dim] / 100f);
    }

    private void applyClock() {
        clock.setVisibility(clockOn ? View.VISIBLE : View.GONE);
        handler.removeCallbacks(moveClock);
        if (clockOn) handler.postDelayed(moveClock, CLOCK_MOVE_MS);
    }

    /** The clock changes corner every few minutes so that it cannot burn into an OLED screen. */
    private void moveClock() {
        clockCorner = (clockCorner + 1) % 4;
        clock.setLayoutParams(corner(clockCorner));
        handler.postDelayed(moveClock, CLOCK_MOVE_MS);
    }

    private void applyTimer() {
        handler.removeCallbacks(sleep);
        if (timer > 0) handler.postDelayed(sleep, TIMERS[timer] * 60_000L);
    }

    private void fadeOutAndExit() {
        stopSound();
        curtain.animate().cancel();
        curtain.animate().alpha(1f).setDuration(4000).withEndAction(this::finish);
    }

    // ---- Sound ----

    private void startSound() {
        stopSound();
        if (started) sound = new SoundLoop(this, Scene.ALL[scene].sound, gain());
    }

    private void stopSound() {
        if (sound != null) {
            sound.stop();
            sound = null;
        }
    }

    private float gain() {
        float level = VOLUMES[volume] / 100f;
        return hasFocus ? level * level : 0f;
    }

    private void applyVolume() {
        if (sound != null) sound.setVolume(gain());
    }

    // ---- Video ----

    private void playVideo(int position) {
        releasePlayer();
        if (surface == null) return;
        MediaPlayer next = new MediaPlayer();
        player = next;
        try (AssetFileDescriptor file =
                     getResources().openRawResourceFd(Scene.ALL[scene].videos[variant])) {
            next.setDataSource(file.getFileDescriptor(), file.getStartOffset(), file.getLength());
            next.setDisplay(surface);
            next.setLooping(true);
            next.setOnErrorListener((mp, what, extra) -> {
                Log.e(TAG, "Video error " + what + "/" + extra);
                show(getString(R.string.video_error), 6000);
                return true;
            });
            next.setOnInfoListener((mp, what, extra) -> {
                if (what == MediaPlayer.MEDIA_INFO_VIDEO_RENDERING_START) liftCurtain(mp);
                return false;
            });
            next.setOnPreparedListener(mp -> {
                if (mp != player) return;
                mp.setVideoScalingMode(MediaPlayer.VIDEO_SCALING_MODE_SCALE_TO_FIT_WITH_CROPPING);
                if (position > 0) mp.seekTo(position);
                mp.start();
                // Some devices never report the first frame, so do not wait for it forever.
                handler.postDelayed(() -> liftCurtain(mp), 1500);
            });
            next.prepareAsync();
        } catch (IOException e) {
            Log.e(TAG, "Cannot open video", e);
            releasePlayer();
            show(getString(R.string.video_error), 6000);
        }
    }

    private void liftCurtain(MediaPlayer from) {
        if (from == player) curtain.animate().alpha(0f).setDuration(900);
    }

    private void releasePlayer() {
        if (player != null) {
            player.release();
            player = null;
        }
    }

    // ---- Messages ----

    private void showHint() {
        Scene now = Scene.ALL[scene];
        String text = getString(now.name) + "\n" + getString(R.string.hint_scenes);
        if (now.variants != null) text += "\n" + getString(R.string.hint_variants);
        show(text + "\n" + getString(R.string.hint_menu), 5000);
    }

    private void show(String text, long millis) {
        if (menuOpen) return;
        label.setText(text);
        label.animate().cancel();
        label.setAlpha(1f);
        label.animate().alpha(0f).setStartDelay(millis).setDuration(600);
    }
}
