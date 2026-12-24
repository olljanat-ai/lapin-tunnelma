// The snowfall of snowfall_real.c, with an animal in the clearing (blender/forest_hare). CPU only.
// Build:  gcc -O3 -march=native -ffast-math -fopenmp tools/render/snowfall_hare.c -o tools/render/out/snowfall_hare.exe -lm
// Usage:  snowfall_hare <scene.bin> <width> <seconds> <amount> <output folder> [layers=<folder>] [frame ...]
//         layers/NNNN.bin is made by forest.py, which describes it. NNNN is the number in the name of the finished frame.
//         A frame without such a file has no animal, and equals snowfall_real's exactly: test it again after each change
//         (docs/HARE_LOG.md).
// The flakes, the scene and the loop are the original's own code. With -ffast-math even a small change makes the compiler
// round differently, so: the original's main is static and unused (dropped), flake() is called in one place only, the loop
// over the pixels is an exact copy, and the animal is drawn afterwards by a function of its own.
#define main __attribute__((unused)) static snowfall_real_main
#include "snowfall_real.c"
#undef main

typedef struct { int32_t at[4], snow_at[4]; float z, *light, *snow; } Layer;  // places in pixels of the depth map

static int read_layer(const char *folder, int number, Layer *l) {
  char name[600]; snprintf(name, sizeof name, "%s/%04d.bin", folder, number); FILE *f = fopen(name, "rb"); if (!f) return 0;
  int ok = fread(l->at, 4, 4, f) == 4 && fread(&l->z, 4, 1, f) == 1; size_t n = ok ? (size_t)l->at[2] * l->at[3] * 4 : 0;
  l->light = malloc(n * 4 + 4); ok = ok && fread(l->light, 4, n, f) == n && fread(l->snow_at, 4, 4, f) == 4;
  n = ok ? (size_t)l->snow_at[2] * l->snow_at[3] * 4 : 0; l->snow = malloc(n * 4 + 4); ok = ok && fread(l->snow, 4, n, f) == n; fclose(f);
  if (!ok) { fprintf(stderr, "%s is too short\n", name); exit(1); } return 1;
}
static const float *value(const int32_t *at, const float *v, int x, int y, int each) {
  x -= at[0]; y -= at[1]; return x < 0 || y < 0 || x >= at[2] || y >= at[3] ? 0 : v + ((size_t)y * at[2] + x) * each;
}

// layers/tracks.bin: int32 x, y, w, h; float32 seconds when the snow begins to fill the tracks and when they are gone, and
// when the first one is made; w*h*5 float32: change of the snow (RGB), its distance, seconds when this track is made.
static struct { int32_t at[4]; float from, gone, first, *snow; } tracks;
static void read_tracks(const char *folder) {
  char name[600]; snprintf(name, sizeof name, "%s/tracks.bin", folder); FILE *f = fopen(name, "rb"); if (!f) return;
  int ok = fread(tracks.at, 4, 4, f) == 4 && fread(&tracks.from, 4, 3, f) == 3; size_t n = ok ? (size_t)tracks.at[2] * tracks.at[3] * 5 : 0;
  tracks.snow = malloc(n * 4 + 4); if (!ok || fread(tracks.snow, 4, n, f) != n) { fprintf(stderr, "%s is too short\n", name); exit(1); } fclose(f);
}
static float filled(float t) { float s = cl((t - tracks.from) / (tracks.gone - tracks.from), 0, 1); return 1 - s * s * (3 - 2 * s); }

// Draws again the pixels that the animal, its shadow or its tracks change. 'through' is the light that passes all flakes,
// 'front' the light that passes those nearer than the animal.
static __attribute__((noinline)) void draw_animal(const Layer *l, int f, const float *through, const float *front, uint8_t *out) {
  int x0 = l->at[0] < l->snow_at[0] ? l->at[0] : l->snow_at[0], y0 = l->at[1] < l->snow_at[1] ? l->at[1] : l->snow_at[1];
  int x1 = l->at[0] + l->at[2], y1 = l->at[1] + l->at[3], sx = l->snow_at[0] + l->snow_at[2], sy = l->snow_at[1] + l->snow_at[3];
  float now = f / (float)FPS, left = filled(now); int old = tracks.snow && now > tracks.first && now < tracks.gone;
  if (sx > x1) x1 = sx; if (sy > y1) y1 = sy;
  if (old) { const int32_t *a = tracks.at; int none = !l->at[2]; if (none || a[0] < x0) x0 = a[0]; if (none || a[1] < y0) y0 = a[1]; if (a[0] + a[2] > x1) x1 = a[0] + a[2]; if (a[1] + a[3] > y1) y1 = a[1] + a[3]; }
  x1 = (x1 + dk - 1) / dk; y1 = (y1 + dk - 1) / dk; if (x1 > W) x1 = W; if (y1 > H) y1 = H;
  for (int y = y0 / dk; y < y1; y++) for (int x = x0 / dk; x < x1; x++) {
    size_t i = (size_t)y * W + x; float p[3], al = 1 - through[i], back[3] = {0}, body[3] = {0}, cover = 0; int changed = 0;
    for (int j = 0; j < dk; j++) for (int k = 0; k < dk; k++) {
      float far = depth[(size_t)(y * dk + j) * W * dk + x * dk + k];
      const float *s = value(l->snow_at, l->snow, x * dk + k, y * dk + j, 4), *b = value(l->at, l->light, x * dk + k, y * dk + j, 4);
      const float *o = old ? value(tracks.at, tracks.snow, x * dk + k, y * dk + j, 5) : 0;
      int snow = s && fabsf(far - s[3]) < .35f;  // not on a trunk or stalk that stands in front of the snow
      float mark = o && now > o[4] && fabsf(far - o[3]) < .35f && (o[0] != 1 || o[1] != 1 || o[2] != 1) ? cl((now - o[4]) / .08f, 0, 1) * left : 0;
      for (int c = 0; c < 3; c++) back[c] += (snow ? s[c] : 1) * (mark > 0 ? 1 + (o[c] - 1) * mark : 1);
      changed |= snow || mark > 0; if (b && b[3] > 0 && far > l->z - .25f) { changed = 1; cover += b[3]; for (int c = 0; c < 3; c++) body[c] += b[c]; }
    }
    if (!changed) continue;
    float share = 1.f / (dk * dk); cover *= share;
    for (int c = 0; c < 3; c++) {
      float own = FLAKE[c] + (lit[y * 3 + c] - FLAKE[c]) * open[i];
      p[c] = (picture[i * 3 + c] * back[c] * share * (1 - al) + own * al) * (1 - cover) + body[c] * share * front[i] + own * cover * (1 - front[i]);
      p[c] = powf(cl(1 - expf(-1.55f * p[c]), 0, 1), 1 / 2.2f);
    }
    float b = .2126f * p[0] + .7152f * p[1] + .0722f * p[2], curve = (b + .8f * b * (1 - b) * (b - .33f)) / fmaxf(b, 1e-4f);
    float grain = (rnd(i, f * 2) + rnd(i, f * 2 + 1) - 1) * .8f;
    for (int c = 0; c < 3; c++) out[i * 3 + c] = (uint8_t)cl(p[c] * curve * 255 + grain + .5f, 0, 255);
  }
}

int main(int argc, char **v) {
  if (argc < 6) { fprintf(stderr, "see the usage at the top of snowfall_hare.c\n"); return 1; }
  const char *folder = argc > 6 && !strncmp(v[6], "layers=", 7) ? v[6] + 7 : 0; int first = folder ? 7 : 6;
  W = atoi(v[2]); T = atof(v[3]); F = FOCAL * W; load(v[1]);
  if (folder) read_tracks(folder);
  int frames = (int)roundf(T * FPS), count; Flake *all = make(atof(v[4]), &count);
  int only = argc - first, todo = only ? only : frames, animals = 0; double begin = omp_get_wtime();
  #pragma omp parallel
  {
    float *through = malloc((size_t)W * H * 4), *front = malloc((size_t)W * H * 4); uint8_t *out = malloc((size_t)W * H * 3);
    #pragma omp for schedule(dynamic, 1) reduction(+:animals)
    for (int n = 0; n < todo; n++) {
      int f = only ? atoi(v[first + n]) : n; float t = f / (float)frames; for (size_t i = 0; i < (size_t)W * H; i++) through[i] = front[i] = 1;
      Layer l = {0}; int animal = folder ? read_layer(folder, f + 1, &l) : 0; animals += animal;
      // Second round: only the flakes nearer than the animal, which are the only ones seen in front of it.
      for (int round = 0; round <= animal; round++)
        for (int i = 0; i < count; i++) { if (round && all[i].z >= l.z) continue; for (int c = 0; c < all[i].copies; c++) flake(all + i, c, t, 1.f / frames, round ? front : through); }
      for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
        size_t i = (size_t)y * W + x; float p[3], al = 1 - through[i];
        for (int c = 0; c < 3; c++) { float own = FLAKE[c] + (lit[y * 3 + c] - FLAKE[c]) * open[i]; p[c] = picture[i * 3 + c] * (1 - al) + own * al; p[c] = powf(cl(1 - expf(-1.55f * p[c]), 0, 1), 1 / 2.2f); }
        float b = .2126f * p[0] + .7152f * p[1] + .0722f * p[2], curve = (b + .8f * b * (1 - b) * (b - .33f)) / fmaxf(b, 1e-4f);
        float grain = (rnd(i, f * 2) + rnd(i, f * 2 + 1) - 1) * .8f;
        for (int c = 0; c < 3; c++) out[i * 3 + c] = (uint8_t)cl(p[c] * curve * 255 + grain + .5f, 0, 255);
      }
      if (animal || (tracks.snow && f > tracks.first * FPS && f < tracks.gone * FPS)) draw_animal(&l, f, through, front, out);
      free(l.light); free(l.snow);
      save(v[5], f + 1, out);
    }
    free(through); free(front); free(out);
  }
  fprintf(stderr, "%dx%d, %d frames, %d with an animal, %.0f s\n", W, H, todo, animals, omp_get_wtime() - begin);
  return 0;
}
