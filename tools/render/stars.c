// Movement for the starry fell rendered by blender/stars: twinkling stars, a few glittering crystals, thin mist. CPU only.
// Build:  gcc -O3 -march=native -ffast-math -fopenmp tools/render/stars.c -o tools/render/out/stars.exe -lm
// Usage:  stars <scene.bin> <seconds> <twinkle> <crystals> <mist> <output folder> [frame ...]
//         1 1 1 is the normal amount of each; 0 0 0 gives the still picture. Without frame numbers the whole loop is
//         written, as 0001.ppm and so on. The size is that of scene.bin, made by blender/stars/prepare.py.
//
// Loop: every wave makes whole cycles. The mist is two layers that drift and take turns: each starts again while unseen.
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <omp.h>
#define TAU 6.2831853f
#define FPS 30
#define FOCAL .50f       // as in sky.py
#define HORIZON .667f
#define CRYSTALS 90
static const float MIST[3] = {.078f, .124f, .210f};    // moonlit mist, linear
static const float CRYSTAL[3] = {.80f, .92f, 1.10f};

typedef struct { float x, y, up, light, colour[3], size, glow, share; } Star;
typedef struct { float x, y, light, size, start, wide; int cycles; } Crystal;

static int W, H, count; static float T, *land, *cover, *away, *sky; static Star *stars;

static inline float cl(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
static inline float ss(float a, float b, float x) { float t = cl((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); }
static inline uint32_t mixbits(uint32_t h) { h ^= h >> 16; h *= 0x7feb352du; h ^= h >> 15; h *= 0x846ca68bu; return h ^ (h >> 16); }
static inline float rnd(uint32_t a, uint32_t b) { return (mixbits(a * 0x9e3779b9u + mixbits(b + 0x51ed270bu)) >> 8) / 16777216.f; }

static float noise(float x, float y, uint32_t seed) {
  float sum = 0, amount = .5333f;
  for (int o = 0; o < 4; o++) {
    float fx = floorf(x), fy = floorf(y), u = x - fx, v = y - fy; int i = (int)fx + 5000, j = (int)fy + 5000;
    u = u * u * u * (u * (u * 6 - 15) + 10); v = v * v * v * (v * (v * 6 - 15) + 10); uint32_t s = seed + o * 101;
    float a = rnd(i + j * 10007, s), b = rnd(i + 1 + j * 10007, s), c = rnd(i + (j + 1) * 10007, s), d = rnd(i + 1 + (j + 1) * 10007, s);
    sum += amount * ((a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v); amount *= .5f; x = x * 2.03f + 17.1f; y = y * 2.03f + 5.3f;
  }
  return sum;
}

static void spot(float *p, float x, float y, float size, const float light[3], int behind) {  // behind the landscape or in front
  float scale = W / 1920.f, s = fmaxf(size * scale, .5f), k = size * scale / s; k *= k;
  float cx = x * W - .5f, cy = y * H - .5f; int r = (int)(4 * s) + 1;
  int x0 = (int)fmaxf(cx - r, 0), x1 = (int)fminf(cx + r + 1, W - 1), y0 = (int)fmaxf(cy - r, 0), y1 = (int)fminf(cy + r + 1, H - 1);
  for (int j = y0; j <= y1; j++) for (int i = x0; i <= x1; i++) {
    float e = ((i - cx) * (i - cx) + (j - cy) * (j - cy)) / (s * s); size_t n = (size_t)j * W + i;
    float a = k * expf(-.5f * e) * (behind ? 1 - cover[n] : 1); for (int c = 0; c < 3; c++) p[n * 3 + c] += a * light[c];
  }
}

static float wave(uint32_t id, float t, float shift) {  // uneven flicker between -1 and 1, each star in its own rhythm
  static const float speed[4] = {.35f, .8f, 1.5f, 2.6f}, share[4] = {.32f, .30f, .24f, .14f}; float sum = 0;
  for (int k = 0; k < 4; k++) { float n = fmaxf(1, roundf(T * speed[k] * (.7f + .6f * rnd(id, 10 + k)))); sum += share[k] * sinf(TAU * (n * t + rnd(id, 20 + k)) + shift * (k + 1)); }
  return sum;
}

static int find_crystals(Crystal *all) {  // on moonlit snow close to the camera
  int n = 0; float mean = 0; long m = 0;
  for (int y = (int)(.86f * H); y < H; y++) for (int x = 0; x < W; x++) { mean += land[((size_t)y * W + x) * 3 + 1]; m++; }
  mean /= m;
  for (uint32_t id = 1; id < 4000 && n < CRYSTALS; id++) {
    Crystal q; q.x = .02f + .96f * rnd(id, 1); q.y = .84f + .15f * rnd(id, 2); size_t i = (size_t)(q.y * H) * W + (size_t)(q.x * W);
    if (cover[i] < .999f || away[i] > 10.2f || land[i * 3 + 1] < .85f * mean) continue;
    float big = rnd(id, 3); q.light = .10f + .42f * big * big * big; q.size = .62f + .22f * big; q.start = rnd(id, 4);
    q.cycles = (int)fmaxf(1, roundf(T / (9 + 7 * rnd(id, 5)))); q.wide = (.7f + .9f * rnd(id, 6)) * q.cycles / T;  // seen for about a second
    all[n++] = q;
  }
  return n;
}

static void load(const char *path) {
  FILE *f = fopen(path, "rb"); int32_t s[3]; if (!f || fread(s, 4, 3, f) != 3) { fprintf(stderr, "cannot read %s\n", path); exit(1); }
  W = s[0]; H = s[1]; count = s[2]; size_t n = (size_t)W * H;
  land = malloc(n * 12); cover = malloc(n * 4); away = malloc(n * 4); sky = malloc(n * 12); stars = malloc(count * sizeof *stars);
  if (fread(land, 12, n, f) != n || fread(cover, 4, n, f) != n || fread(away, 4, n, f) != n || fread(sky, 12, n, f) != n || fread(stars, sizeof *stars, count, f) != (size_t)count) { fprintf(stderr, "scene file is too short\n"); exit(1); }
  fclose(f);
}

int main(int argc, char **v) {
  if (argc < 7) { fprintf(stderr, "see the usage at the top of stars.c\n"); return 1; }
  load(v[1]); T = atof(v[2]); float twinkle = atof(v[3]), glitter = atof(v[4]), misty = atof(v[5]);
  Crystal crystals[CRYSTALS]; int many = find_crystals(crystals); size_t size = (size_t)W * H;
  float *veil = malloc(size * 4);  // how much mist can lie in front of each point: only low in the valley, far away
  #pragma omp parallel for
  for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { size_t i = (size_t)y * W + x;
    float z = away[i] * (HORIZON - (y + .5f) / H) * H / W / FOCAL; veil[i] = misty * .60f * cover[i] * ss(700, 2600, away[i]) * ss(20, -100, z); }
  int frames = (int)roundf(T * FPS), only = argc - 7, todo = only ? only : frames;
  fprintf(stderr, "%dx%d, %d frames, %d stars, %d crystals, %d threads\n", W, H, todo, count, many, omp_get_max_threads()); double begin = omp_get_wtime();
  #pragma omp parallel
  {
    float *p = malloc(size * 12); uint8_t *out = malloc(size * 3);
    #pragma omp for schedule(dynamic, 1)
    for (int n = 0; n < todo; n++) {
      int f = only ? atoi(v[7 + n]) - 1 : n; float t = f / (float)frames;
      float t2 = t + .5f - floorf(t + .5f), w1 = .5f - .5f * cosf(TAU * t), drift = 8.f * T;  // 8 m/s: a few points a second on the screen
      for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { size_t i = (size_t)y * W + x; float m = 0;
        if (veil[i] > .001f) { float X = ((x + .5f) / W - .5f) / FOCAL * away[i], Y = away[i];
          // Patches grow with the distance, or they would be too fine to see far away.
          float wide = 230 + .10f * Y, a = noise((X - drift * (t - .5f)) / wide, 3.2f * logf(Y), 1), b = noise((X - drift * (t2 - .5f)) / wide, 3.2f * logf(Y), 2);
          m = veil[i] * (.25f + .75f * ss(.34f, .68f, a * w1 + b * (1 - w1))); }
        for (int c = 0; c < 3; c++) p[i * 3 + c] = land[i * 3 + c] * (1 - m) + MIST[c] * m + sky[i * 3 + c] * (1 - cover[i]); }
      for (int k = 0; k < count; k++) { const Star *q = stars + k; float l[3], g[3];
        float much = twinkle * (.035f + .55f * expf(-q->up / 8.5f));  // more near the horizon, hardly at all high up
        for (int c = 0; c < 3; c++) { l[c] = q->light * q->colour[c] * fmaxf(0, 1 + much * wave(k + 1, t, .10f * (c - 1))); g[c] = l[c] * q->share; }
        spot(p, q->x, q->y, q->size, l, 1); if (q->glow > 0) spot(p, q->x, q->y, q->glow, g, 1); }
      for (int k = 0; k < many; k++) { const Crystal *q = crystals + k; float u = q->cycles * t + q->start; u -= floorf(u); if (u >= q->wide) continue;
        float a = sinf(.5f * TAU * u / q->wide), l[3]; for (int c = 0; c < 3; c++) l[c] = glitter * q->light * a * a * CRYSTAL[c]; spot(p, q->x, q->y, q->size, l, 0); }
      // The noise that hides bands is the same in every frame: it costs no bit rate and does not shimmer.
      for (size_t i = 0; i < size; i++) { float grain = (rnd(i, 1) + rnd(i, 2) - 1) * .8f; for (int c = 0; c < 3; c++) out[i * 3 + c] = (uint8_t)cl(powf(cl(p[i * 3 + c], 0, 1), 1 / 2.2f) * 255 + grain + .5f, 0, 255); }
      char name[600]; snprintf(name, sizeof name, "%s/%04d.ppm", v[6], f + 1); FILE *o = fopen(name, "wb");
      if (!o) { fprintf(stderr, "cannot write %s\n", name); exit(1); }
      fprintf(o, "P6 %d %d 255\n", W, H); if (fwrite(out, 3, size, o) != size) { fprintf(stderr, "disk full?\n"); exit(1); } fclose(o);
    }
    free(p); free(out);
  }
  fprintf(stderr, "%.2f s a frame, %.0f s together\n", (omp_get_wtime() - begin) / todo, omp_get_wtime() - begin);
  return 0;
}
