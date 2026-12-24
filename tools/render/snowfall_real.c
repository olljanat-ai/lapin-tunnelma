// Falling snow in front of the forest rendered by blender/snowfall/scene.py. CPU only.
// Build:  gcc -O3 -march=native -ffast-math -fopenmp tools/render/snowfall_real.c -o tools/render/out/snowfall_real.exe -lm
// Usage:  snowfall_real <scene.bin> <width> <seconds> <amount> <output folder> [frame ...]
//         Without frame numbers every frame of the loop is written, as 0001.ppm and so on.
//         snowfall_real track <scene.bin> <width> <seconds>     follows 20 flakes through the loop
// scene.bin may be 2 or 3 times larger than the video: it is averaged down.
//
// Loop: a flake falls d = speed * length in one loop. Near the camera d is a whole number of space heights. Far away the
// space is higher than d, so several equal flakes follow each other at the distance d, and each ends where the next began.
// All other movement makes whole cycles. Flakes wrap only outside the picture.
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <omp.h>
#define TAU 6.2831853f
#define FPS 30
#define FOCAL .62f       // as in scene.py
#define HORIZON .64f
#define NEAREST 2.6f
#define FARTHEST 62.f
#define FOCUS 15.f       // sharp from here on
#define APERTURE .030f   // metres; decides how soft the near flakes are
#define SHUTTER .5f      // share of the frame time that the shutter is open
#define CLEAR 14.f       // haze, as in prepare.py
#define HAZE 62.f
static const float FLAKE[3] = {.150f, .180f, .285f};  // light of a flake: the pale blue-grey of snow under this sky

static inline float cl(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
static inline uint32_t mixbits(uint32_t h) { h ^= h >> 16; h *= 0x7feb352du; h ^= h >> 15; h *= 0x846ca68bu; return h ^ (h >> 16); }
static inline float rnd(uint32_t a, uint32_t b) { return (mixbits(a * 0x9e3779b9u + mixbits(b + 0x51ed270bu)) >> 8) / 16777216.f; }

typedef struct { float x, y, z, d, box, r, sway[3], phase[3], spin, turn; int copies, cycles[3], spins; uint32_t id; } Flake;
typedef struct { float x, y; } Place;

static int W, H;
static float T, F;  // length of the loop in seconds, focal length in pixels

static void wind(float t, float *x, float *dx) {  // slow common drift, metres; same highest speed in a short loop
  float s = T / 30.f; *x = s * (.62f * sinf(TAU * t + .6f) + .22f * sinf(TAU * 2 * t + 2.1f)); (void)dx;
}
static float high(float z) { return H * z / F + .56f; }

// Place in the space, in metres: x to the right, y down from the top of the space.
static Place place(const Flake *q, int copy, float t) {
  float w; wind(t, &w, 0); float y = (q->y + q->d * (t + copy)) / q->box; y = (y - floorf(y)) * q->box;
  float x = q->x + w * (.75f + .5f * rnd(q->id, 30));
  for (int k = 0; k < 3; k++) x += q->sway[k] * sinf(TAU * (q->cycles[k] * t + q->phase[k]));
  y += .35f * q->sway[1] * sinf(TAU * (q->cycles[1] * t + q->phase[1] + .3f));
  return (Place){x, y};
}
static Place screen(const Flake *q, Place p) { return (Place){W * .5f + F * p.x / q->z, H * HORIZON - F * (HORIZON * H * q->z / F + .28f - p.y) / q->z}; }

static Flake *make(float amount, int *count) {
  // Flakes for each cubic metre: few near the camera, many further away.
  int n = 0, room = 1 << 16; Flake *all = malloc(room * sizeof *all); float carry = 0; uint32_t id = 1;
  for (float z = NEAREST; z < FARTHEST; z += .05f) {
    float s = cl((z - 4) / 16, 0, 1), density = (.60f + 2.6f * s * s * (3 - 2 * s)) * amount;
    float wide = W * z / F + 2.6f; carry += density * wide * high(z) * .05f;
    while (carry >= 1) {
      Flake q; memset(&q, 0, sizeof q); q.id = id++; q.z = z + .05f * rnd(q.id, 1); q.x = (rnd(q.id, 2) - .5f) * wide;
      float big = rnd(q.id, 3); q.r = .0085f + .0135f * big * big; // radius of the clump, metres
      float v = .52f + .28f * rnd(q.id, 4) + .20f * big, h = high(q.z); q.d = v * T;
      if (q.d >= h) { q.copies = 1; q.box = q.d / floorf(q.d / h); } else { q.copies = (int)ceilf(h / q.d); q.box = q.copies * q.d; }
      q.y = rnd(q.id, 5) * q.box;
      static const float period[3] = {9, 4.2f, 2.1f}, size[3] = {.17f, .065f, .020f};
      for (int k = 0; k < 3; k++) { q.cycles[k] = (int)fmaxf(1, roundf(T / (period[k] * (.7f + .7f * rnd(q.id, 6 + k)))));
        q.sway[k] = size[k] * (.35f + rnd(q.id, 9 + k)) * fminf(1, T / q.cycles[k] / period[k]); q.phase[k] = rnd(q.id, 12 + k); }
      q.spins = (int)roundf((rnd(q.id, 15) - .5f) * T * .7f); q.spin = rnd(q.id, 16) * TAU; q.turn = rnd(q.id, 17) * TAU;
      if (n == room) all = realloc(all, (room *= 2) * sizeof *all);
      all[n++] = q; carry -= q.copies;
    }
  }
  *count = n; return all;
}

static float *picture, *lit, *depth, *open; static int dk;  // open: share of open sky in each pixel

static inline float visible(int x, int y, float z) {  // share of the pixel where nothing stands in front of the flake
  int seen = 0; for (int j = 0; j < dk; j++) { const float *d = depth + (size_t)(y * dk + j) * W * dk + x * dk; for (int i = 0; i < dk; i++) seen += d[i] > z; }
  return seen / (float)(dk * dk);
}

static void flake(const Flake *q, int copy, float t, float dt, float *through) {
  Place a = screen(q, place(q, copy, t)), b = a;
  if (a.x < -90 || a.x > W + 90 || a.y < -90 || a.y > H + 90) return;
  { Place p0 = place(q, copy, t), p1 = place(q, copy, t + dt); p1 = screen(q, p1); p0 = screen(q, p0); b.x = p1.x - p0.x; b.y = p1.y - p0.y; if (fabsf(b.y) > H * .3f) b.y = F * q->d * dt / q->z; }
  b.x *= SHUTTER; b.y *= SHUTTER;
  float px = F / q->z, r = q->r * px, soft = .5f * APERTURE * F * fmaxf(0, 1 / q->z - 1 / FOCUS);
  float haze = expf(-fmaxf(q->z - CLEAR, 0) / HAZE), length = sqrtf(b.x * b.x + b.y * b.y);
  float scale = W / 1920.f;
  // Clump of crystals: small irregular pieces around a middle, turning in space. Tiny far flakes need only two.
  int pieces = r < .8f * scale ? 2 : r < 2.2f * scale ? 6 : 13; float cx[13], cy[13], cr[13], cd[13];
  float s = q->spin + TAU * q->spins * t, tilt = q->turn + .5f * sinf(TAU * (q->cycles[1] * t + q->phase[2])), cs = cosf(s), sn = sinf(s), ct = cosf(tilt), st = sinf(tilt);
  for (int i = 0; i < pieces; i++) {
    float u = rnd(q->id, 40 + i) * TAU, m = sqrtf(rnd(q->id, 60 + i)) * (i ? .95f : .2f), k = rnd(q->id, 80 + i) - .5f;
    float X = m * cosf(u) * (1 + .5f * rnd(q->id, 20)), Y = m * sinf(u), Z = k;
    float X1 = X * cs - Y * sn, Y1 = X * sn + Y * cs, Y2 = Y1 * ct - Z * st;
    cx[i] = X1 * r; cy[i] = Y2 * r; cr[i] = r * (.24f + .34f * rnd(q->id, 100 + i)) * (pieces == 2 ? 1.7f : 1); cd[i] = .55f + .9f * rnd(q->id, 120 + i);
  }
  float thick = pieces == 2 ? 1.5f : pieces == 6 ? 1.05f : .62f;  // large flakes are loose: their middle is not solid
  float edge = .62f, reach  // pixels; sharper, and tiny flakes twinkle as they slide from pixel to pixel
 = r * 1.9f + soft * 1.15f + 1.6f + .5f * length; int steps = 1 + (int)(length / fmaxf(.8f, .5f * (r + soft)));
  if (steps > 12) steps = 12;
  int x0 = (int)fmaxf(0, floorf(a.x - reach)), x1 = (int)fminf(W - 1, ceilf(a.x + reach)), y0 = (int)fmaxf(0, floorf(a.y - reach)), y1 = (int)fminf(H - 1, ceilf(a.y + reach));
  for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) {
    float sum = 0;
    for (int k = 0; k < steps; k++) {
      float m = (k + .5f) / steps - .5f, dx = x + .5f - a.x - b.x * m, dy = y + .5f - a.y - b.y * m;
      for (int i = 0; i < pieces; i++) {
        float ex = dx - cx[i], ey = dy - cy[i], e2 = ex * ex + ey * ey, c2 = cr[i] * cr[i];
        if (soft < .7f) { float v = c2 + edge * edge + soft * soft * .5f; if (e2 < 9 * v) sum += cd[i] * thick * c2 / v * expf(-e2 / v); }
        else { float R = soft + .45f * cr[i], w = fmaxf(.6f, .30f * R), e = cl((R + w * .5f - sqrtf(e2)) / w, 0, 1); sum += cd[i] * 1.5f * c2 / (R * R) * e * e * (3 - 2 * e); }
      } }
    if (sum < 1e-4f) continue;
    float al = (1 - expf(-sum / steps)) * .93f * haze; if (al < 5e-4f) continue;
    float see = visible(x, y, q->z) * (1 - .6f * open[y * W + x] * cl((q->z - 14) / 22, 0, 1));  // tiny flakes in the sky must not look like stars
    if (see > 0) through[y * W + x] *= 1 - al * see;
  }
}

static void save(const char *folder, int number, const uint8_t *out) {
  char name[600]; snprintf(name, sizeof name, "%s/%04d.ppm", folder, number); FILE *o = fopen(name, "wb");
  if (!o) { fprintf(stderr, "cannot write %s\n", name); exit(1); }
  fprintf(o, "P6 %d %d 255\n", W, H); if (fwrite(out, 1, (size_t)W * H * 3, o) != (size_t)W * H * 3) { fprintf(stderr, "disk full?\n"); exit(1); } fclose(o);
}

static void load(const char *path) {
  FILE *f = fopen(path, "rb"); int32_t s[4]; if (!f || fread(s, 4, 4, f) != 4) { fprintf(stderr, "cannot read %s\n", path); exit(1); }
  int k = s[0] / W; H = s[1] / k; dk = s[2] / W;
  if (k < 1 || W * k != s[0] || H * k != s[1] || dk < 1 || W * dk != s[2]) { fprintf(stderr, "scene %dx%d does not fit width %d\n", s[0], s[1], W); exit(1); }
  size_t n = (size_t)s[0] * s[1] * 3, dn = (size_t)s[2] * s[3]; float *big = malloc(n * 4), *rows = malloc(s[1] * 12); depth = malloc(dn * 4);
  if (fread(big, 4, n, f) != n || fread(rows, 4, s[1] * 3, f) != (size_t)s[1] * 3 || fread(depth, 4, dn, f) != dn) { fprintf(stderr, "scene file is too short\n"); exit(1); }
  fclose(f); picture = calloc((size_t)W * H * 3, 4); lit = calloc(H * 3, 4);
  #pragma omp parallel for
  for (int y = 0; y < H; y++) for (int c = 0; c < 3; c++) {
    for (int j = 0; j < k; j++) lit[y * 3 + c] += rows[(y * k + j) * 3 + c] / k;
    for (int x = 0; x < W; x++) { float v = 0; for (int j = 0; j < k; j++) for (int i = 0; i < k; i++) v += big[((size_t)(y * k + j) * s[0] + x * k + i) * 3 + c]; picture[(y * W + x) * 3 + c] = v / (k * k); }
  }
  free(big); free(rows); open = malloc((size_t)W * H * 4);
  #pragma omp parallel for
  for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) open[y * W + x] = visible(x, y, 9e5f);
}

int main(int argc, char **v) {
  int track = argc > 1 && !strcmp(v[1], "track"); if (track) { v++; argc--; }
  if (argc < (track ? 4 : 6)) { fprintf(stderr, "see the usage at the top of snowfall_real.c\n"); return 1; }
  W = atoi(v[2]); T = atof(v[3]); F = FOCAL * W; load(v[1]);
  int frames = (int)roundf(T * FPS), count; Flake *all = make(track ? 1 : atof(v[4]), &count);
  if (track) {
    printf("flake distance_m radius_mm speed_mps sideways_mps_max biggest_step_px wraps wraps_inside loop_error_px\n");
    for (int i = 0; i < 20; i++) { const Flake *q = all + (size_t)(count - 1) * i * i / 361; float side = 0, big = 0; int wraps = 0, inside = 0;
      Place first = screen(q, place(q, 0, 0)), before = first; float py = place(q, 0, 0).y, px = place(q, 0, 0).x, down = 0;
      for (int f = 1; f <= frames; f++) { float t = f / (float)frames; Place m = place(q, 0, t), p = screen(q, m);
        if (m.y < py - q->box * .5f) { wraps++; int in = before.y > -2 && before.y < H + 2 && 0; in |= before.y < H + 2 || p.y > -2; inside += in; }
        else { down += m.y - py; big = fmaxf(big, hypotf(p.x - before.x, p.y - before.y)); }
        side = fmaxf(side, fabsf(m.x - px) * FPS); py = m.y; px = m.x; before = p; }
      // At the end of the loop this flake must be where the next one of its group was at the start.
      Place next = screen(q, place(q, q->copies > 1 ? 1 : 0, 0));
      printf("%2d %6.1f %5.1f %5.2f %5.2f %6.1f %d %d %.3f\n", i, q->z, q->r * 1000, down / ((frames - wraps) / (float)FPS), side, big, wraps, inside, hypotf(before.x - next.x, before.y - next.y)); }
    return 0;
  }
  int only = argc - 6, todo = only ? only : frames; long total = 0; for (int i = 0; i < count; i++) total += all[i].copies;
  fprintf(stderr, "%dx%d, %d frames, %ld flakes, %d threads\n", W, H, todo, total, omp_get_max_threads()); double begin = omp_get_wtime();
  #pragma omp parallel
  {
    float *through = malloc((size_t)W * H * 4); uint8_t *out = malloc((size_t)W * H * 3);
    #pragma omp for schedule(dynamic, 1)
    for (int n = 0; n < todo; n++) {
      int f = only ? atoi(v[6 + n]) : n; float t = f / (float)frames; for (size_t i = 0; i < (size_t)W * H; i++) through[i] = 1;
      for (int i = 0; i < count; i++) for (int c = 0; c < all[i].copies; c++) flake(all + i, c, t, 1.f / frames, through);
      for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
        size_t i = (size_t)y * W + x; float p[3], al = 1 - through[i];
        for (int c = 0; c < 3; c++) { float own = FLAKE[c] + (lit[y * 3 + c] - FLAKE[c]) * open[i]; p[c] = picture[i * 3 + c] * (1 - al) + own * al; p[c] = powf(cl(1 - expf(-1.55f * p[c]), 0, 1), 1 / 2.2f); }
        float b = .2126f * p[0] + .7152f * p[1] + .0722f * p[2], curve = (b + .8f * b * (1 - b) * (b - .33f)) / fmaxf(b, 1e-4f);
        float grain = (rnd(i, f * 2) + rnd(i, f * 2 + 1) - 1) * .8f;
        for (int c = 0; c < 3; c++) out[i * 3 + c] = (uint8_t)cl(p[c] * curve * 255 + grain + .5f, 0, 255);
      }
      save(v[5], f + 1, out);
    }
    free(through); free(out);
  }
  fprintf(stderr, "%.2f s a frame, %.0f s together\n", (omp_get_wtime() - begin) / todo, omp_get_wtime() - begin);
  return 0;
}
