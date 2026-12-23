// Prototype: snowfall in a spruce forest in the blue light of the polar night (kaamos).
// 30 s seamless loop, 1920x1080, 30 fps.
// Build: gcc -O3 -march=native -ffast-math -fopenmp snowfall.c -o snowfall -lm
// Usage: ./snowfall test 0 300 | ./snowfall run
// Every flake falls a whole number of (screen + margin) heights and sways whole cycles in NF frames.
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define W 1920
#define H 1080
#define NF 900
#define NP (W * H)
#define TAU 6.2831853f
static inline float cl(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
static inline float mix(float a, float b, float t) { return a + (b - a) * t; }
static inline float ss(float a, float b, float x) { x = cl((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x); }
static inline float hsh(int x, int y, int z) { uint32_t h = (uint32_t)x * 374761393u + (uint32_t)y * 668265263u + (uint32_t)z * 2147483647u; h = (h ^ (h >> 13)) * 1274126177u; h ^= h >> 16; h *= 2246822519u; h ^= h >> 13; return (h & 0xffffff) / 16777216.f; }
static float ns(float x, float y, float z) {
  float fx = floorf(x), fy = floorf(y), fz = floorf(z); int i = fx, j = fy, k = fz;
  x -= fx; y -= fy; z -= fz; x = x * x * (3 - 2 * x); y = y * y * (3 - 2 * y); z = z * z * (3 - 2 * z);
  float a = mix(mix(hsh(i, j, k), hsh(i + 1, j, k), x), mix(hsh(i, j + 1, k), hsh(i + 1, j + 1, k), x), y);
  float b = mix(mix(hsh(i, j, k + 1), hsh(i + 1, j, k + 1), x), mix(hsh(i, j + 1, k + 1), hsh(i + 1, j + 1, k + 1), x), y);
  return mix(a, b, z);
}
static float fbm(float x, float y, float z, int o) { float s = 0, a = .5f, t = 0; for (int i = 0; i < o; i++) { s += a * ns(x, y, z); t += a; a *= .5f; x = x * 2.03f + 7; y = y * 2.03f + 3; z = z * 2.03f + 5; } return s / t; }

static float *bg;                      // linear RGB still
static const float FOG[3] = {.150f, .205f, .345f};
static float fogk;                     // 0 = near and clear, 1 = lost in the haze
static void sky(float y, float *c) {   // pink band low on the horizon, deep blue above
  float h = cl(y / 640.f, 0, 1), p = ss(.35f, .98f, h);
  c[0] = mix(.050f, .400f, p * p); c[1] = mix(.105f, .262f, p * p); c[2] = mix(.270f, .385f, p);
}
static void dot(float x, float y, float r, float al, float a, float b, float c) {
  a = mix(a, FOG[0], fogk); b = mix(b, FOG[1], fogk); c = mix(c, FOG[2], fogk);
  for (int yy = y - r - 1; yy <= y + r + 1; yy++) for (int xx = x - r - 1; xx <= x + r + 1; xx++) if (xx >= 0 && yy >= 0 && xx < W && yy < H) {
    float dx = xx + .5f - x, dy = yy + .5f - y, m = al * ss(r + .6f, r - .6f, sqrtf(dx * dx + dy * dy)); if (m <= 0) continue;
    float *q = bg + (yy * W + xx) * 3; q[0] = mix(q[0], a, m); q[1] = mix(q[1], b, m); q[2] = mix(q[2], c, m); }
}
// Snow-laden spruce, painted branch by branch.
static void spruce(float cx, float by, float h, int id) {
  float hw = h * (.135f + .03f * hsh(id, 1, 1)); int rows = 14 + h / 13; float px = h / 700.f;
  for (int i = 0; i < 60; i++) { float v = i / 60.f; dot(cx, by - h * .14f * v, h * .012f, 1, .012f, .013f, .020f); }
  for (int j = 0; j < rows; j++) {
    float v = 1 - j / (float)rows, y0 = by - h * .05f - h * .95f * (1 - v), tr = cx + sinf(v * 3 + id) * hw * .05f;
    float prof = hw * (.06f + .94f * powf(v, .66f)) * (.78f + .38f * hsh(j, id, 1)); int nb = 9;
    for (int b = 0; b < nb; b++) {
      float az = (b + hsh(j, b, id)) / nb * 3.14159f, c = cosf(az), fr = sinf(az), L = prof * (.72f + .5f * hsh(j, b, id + 50)); int m = 5 + L / (2.4f + px);
      for (int pass = 0; pass < 2; pass++) for (int i = 0; i <= m; i++) {
        float q = i / (float)m, X = tr + c * L * q, Y = y0 + L * (.12f * q + .58f * q * q) + fr * L * .22f * q, th = (1.2f + L * .055f) * (1 - .45f * q), h1 = hsh(i, j * 16 + b, id + 7), h2 = hsh(i, j * 16 + b, id + 8);
        if (!pass) for (int z = 0; z < 3; z++) { float g = hsh(i * 3 + z, j * 16 + b, id + 9); dot(X + (g - .5f) * 3.5f * px, Y + z * L * .06f * (1 - .4f * q) + g * 2 * px, th * (.75f - .15f * z), .85f, .010f + .010f * g, .018f + .016f * g, .030f + .026f * g); }
        else { float cv = ns(X * .04f / px, Y * .045f / px, id + 3) + .30f * fr; if (cv < .24f) continue;
          float lit = (.34f + .36f * fr + .30f * h1) * (1 - .22f * v); // sky from above, pink from the horizon behind
          dot(X + (h2 - .5f) * 2 * px, Y - th * .7f, th * (.80f + .55f * h1), .82f, .285f * lit + .05f * (1 - fr), .355f * lit + .02f * (1 - fr), .560f * lit); }
      } } }
}
static float ground(int l, float x) { static const float g[5] = {652, 690, 748, 835, 962}; return g[l] + (10 + 9 * l) * (fbm(x * .0016f + l * 7, l, 3, 3) - .5f) * 2.4f; }
static void still(void) {
  for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { float *q = bg + (y * W + x) * 3; sky(y, q); float c = fbm(x * .0016f, y * .006f, 3, 5); for (int k = 0; k < 3; k++) q[k] *= .88f + .26f * c; }
  static const int n[5] = {120, 58, 26, 11, 4}; static const float hh[5] = {120, 215, 360, 590, 1000}, fg[5] = {.80f, .60f, .38f, .17f, .0f};
  for (int l = 0; l < 5; l++) {
    fogk = fg[l];
    #pragma omp parallel for
    for (int x = 0; x < W; x++) { float g = ground(l, x); for (int y = cl(g - 1, 0, H); y < H; y++) { float m = cl(y + 1 - g, 0, 1), d = (y - g) / (H - 600.f), s = .60f + .34f * fbm(x * .006f, y * .02f, l + 20, 5) + .10f * ss(16, 0, y - g) - .20f * d, *q = bg + (y * W + x) * 3; float c[3] = {.275f * s, .345f * s, .545f * s}; for (int k = 0; k < 3; k++) q[k] = mix(q[k], mix(c[k], FOG[k] * 1.12f, fogk * .8f), m); } }
    for (int i = 0; i < n[l]; i++) {
      float x = (i + .15f + .7f * hsh(i, l, 5)) * W / n[l], h = hh[l] * (.62f + .62f * hsh(i, l, 6));
      if (l == 4) { static const float X[4] = {60, 330, 1700, 1905}, Hh[4] = {1010, 560, 760, 1080}; x = X[i]; h = Hh[i]; }
      else if (l >= 2) { float c = fabsf(x - 1010) / (l == 3 ? 380.f : 250.f); if (c < 1) continue; } // open glade in the middle
      for (int q = 0; q < 26; q++) dot(x + (hsh(q, i, 40 + l) - .5f) * h * .26f, ground(l, x) + h * .012f + 3, h * .016f, .10f, .10f, .135f, .235f);
      spruce(x, ground(l, x) + h * .02f, h, l * 100 + i);
    }
  }
}
typedef struct { float x, y, r, a, sw, sw2, p1, p2; int n, c1, c2; } Flake;
int main(int argc, char **v) {
  int test = argc > 1 && !strcmp(v[1], "test"); bg = calloc(NP * 3, 4); still(); fprintf(stderr, "still ready\n");
  // depth layers: count, radius, opacity, screens fallen per loop, sway in pixels
  static const float LY[6][6] = {{3600, .75f, .34f, 2, 10, 1}, {1900, 1.15f, .46f, 3, 18, 1}, {800, 1.8f, .62f, 4, 30, 1}, {300, 2.9f, .72f, 5, 46, 1.6f}, {70, 6.5f, .36f, 6, 70, 4}, {16, 17, .15f, 8, 100, 9}};
  int nf = 0; for (int l = 0; l < 6; l++) nf += LY[l][0]; Flake *F = malloc(nf * sizeof *F); int k = 0;
  float soft[6]; for (int l = 0; l < 6; l++) soft[l] = LY[l][5];
  int *lay = malloc(nf * sizeof *lay);
  for (int l = 0; l < 6; l++) for (int i = 0; i < LY[l][0]; i++, k++) { lay[k] = l; F[k] = (Flake){hsh(i, l, 60) * (W + 300) - 150, hsh(i, l, 61), LY[l][1] * (.65f + .75f * hsh(i, l, 62)), LY[l][2] * (.55f + .6f * hsh(i, l, 63)), LY[l][4] * (.4f + hsh(i, l, 64)), LY[l][4] * .28f * hsh(i, l, 65), hsh(i, l, 66), hsh(i, l, 67), (int)LY[l][3] + (hsh(i, l, 68) > .6f), 1 + (int)(hsh(i, l, 69) * 4), 5 + (int)(hsh(i, l, 70) * 8)}; }
  float *A = malloc(NP * 4); uint8_t *out = malloc(NP * 3);
  for (int f = 0; f < NF; f++) {
    if (test) { int ok = 0; for (int i = 2; i < argc; i++) ok |= atoi(v[i]) == f; if (!ok) continue; }
    float t = f / (float)NF; memset(A, 0, NP * 4);
    for (int i = 0; i < nf; i++) { Flake *q = F + i; float sf = soft[lay[i]], R = q->r + sf;
      float y = q->y + q->n * t; y = (y - floorf(y)) * (H + 80) - 40;
      float x = q->x + q->sw * sinf(TAU * (q->c1 * t + q->p1)) + q->sw2 * sinf(TAU * (q->c2 * t + q->p2));
      for (int yy = y - R - 1; yy <= y + R + 1; yy++) for (int xx = x - R - 1; xx <= x + R + 1; xx++) if (xx >= 0 && yy >= 0 && xx < W && yy < H) { float dx = xx + .5f - x, dy = yy + .5f - y, m = q->a * ss(q->r + sf, q->r - sf < 0 ? 0 : q->r - sf, sqrtf(dx * dx + dy * dy)); float *a = A + yy * W + xx; *a = 1 - (1 - *a) * (1 - m); } }
    float br = 1 + .012f * sinf(TAU * 2 * t);
    #pragma omp parallel for
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { int k2 = y * W + x; float a = A[k2], vx = (x - W / 2) / (float)W, vy = (y - H / 2) / (float)H, vg = 1 - .55f * (vx * vx + vy * vy), dn = hsh(x, y, f) - .5f;
      static const float S[3] = {.66f, .74f, .98f}, G[3] = {.86f, .92f, 1.12f}; /* slight contrast curve and a cool grade */ for (int c = 0; c < 3; c++) { float z = mix(bg[k2 * 3 + c] * br, S[c], a) * vg; z = powf(z, 1.32f) * G[c]; z = 1 - expf(-z); out[k2 * 3 + c] = cl(powf(z, 1 / 2.2f) * 255 + dn * 1.2f + .5f, 0, 255); } }
    if (test) { char nm[64]; sprintf(nm, "s%04d.ppm", f); FILE *o = fopen(nm, "wb"); fprintf(o, "P6 %d %d 255\n", W, H); fwrite(out, 1, NP * 3, o); fclose(o); }
    else if (fwrite(out, 1, NP * 3, stdout) != (size_t)NP * 3) return 1;
  }
  return 0;
}
