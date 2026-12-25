// App icon: northern lights and a cabin. Everything is drawn here, so no bought or downloaded models are in it
// (the licence of the spruces in the videos forbids use in a logo). Based on the first version of the aurora scene.
// Build: gcc -O3 -march=native -ffast-math -fopenmp icon.c -o icon -lm
// Usage: ./icon test 300        writes the still a0300.ppm. Launchers show about the middle two thirds.
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define W 1080
#define H 1080
#define NF 900
#ifndef YH
#define YH 700          // horizon row
#define CX 470          // cabin: place and size
#define CS 3.3f
#define FAR 1.7f         // height of the far forest
#define TREES {{795, 905, 600}, {925, 965, 800}, {120, 1010, 330}}
#endif
//         // horizon row
#define FOC 760.f
#define W2 (W / 2)
#define S2 (YH / 2 + 2) // sky rows at half size
#define W8 (W / 8)
#define H8 (YH / 8 + 2)
#define TAU 6.2831853f
#define NC 3
#define TX 4096         // table size over x in [-9, 9]
#define XR 9.f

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
static float *fa(size_t n) { return calloc(n, 4); }

// ---- static scene: colour = base + ambient*amb + lamp; cover hides the sky and reflections ----
static float *base, *amb, *cover, *refl, *stars, *lampm;

typedef struct { float x, y, h, w; int s; } Tree;
// returns 0 outside, else 1 + snow amount (0..1)
static float tree(const Tree *t, float x, float y) {
  float v = (y - (t->y - t->h)) / t->h; if (v < 0 || v > 1.02f) return 0;
  float dx = x - t->x - sinf(v * 3 + t->s) * t->w * .03f, ax = fabsf(dx);
  if (v > .94f) return ax < t->w * .045f ? 1.f : 0;
  float side = dx > 0 ? 1 : 0, n = 13 + (t->s % 5), q = v * n + side * .4f + hsh(t->s, side, 3), i = floorf(q), f = q - i;
  float len = t->w * .5f * powf(v, .85f) * (.72f + .5f * hsh(t->s, (int)i, side + 5));
  float edge = len * (.36f + .64f * f) * (1 - .25f * ns(x * .35f, y * .35f, t->s)) + 1.2f * (1 - v);
  float droop = f - .35f * ax / (len + 1);
  if (ax > edge) return 0;
  float snow = ss(.42f, .05f, droop + .30f * (ns(x * .22f, y * .3f, t->s + 9) - .3f)) * ss(.05f, .4f, ax / (edge + 1) + .25f);
  return 1 + snow * .98f;
}
static void statics(void) {
  #pragma omp parallel for schedule(dynamic, 8)
  for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
    int k = y * W + x; float B[3] = {0}, A[3] = {0}, cv = 0, rf = 0, lm = 0;
    for (int s = 0; s < 9; s++) {
      float X = x + (s % 3 + .5f) / 3, Y = y + (s / 3 + .5f) / 3, b[3] = {0}, a[3] = {0}, c = 0, r = 0, l = 0;
      // fells
      float r1 = YH - 20 - 78 * powf(fbm(X * .0021f + 3, 1.5f, 0, 5), 1.4f) * 1.9f * (.55f + .45f * sinf(X * .0031f + .6f));
      float r2 = YH - 4 - 34 * fbm(X * .006f + 40, 7.5f, 0, 5);
      if (Y > r1 && Y < YH) { c = 1; float sh = .55f + .6f * fbm(X * .02f, Y * .05f, 4, 4) + .25f * (Y - r1) / 80; b[0] = .010f; b[1] = .016f; b[2] = .031f; a[0] = a[1] = a[2] = .13f * sh; }
      if (Y > r2 && Y < YH) { c = 1; b[0] = .006f; b[1] = .010f; b[2] = .018f; a[0] = a[1] = a[2] = .035f * (.6f + .8f * ns(X * .3f, Y * .3f, 2)); }
      // lake: perspective ground
      if (Y >= YH) {
        c = 1; float d = 1.f / ((Y - YH) / FOC + .0035f), gx = (X - W / 2) / FOC * d, gz = d;
        float drift = fbm(gx * .55f, gz * .16f, 11, 5), fine = fbm(gx * 2.6f, gz * .9f, 5, 4);
        float snow = ss(.46f, .60f, drift + .12f * (fine - .5f));
        float cr = 1 - fabsf(2 * fbm(gx * .42f + 5, gz * .21f, 21, 4) - 1), cr2 = 1 - fabsf(2 * fbm(gx * .9f + 15, gz * .5f, 31, 3) - 1);
        float crack = (ss(.975f, 1, cr) + .6f * ss(.982f, 1, cr2)) * (1 - snow) * ss(900, 60, d);
        float al = mix(.045f + .06f * fine, .34f + .20f * fine, snow) + .20f * crack;
        b[0] = al * .050f; b[1] = al * .075f; b[2] = al * .125f; a[0] = a[1] = a[2] = al;
        float fr = powf(ss(420, 0, Y - YH), 1.3f); r = mix(.20f, .62f, fr) * mix(1, .16f, snow) * (.75f + .5f * fine);
        // light from the cabin window on the ice
        float lx = (X - CX) / (22 * CS + (Y - YH) * .30f); l = expf(-lx * lx) * expf(-(Y - YH) / (40.f * CS)) * (.25f + .9f * ns(X * .05f, Y * .45f, 3)) * .5f;
      }
      // far shore: bank, forest, cabin
      float bank = YH - 3 - 5 * fbm(X * .01f, 3, 3, 3), bankb = YH + 4 + 4 * fbm(X * .012f, 9, 3, 3);
      for (int i = 0; i < 170; i++) { Tree t = {i * 6.8f + 16 * hsh(i, 1, 1) - 20, bank + 3, 0, 0, i}; float g = ns(t.x * .004f, 5, 5); t.h = FAR * (24 + 44 * hsh(i, 2, 1)) * (.35f + 1.1f * g); t.w = t.h * .34f; if (fabsf(t.x - CX) < 48 * CS) continue; if (fabsf(X - t.x) > t.w) continue; float v = tree(&t, X, Y); if (v > 0) { c = 1; r = l = 0; float sn = v - 1; for (int q = 0; q < 3; q++) { b[q] = mix(.0035f, .016f, sn) * (q == 2 ? 1.6f : 1); a[q] = mix(.012f, .15f, sn); } } }
      if (Y > bank && Y < bankb) { c = 1; r = 0; b[0] = .018f; b[1] = .027f; b[2] = .045f; a[0] = a[1] = a[2] = .34f; float lx = (X - CX) / (60 * CS); l = .5f * expf(-lx * lx); }
      // cabin
      { float u = (X - CX) / CS, w = (Y - (YH - 4)) / CS, roof = -30 - 20 + fabsf(u) * .52f;
        // chimney with a cap of snow, log wall up to the roof, windows, and thick snow on the roof
        if (fabsf(u - 21) < 4.5f && w > -57 && w < -34) { c = 1; r = l = 0; int cap = w < -53; b[0] = cap ? .020f : .007f; b[1] = cap ? .030f : .006f; b[2] = cap ? .050f : .006f; a[0] = a[1] = a[2] = cap ? .5f : .03f; }
        if (fabsf(u) < 40 && w > roof + 4 && w < 3) { c = 1; r = 0; float lg = .55f + .45f * fabsf(sinf(w * .62f)); b[0] = .009f * lg; b[1] = .006f * lg; b[2] = .005f * lg; a[0] = a[1] = a[2] = .035f * lg; l = .035f * lg * (1 + 1.2f * expf(-(w + 13) * (w + 13) / 120));
          for (int q = -1; q <= 1; q += 2) { float wu = u - q * 17, ww = w + 13; if (fabsf(wu) < 9.2f && fabsf(ww) < 8.7f) l = .22f; if (fabsf(wu) < 7.8f && fabsf(ww) < 7.3f) l = (fabsf(wu) < .8f || fabsf(ww) < .8f) ? .25f : 3.2f + .10f * (ww + 7); } }
        if (fabsf(u) < 51 && w > roof + 9 && w < roof + 12) { c = 1; r = 0; b[0] = b[1] = b[2] = .003f; a[0] = a[1] = a[2] = .01f; l = .02f; }
        { float eave = 51 - 2.5f * ss(3, 0, w - roof) - 2.5f * ss(6, 9, w - roof), top = roof - 1.5f * ss(16, 0, fabsf(u)) * -1; if (fabsf(u) < eave && w > top && w < roof + 9) { c = 1; r = l = 0; float sh = 1 - .45f * ss(3, 9, w - roof); b[0] = .030f * sh; b[1] = .044f * sh; b[2] = .070f * sh; a[0] = a[1] = a[2] = .72f * sh; } } }
      // near bank and spruces
      float nb = 1012 + 34 * sinf(X * .0021f + 1.2f) - 26 * fbm(X * .004f, 2, 8, 4) - 46 * powf(fabsf(X - W / 2) / (W / 2), 2.4f);
      if (Y > nb) { c = 1; r = l = 0; float al = .36f + .30f * fbm(X * .012f, Y * .03f, 9, 5) + .14f * ss(26, 0, Y - nb); b[0] = al * .045f; b[1] = al * .068f; b[2] = al * .115f; a[0] = a[1] = a[2] = al * .95f; }
      for (int q = 0; q < 3; q++) { B[q] += b[q] / 9; A[q] += a[q] / 9; } cv += c / 9; rf += r / 9; lm += l / 9;
    }
    for (int q = 0; q < 3; q++) { base[k * 3 + q] = B[q]; } amb[k] = A[1]; cover[k] = cv; refl[k] = rf; lampm[k] = lm;
  }
  for (int i = 0; i < 2600; i++) { float x = hsh(i, 1, 77) * W, y = hsh(i, 2, 77) * YH, m = powf(hsh(i, 3, 77), 11) * 2.4f + .08f, R = .55f + .5f * hsh(i, 4, 77) * ss(.3f, 1, m);
    for (int yy = y - 3; yy <= y + 3; yy++) for (int xx = x - 3; xx <= x + 3; xx++) if (xx >= 0 && yy >= 0 && xx < W && yy < YH) { float dx = xx + .5f - x, dy = yy + .5f - y; stars[yy * W + xx] += m * expf(-(dx * dx + dy * dy) / (R * R)); } }
}
// Near spruces: painted branch by branch with soft dots, back to front.
static void dot(float x, float y, float r, float al, float b0, float b1, float b2, float a) {
  for (int yy = y - r - 1; yy <= y + r + 1; yy++) for (int xx = x - r - 1; xx <= x + r + 1; xx++) if (xx >= 0 && yy >= 0 && xx < W && yy < H) {
    float dx = xx + .5f - x, dy = yy + .5f - y, m = al * ss(r + .6f, r - .6f, sqrtf(dx * dx + dy * dy)); if (m <= 0) continue;
    int k = yy * W + xx; base[k * 3] = mix(base[k * 3], b0, m); base[k * 3 + 1] = mix(base[k * 3 + 1], b1, m); base[k * 3 + 2] = mix(base[k * 3 + 2], b2, m);
    amb[k] = mix(amb[k], a, m); cover[k] = mix(cover[k], 1, m); refl[k] *= 1 - m; lampm[k] *= 1 - m; }
}
static void spruce(float cx, float by, float h, int id) {
  float hw = h * .125f; int rows = h / 9;
  for (int i = 0; i < 60; i++) { float v = i / 60.f; dot(cx + sinf(v * 3 + id) * hw * .06f, by - h * .12f * v, h * .012f, 1, .0030f, .0032f, .0042f, .035f); }
  for (int j = 0; j < rows; j++) {
    float v = 1 - j / (float)rows, y0 = by - h * .06f - (h * .94f) * (1 - v), trunk = cx + sinf(v * 3 + id) * hw * .06f; // v: 1 bottom, 0 top
    float prof = hw * (.05f + .95f * powf(v, .62f)) * (.80f + .35f * hsh(j, id, 1)); int nb = 9;
    for (int b = 0; b < nb; b++) {
      float az = (b + hsh(j, b, id)) / nb * 3.14159f, c = cosf(az), fr = sinf(az), L = prof * (.72f + .5f * hsh(j, b, id + 50)); int m = 5 + L / 2.2f;
      for (int pass = 0; pass < 2; pass++) for (int i = 0; i <= m; i++) {
        float q = i / (float)m, X = trunk + c * L * q, Y = y0 + L * (.10f * q + .52f * q * q) + fr * L * .22f * q, th = (1.6f + L * .040f) * (1 - .55f * q), h1 = hsh(i, j * 16 + b, id + 7), h2 = hsh(i, j * 16 + b, id + 8);
        if (!pass) { for (int z = 0; z < 3; z++) { float g = hsh(i * 3 + z, j * 16 + b, id + 9); dot(X + (g - .5f) * 3.5f, Y + z * L * .055f * (1 - .4f * q) + g * 2, th * (.75f - .15f * z), .85f, .0016f + .0016f * g, .0026f + .0022f * g, .0042f + .003f * g, .010f + .028f * g); } }
        else { float cover = ns(X * .045f, Y * .05f, id + 3) + .22f * fr - .10f * q; if (cover < .34f) continue; float sh = .55f + .45f * h1; dot(X + (h2 - .5f) * 2, Y - th * .75f, th * (.62f + .55f * h1), .80f, .015f * sh, .023f * sh, .041f * sh, (.17f + .17f * fr) * sh); }
      } } }
}
static void spruces(void) {
  float t[][3] = TREES;
  for (int i = 0; i < (int)(sizeof t / sizeof *t); i++) { for (int q = 0; q < 40; q++) { float a = hsh(q, i, 90) * 2 - 1; dot(t[i][0] + a * t[i][2] * .085f, t[i][1] + 2 + 5 * hsh(q, i, 91), t[i][2] * .012f, .10f, .008f, .012f, .021f, .15f); } spruce(t[i][0], t[i][1], t[i][2], i * 7 + 3); }
}
// ---- aurora ----
static float Cz[NC][TX], Br[NC][TX], Yb[NC][TX], Ln[NC][TX];
static void tables(float t) {
  float c = cosf(TAU * t), s = sinf(TAU * t);
  static const float z0[NC] = {3.0f, 4.7f, 7.2f};
  #pragma omp parallel for collapse(2)
  for (int k = 0; k < NC; k++) for (int i = 0; i < TX; i++) {
    float x = (i / (float)TX * 2 - 1) * XR, p = k * 2.1f;
    Cz[k][i] = z0[k] + .62f * sinf(.62f * x + p + TAU * t) + .40f * sinf(1.35f * x + 1.7f * p - TAU * t) + .20f * sinf(2.9f * x + .6f + p + TAU * 2 * t) + .085f * sinf(6.1f * x + p - TAU * 2 * t);
    float env = ns(x * .42f + p * 3 + .5f * c, p + .5f * s, 1.5f), ray = ns(x * 5.5f + p * 9 + 1.1f * c, 1.1f * s + p, 4.5f), fine = ns(x * 19 + p + 1.6f * s, 1.6f * c + p, 8.5f), glint = .5f + .5f * sinf(1.1f * x + p - TAU * 2 * t);
    Br[k][i] = ss(.22f, .72f, env) * (.30f + 1.15f * powf(ray, 1.6f) + .28f * fine) * (.55f + .75f * glint) * (k == 0 ? .75f : k == 1 ? 1.15f : .9f);
    Yb[k][i] = .92f + .10f * k + .10f * sinf(1.9f * x + p + TAU * t);
    Ln[k][i] = .22f + .75f * ray * (.5f + env);
  }
}
static void aurora(float *o) {
  #pragma omp parallel for schedule(dynamic, 4)
  for (int j = 0; j < S2; j++) for (int i = 0; i < W2; i++) {
    float dx = (i * 2 + 1 - W / 2) / FOC, dy = (YH - (j * 2 + 1)) / FOC, r = 0, g = 0, b = 0; float *q = o + (j * W2 + i) * 3;
    if (dy > .02f) for (float s = 1.7f; s < 9.2f; s *= 1.018f) {
      float x = dx * s, y = dy * s; if (y < .75f) continue; if (y > 4.2f) break;
      float fx = (x / XR + 1) * .5f * TX; if (fx < 0 || fx >= TX - 1) continue; int a = fx; fx -= a;
      for (int k = 0; k < NC; k++) {
        float d = (s - mix(Cz[k][a], Cz[k][a + 1], fx)) / (.055f + .012f * s); d *= d; if (d > 7) continue;
        float u = y - mix(Yb[k][a], Yb[k][a + 1], fx); if (u < -.03f) continue;
        float I = expf(-d) * mix(Br[k][a], Br[k][a + 1], fx) * ss(-.03f, .15f, u) * expf(-u / mix(Ln[k][a], Ln[k][a + 1], fx)) * s * .018f;
        float v = ss(.25f, 1.5f, u), m = ss(.10f, .0f, u);
        r += I * (.10f + .75f * v + .24f * m); g += I * (1.0f - .72f * v - .20f * m); b += I * (.34f + .62f * v + .10f * m);
      } }
    q[0] = r * 6.4f; q[1] = g * 6.4f; q[2] = b * 6.4f;
  }
}
static void blur(float *f, int w, int h, int r, float *t) {
  for (int it = 0; it < 3; it++) {
    #pragma omp parallel for
    for (int y = 0; y < h; y++) for (int c = 0; c < 3; c++) { float s = 0, *a = f + y * w * 3 + c, *b = t + y * w * 3 + c; for (int x = -r; x <= r; x++) s += a[3 * (x < 0 ? 0 : x)]; for (int x = 0; x < w; x++) { b[3 * x] = s / (2 * r + 1); int p = x + r + 1, q = x - r; s += a[3 * (p >= w ? w - 1 : p)] - a[3 * (q < 0 ? 0 : q)]; } }
    #pragma omp parallel for
    for (int x = 0; x < w * 3; x++) { float s = 0; for (int y = -r; y <= r; y++) s += t[(y < 0 ? 0 : y) * w * 3 + x]; for (int y = 0; y < h; y++) { f[y * w * 3 + x] = s / (2 * r + 1); int p = y + r + 1, q = y - r; s += t[(p >= h ? h - 1 : p) * w * 3 + x] - t[(q < 0 ? 0 : q) * w * 3 + x]; } }
  }
}
static inline void samp(const float *f, int w, int h, float x, float y, float *o) {
  x = cl(x, 0, w - 1.01f); y = cl(y, 0, h - 1.01f); int i = x, j = y; x -= i; y -= j; const float *q = f + (j * w + i) * 3;
  for (int c = 0; c < 3; c++) o[c] = (q[c] * (1 - x) + q[c + 3] * x) * (1 - y) + (q[c + w * 3] * (1 - x) + q[c + 3 + w * 3] * x) * y;
}
int main(int n, char **v) {
  int test = n > 1 && !strcmp(v[1], "test"), NP = W * H;
  base = fa(NP * 3); amb = fa(NP); cover = fa(NP); refl = fa(NP); stars = fa(NP); lampm = fa(NP);
  statics(); spruces(); fprintf(stderr, "scene ready\n");
  float *A = fa(W2 * S2 * 3), *G = fa(W8 * H8 * 3), *tmp = fa(W2 * S2 * 3); uint8_t *out = malloc(NP * 3);
  for (int f = 0; f < NF; f++) {
    if (test) { int ok = 0; for (int i = 2; i < n; i++) ok |= atoi(v[i]) == f; if (!ok) continue; }
    float t = f / (float)NF; tables(t); aurora(A); blur(A, W2, S2, 1, tmp);
    float m[3] = {0};
    for (int j = 0; j < H8; j++) for (int i = 0; i < W8; i++) for (int c = 0; c < 3; c++) { float s = 0; for (int b = 0; b < 4; b++) for (int a = 0; a < 4; a++) { int y = j * 4 + b; if (y >= S2) y = S2 - 1; s += A[(y * W2 + i * 4 + a) * 3 + c]; } G[(j * W8 + i) * 3 + c] = s / 16; m[c] += s / 16 / (W8 * H8); }
    blur(G, W8, H8, 5, tmp);
    float lamp = 1 + .05f * sinf(TAU * 9 * t) + .035f * sinf(TAU * 23 * t + 1);
    #pragma omp parallel for schedule(dynamic, 8)
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
      int k = y * W + x; float c[3], a[3], g[3];
      if (y < YH) {
        samp(A, W2, S2, x * .5f - .25f, y * .5f - .25f, a); samp(G, W8, H8, x / 8.f - .44f, y / 8.f - .44f, g);
        float h = y / (float)YH, tw = 1 + .35f * sinf(TAU * (3 + (int)(hsh(x / 6, y / 6, 1) * 9)) * t + 20 * hsh(x / 6, y / 6, 2));
        float st = stars[k] * tw * ss(1.0f, .75f, h);
        c[0] = mix(.0035f, .012f, h * h) + st * .9f; c[1] = mix(.0060f, .024f, h * h) + st * .95f; c[2] = mix(.0165f, .046f, h * h) + st * 1.1f;
        for (int q = 0; q < 3; q++) c[q] = (c[q] + a[q] + .30f * g[q]) * (1 - cover[k]);
      } else c[0] = c[1] = c[2] = 0;
      float gy = y < YH ? y : 2 * YH - y; samp(G, W8, H8, x / 8.f, cl(gy, 0, YH) / 8.f * .8f, g);
      for (int q = 0; q < 3; q++) c[q] += base[k * 3 + q] + amb[k] * (m[q] * .62f + g[q] * .16f);
      if (refl[k] > 0) { float d = y - YH, s[3] = {0}, wob = 5 * (ns(x * .02f, y * .15f, 1) - .5f) * (1 + d * .02f);
        for (int i = -2; i <= 2; i++) { samp(G, W8, H8, (x + wob) / 8.f, (YH - d * (1.05f + .22f * i)) / 8.f, a); for (int q = 0; q < 3; q++) s[q] += a[q] / 5; }
        for (int q = 0; q < 3; q++) c[q] += refl[k] * (s[q] + (q == 2 ? .035f : .014f)); }
      float L = lampm[k] * lamp; c[0] += L * .62f; c[1] += L * .30f; c[2] += L * .075f;
      float gx = (x - CX) / (80.f * CS), gz = (y - (YH - 22 * CS)) / (44.f * CS), gl = .018f * expf(-(gx * gx + gz * gz)) * lamp; c[0] += gl; c[1] += gl * .48f; c[2] += gl * .12f;
      float vx = (x - W / 2) / (float)W, vy = (y - H / 2) / (float)H, vg = 1 - .55f * (vx * vx + vy * vy), dn = hsh(x, y, f) - .5f;
      for (int q = 0; q < 3; q++) { float z = 1 - expf(-c[q] * vg * 1.25f); out[k * 3 + q] = cl(powf(z, 1 / 2.2f) * 255 + dn * 1.3f + .5f, 0, 255); }
    }
    if (test) { char nm[64]; sprintf(nm, "a%04d.ppm", f); FILE *o = fopen(nm, "wb"); fprintf(o, "P6 %d %d 255\n", W, H); fwrite(out, 1, NP * 3, o); fclose(o); }
    else if (fwrite(out, 1, NP * 3, stdout) != (size_t)NP * 3) return 1;
  }
  return 0;
}
