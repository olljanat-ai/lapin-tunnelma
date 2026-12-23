// Prototype: three candles on a windowsill, snow falling in the blue night outside.
// 30 s seamless loop, 1920x1080, 30 fps.
// Build: gcc -O3 -march=native -ffast-math -fopenmp candles.c -o candles -lm
// Usage: ./candles test 0 300 | ./candles run
// The room is ray marched once, with one light map per flame; each frame mixes those maps by flicker.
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
#define NC 3
typedef struct { float x, y, z; } V;
static inline V v(float a, float b, float c) { V r = {a, b, c}; return r; }
static inline V add(V a, V b) { return v(a.x + b.x, a.y + b.y, a.z + b.z); }
static inline V sub(V a, V b) { return v(a.x - b.x, a.y - b.y, a.z - b.z); }
static inline V mul(V a, float s) { return v(a.x * s, a.y * s, a.z * s); }
static inline float dotp(V a, V b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static inline float len(V a) { return sqrtf(dotp(a, a)); }
static inline V norm(V a) { return mul(a, 1 / (len(a) + 1e-9f)); }
static inline V cross(V a, V b) { return v(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x); }
static inline float cl(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
static inline float ss(float a, float b, float x) { x = cl((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x); }
static inline float mix(float a, float b, float t) { return a + (b - a) * t; }
static inline float hsh(int x, int y, int z) { uint32_t h = (uint32_t)x * 374761393u + (uint32_t)y * 668265263u + (uint32_t)z * 2147483647u; h = (h ^ (h >> 13)) * 1274126177u; h ^= h >> 16; h *= 2246822519u; h ^= h >> 13; return (h & 0xffffff) / 16777216.f; }
static float ns(float x, float y, float z) {
  float fx = floorf(x), fy = floorf(y), fz = floorf(z); int i = fx, j = fy, k = fz;
  x -= fx; y -= fy; z -= fz; x = x * x * (3 - 2 * x); y = y * y * (3 - 2 * y); z = z * z * (3 - 2 * z);
  float a = mix(mix(hsh(i, j, k), hsh(i + 1, j, k), x), mix(hsh(i, j + 1, k), hsh(i + 1, j + 1, k), x), y);
  float b = mix(mix(hsh(i, j, k + 1), hsh(i + 1, j, k + 1), x), mix(hsh(i, j + 1, k + 1), hsh(i + 1, j + 1, k + 1), x), y);
  return mix(a, b, z);
}
static float fbm(float x, float y, float z, int o) { float s = 0, a = .5f, t = 0; for (int i = 0; i < o; i++) { s += a * ns(x, y, z); t += a; a *= .5f; x = x * 2.03f + 7; y = y * 2.03f + 3; z = z * 2.03f + 5; } return s / t; }

// x, z, height, radius
static const float CD[NC][4] = {{-.56f, .02f, .56f, .118f}, {-.10f, .20f, .86f, .108f}, {.33f, -.06f, .40f, .130f}};
#define PLATE .035f
#define GLASS .62f
static V fl[NC]; // flame centres
static float box(V p, V c, V b, float r) { float x = fabsf(p.x - c.x) - b.x, y = fabsf(p.y - c.y) - b.y, z = fabsf(p.z - c.z) - b.z; float o = sqrtf(fmaxf(x, 0) * fmaxf(x, 0) + fmaxf(y, 0) * fmaxf(y, 0) + fmaxf(z, 0) * fmaxf(z, 0)); return o + fminf(fmaxf(x, fmaxf(y, z)), 0) - r; }
typedef struct { float d; int m, id; } Hit;
static Hit map(V p, int det) {
  Hit h = {p.y, 1, 0};
  if (det) { float pl = fabsf(p.z + .30f); h.d += .006f * (1 - ss(0, .008f, pl)) - .0022f * fbm(p.x * 2.2f, 1, p.z * 55, 3); }
  float d;
  // window frame: bottom rail, sides, mullion, cross bar
  d = box(p, v(0, .055f, .58f), v(3, .05f, .06f), .012f); d = fminf(d, box(p, v(.80f, 1, .58f), v(.030f, 2, .045f), .012f)); d = fminf(d, box(p, v(-1.72f, 1, .56f), v(.09f, 2, .08f), .012f)); d = fminf(d, box(p, v(2.4f, 1, .56f), v(.09f, 2, .08f), .012f)); d = fminf(d, box(p, v(0, 1.36f, .58f), v(3, .026f, .040f), .010f));
  if (d < h.d) { h.d = d; h.m = 2; }
  // folded curtain on the left edge
  { float x = p.x + 1.62f, z = p.z - .36f - .05f * sinf(p.x * 34 + .6f * sinf(p.y * 2)); d = fmaxf(fabsf(z) - .012f, x - .30f - .03f * sinf(p.y * 2.3f)) * .5f; if (d < h.d) { h.d = d; h.m = 5; } }
  for (int i = 0; i < NC; i++) {
    float x = p.x - CD[i][0], z = p.z - CD[i][1], r = sqrtf(x * x + z * z), R = CD[i][3], top = PLATE + CD[i][2], y = p.y;
    // plate with a raised rim
    float pd = fmaxf(r - R * 1.75f, fabsf(y - .014f) - .010f) - .004f; float rx = r - R * 1.72f, ry = y - .030f; pd = fminf(pd, sqrtf(rx * rx + ry * ry) - .013f); if (pd < h.d) { h.d = pd; h.m = 3; h.id = i; }
    float a = atan2f(z, x), rim = .016f * (ns(a * 1.3f + 9, i * 3, 2) - .3f), dip = .050f * ss(R * .92f, R * .25f, r), tp = top + rim * ss(R * .5f, R, r) - dip;
    float q1 = r - R - .004f * ns(a * 2, y * 5, i) * det, q2 = y - tp; d = fminf(fmaxf(q1, q2), 0) + sqrtf(fmaxf(q1, 0) * fmaxf(q1, 0) + fmaxf(q2, 0) * fmaxf(q2, 0)) - .008f; d = fmaxf(d, PLATE * .6f - y);
    for (int k = 0; k < 3; k++) { float da = hsh(i, k, 4) * 6.28f, l = CD[i][2] * (.18f + .42f * hsh(i, k, 5)), cx = cosf(da) * R, cz = sinf(da) * R, yy = cl(y, top - l, top - .02f), e = sqrtf((x - cx) * (x - cx) + (z - cz) * (z - cz) + (y - yy) * (y - yy)) - .014f - .008f * ss(top - l + .06f, top - l, y); float s = cl(.5f + .5f * (e - d) / .02f, 0, 1); d = mix(e, d, s) - .02f * s * (1 - s); }
    d *= .8f; if (d < h.d) { h.d = d; h.m = 4; h.id = i; }
    float wy = cl(y, top - .06f, top + .055f), wx = x - .10f * (wy - top) * (i - 1), w = sqrtf(wx * wx + z * z + (y - wy) * (y - wy)) - .0075f; if (w < h.d) { h.d = w; h.m = 6; h.id = i; }
  }
  return h;
}
static V nrm(V p) { float e = .0014f; float a = map(v(p.x + e, p.y - e, p.z - e), 1).d, b = map(v(p.x - e, p.y - e, p.z + e), 1).d, c = map(v(p.x - e, p.y + e, p.z - e), 1).d, d = map(v(p.x + e, p.y + e, p.z + e), 1).d; return norm(v(a - b - c + d, -a - b + c + d, -a + b - c + d)); }
static float shad(V p, V l, int own, float j) { V d = sub(l, p); float D = len(d), t = .02f + .015f * j, r = 1; d = mul(d, 1 / D); for (int i = 0; i < 70 && t < D - .05f; i++) { V q = add(p, mul(d, t)); Hit h = map(q, 0); if ((h.m == 4 || h.m == 6) && h.id == own && D - t < .22f) h.d = .05f; r = fminf(r, 7 * h.d / t); if (r < .005f) return 0; t += cl(h.d * (.6f + .3f * j), .006f, .12f); } r = cl(r, 0, 1); return r * r * (3 - 2 * r); }
static V ro, fw, rt, up; static float th = .205f;
static V rayd(float x, float y) { return norm(add(fw, add(mul(rt, (x / W * 2 - 1) * th * W / H), mul(up, (1 - y / H * 2) * th)))); }
static void proj(V p, float *x, float *y, float *s) { V d = sub(p, ro); float z = dotp(d, fw); *x = (dotp(d, rt) / z / (th * W / H) + 1) * .5f * W; *y = (1 - dotp(d, up) / z / th) * .5f * H; *s = H * .5f / (z * th); }
static float *base, *Lt[NC], *glass, *frost, *outs;
static void statics(void) {
  #pragma omp parallel for schedule(dynamic, 4)
  for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { int k = y * W + x;
    for (int s = 0; s < 4; s++) { float w = .25f; V rd = rayd(x + (s % 2 + .5f) / 2, y + (s / 2 + .5f) / 2); float t = 1.6f; Hit h = {0}; int gone = 0; float tg = (GLASS - ro.z) / rd.z;
      for (int i = 0; i < 160; i++) { V p = add(ro, mul(rd, t)); h = map(p, 0); if (h.d < .02f) h = map(p, 1); if (h.d < .0005f * t * .4f) break; t += h.d * .85f; if (t > tg) { gone = 1; break; } }
      if (gone) { // glass: frost creeps in from the frame
        V p = add(ro, mul(rd, tg)); float ex = fminf(fminf(fabsf(p.x - .80f) - .04f, fabsf(p.x + 1.62f)), fabsf(p.x - 2.3f)), ey = fminf(p.y - .115f, fabsf(p.y - 1.36f) - .035f + .10f), e = fminf(ex, ey);
        float cr = fbm(p.x * 7, p.y * 7, 2, 5), fe = 1 - fabsf(2 * fbm(p.x * 13 + 3 * cr, p.y * 13, 6, 4) - 1); float a = ss(.30f, .0f, e + .30f * (cr - .5f)) * (.35f + .65f * ss(.70f, 1, fe)); glass[k] += w; frost[k] += w * a * .8f; continue; }
      V p = add(ro, mul(rd, t)), n = nrm(p), al, po = add(p, mul(n, .004f)); float sp = 0, shn = 20, f = fbm(p.x * 6, p.y * 6, p.z * 6, 4), sss = 0;
      if (h.m == 1) { float g = fbm(p.x * 1.6f + .4f * f, 3, p.z * 26 + 2 * ns(p.x * 1.2f, 1, p.z * 3), 4), kn = ss(.60f, .75f, g); al = v(mix(.34f, .20f, kn), mix(.185f, .095f, kn), mix(.090f, .042f, kn)); al = mul(al, .75f + .45f * f); sp = .30f; shn = 34; }
      else if (h.m == 2) { al = mul(v(.62f, .60f, .55f), .88f + .2f * f); sp = .10f; shn = 26; }
      else if (h.m == 3) { al = v(.33f, .215f, .085f); sp = .75f; shn = 42; }
      else if (h.m == 4) { al = mul(v(.80f, .74f, .62f), .92f + .12f * f); sp = .10f; shn = 30; sss = 1; }
      else if (h.m == 5) { al = mul(v(.40f, .075f, .060f), .75f + .5f * ns(p.x * 160, p.y * 160, 1)); }
      else al = v(.012f, .010f, .009f);
      float ao = 0, sc = 1; for (int j = 1; j <= 4; j++) { float hh = .018f * j * j; ao += (hh - map(add(p, mul(n, hh)), 0).d) * sc; sc *= .6f; } ao = cl(1 - 3.4f * ao, .06f, 1);
      // blue light from the window
      float win = cl(.35f + .65f * n.z, 0, 1) * ss(-1.8f, .6f, p.z) * ao * .030f + .0016f * ao; if (h.m == 1) win += .010f * powf(cl(1 + rd.y * 1.5f, 0, 1), 3) * ao;
      base[k * 3] += al.x * win * .45f * w; base[k * 3 + 1] += al.y * win * .85f * w; base[k * 3 + 2] += al.z * win * 1.9f * w;
      for (int c = 0; c < NC; c++) { V d = sub(fl[c], p); float D2 = dotp(d, d), D = sqrtf(D2); d = mul(d, 1 / D); float nl = cl((dotp(n, d) + .12f) / 1.12f, 0, 1), sh = nl > 0 ? shad(po, fl[c], c, hsh(x * 2 + s, y, c)) : 0, at = .115f / (D2 + .012f); V hv = norm(sub(d, rd)); float sq = sp * powf(fmaxf(dotp(n, hv), 0), shn) * sh * at, kk = (nl * sh + .035f * ao) * at + (h.m <= 3 ? .060f * ao * ss(2.2f, .2f, sqrtf((p.x - fl[c].x) * (p.x - fl[c].x) + (p.z - fl[c].z) * (p.z - fl[c].z))) : 0); float o[3] = {al.x * kk + sq, (al.y * kk + sq) * .50f, (al.z * kk + sq) * .17f};
        if (sss && h.id == c) { float dep = PLATE + CD[c][2] - p.y, g = expf(-fmaxf(dep, 0) * 6.2f) * 1.15f + expf(-fmaxf(dep, 0) * 2.1f) * .16f; g *= .75f + .25f * cl(-dotp(n, rd), 0, 1); o[0] += g; o[1] += g * .43f; o[2] += g * .11f; }
        if (h.m == 6 && h.id == c) { float g = ss(PLATE + CD[c][2] + .035f, PLATE + CD[c][2] + .055f, p.y) * 2.2f; o[0] += g; o[1] += g * .28f; o[2] += g * .03f; }
        for (int q = 0; q < 3; q++) Lt[c][k * 3 + q] += o[q] * w; }
    } }
  // outside, far out of focus: night sky, forest edge, snow
  #pragma omp parallel for
  for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { float *q = outs + (y * W + x) * 3, h = y / (float)H; float c[3] = {mix(.010f, .040f, h), mix(.024f, .066f, h), mix(.075f, .135f, h)};
    float tr = 0; for (int i = 0; i < 26; i++) { float cx = i * 82 - 60 + 60 * hsh(i, 1, 1), top = 250 + 230 * hsh(i, 2, 1), u = (y - top) / 420; if (u < 0) continue; float a = ss(1.25f, .55f, fabsf(x - cx) / (9 + 78 * u)) * ss(0, .16f, u); tr = 1 - (1 - tr) * (1 - a * .85f); }
    float sn = ss(700, 800, y + 14 * sinf(x * .004f)); for (int k = 0; k < 3; k++) { static const float T[3] = {.0065f, .013f, .031f}, S[3] = {.060f, .092f, .175f}; c[k] = mix(c[k], T[k], tr); c[k] = mix(c[k], S[k], sn); q[k] = c[k]; } }
}
static float wave(float t, float rate, int seed) { float a = TAU * t, r = rate * 30 / TAU; return ns(r * cosf(a) + 40, r * sinf(a) + 40, seed * 3.7f + .5f) * 2 - 1; } // loops exactly; rate = changes per second
// flame at pixel offset, in units of its own height; adds light to c
static void flame(float *c, float px, float py, float h, float sway, float lean, float gain) {
  float y = -py / h; if (y < -.12f || y > 1.0f) return; float yy = cl(y, 0, 1), x = px / h - sway * yy * yy - lean * yy * (1 - yy) * .5f;
  float w = .148f * powf(sinf(3.14159f * powf(cl((y + .07f) / 1.07f, 0, 1), .60f)), .85f) + .0005f, d = fabsf(x) / w; if (d > 1.7f) return;
  float body = ss(1.25f, .55f, d) * ss(1.0f, .955f, y), low = ss(.34f, .10f, y), core = ss(.95f, .1f, d) * ss(.12f, .42f, y) * ss(1.04f, .72f, y);
  float a = body * mix(1, .22f, low) * gain; c[0] += a * (2.6f + 4.2f * core); c[1] += a * (1.25f + 2.9f * core); c[2] += a * (.26f + 1.05f * core);
  float bl = ss(1.5f, .95f, d) * ss(.45f, .85f, d) * ss(.30f, .02f, y) * ss(-.10f, .0f, y) * gain; c[0] += bl * .05f; c[1] += bl * .16f; c[2] += bl * .85f;
}
static void blur(float *f, int w, int h, int r, float *t) {
  for (int it = 0; it < 3; it++) {
    #pragma omp parallel for
    for (int y = 0; y < h; y++) for (int c = 0; c < 3; c++) { float s = 0, *a = f + y * w * 3 + c, *b = t + y * w * 3 + c; for (int x = -r; x <= r; x++) s += a[3 * (x < 0 ? 0 : x)]; for (int x = 0; x < w; x++) { b[3 * x] = s / (2 * r + 1); int p = x + r + 1, q = x - r; s += a[3 * (p >= w ? w - 1 : p)] - a[3 * (q < 0 ? 0 : q)]; } }
    #pragma omp parallel for
    for (int x = 0; x < w * 3; x++) { float s = 0; for (int y = -r; y <= r; y++) s += t[(y < 0 ? 0 : y) * w * 3 + x]; for (int y = 0; y < h; y++) { f[y * w * 3 + x] = s / (2 * r + 1); int p = y + r + 1, q = y - r; s += t[(p >= h ? h - 1 : p) * w * 3 + x] - t[(q < 0 ? 0 : q) * w * 3 + x]; } } }
}
int main(int argc, char **a) {
  int test = argc > 1 && !strcmp(a[1], "test"); ro = v(0, .98f, -3.45f); fw = norm(sub(v(0, .575f, .15f), ro)); rt = norm(cross(v(0, 1, 0), fw)); up = cross(fw, rt);
  base = calloc(NP * 3, 4); outs = calloc(NP * 3, 4); glass = calloc(NP, 4); frost = calloc(NP, 4);
  for (int i = 0; i < NC; i++) { Lt[i] = calloc(NP * 3, 4); fl[i] = v(CD[i][0], PLATE + CD[i][2] + .125f, CD[i][1]); }
  statics(); fprintf(stderr, "scene ready\n");
  int w4 = W / 4, h4 = H / 4; float *img = malloc(NP * 12), *G = malloc(w4 * h4 * 12), *G2 = malloc(w4 * h4 * 12), *tmp = malloc(w4 * h4 * 12), *A = malloc(NP * 4); uint8_t *out = malloc(NP * 3);
  for (int f = 0; f < NF; f++) {
    if (test) { int ok = 0; for (int i = 2; i < argc; i++) ok |= atoi(a[i]) == f; if (!ok) continue; }
    float t = f / (float)NF, gl[NC], sw[NC], ln[NC], ht[NC], draft = wave(t, .35f, 90);
    for (int i = 0; i < NC; i++) { float calm = ss(-.1f, .7f, wave(t, .22f, 20 + i)); ht[i] = 1 + .045f * wave(t, .8f, i) + (.03f + .06f * calm) * wave(t, 3.2f, 10 + i); sw[i] = .05f * draft + .045f * wave(t, .7f, 30 + i) + .035f * calm * wave(t, 2.6f, 40 + i); ln[i] = .10f * wave(t, 1.5f, 50 + i); gl[i] = 1 + .9f * (ht[i] - 1) + .035f * wave(t, 5, 60 + i) * calm; }
    // soft snow outside the glass
    memset(A, 0, NP * 4);
    for (int l = 0; l < 3; l++) { static const float Y[3][4] = {{260, 4, .20f, 2}, {110, 7.5f, .17f, 3}, {26, 15, .11f, 4}};
      for (int i = 0; i < Y[l][0]; i++) { float r = Y[l][1] * (.7f + .6f * hsh(i, l, 62)), al = Y[l][2] * (.5f + .7f * hsh(i, l, 63)), y = hsh(i, l, 61) + Y[l][3] * t, x = hsh(i, l, 60) * (W + 200) - 100 + r * 4 * sinf(TAU * ((1 + i % 3) * t + hsh(i, l, 66))); y = (y - floorf(y)) * (H + 80) - 40;
        for (int yy = y - r - 2; yy <= y + r + 2; yy++) for (int xx = x - r - 2; xx <= x + r + 2; xx++) if (xx >= 0 && yy >= 0 && xx < W && yy < H) { float dx = xx + .5f - x, dy = yy + .5f - y, m = al * ss(r + 1.5f, r - 1.5f, sqrtf(dx * dx + dy * dy)); A[yy * W + xx] = 1 - (1 - A[yy * W + xx]) * (1 - m); } } }
    float X[NC], Yy[NC], S[NC], RX[NC], RY[NC], RS[NC];
    for (int i = 0; i < NC; i++) { V b = v(CD[i][0], PLATE + CD[i][2] + .030f, CD[i][1]); proj(b, X + i, Yy + i, S + i); b.z = 2 * GLASS - b.z; proj(b, RX + i, RY + i, RS + i); }
    #pragma omp parallel for schedule(dynamic, 8)
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { int k = y * W + x; float *q = img + k * 3; for (int c = 0; c < 3; c++) q[c] = base[k * 3 + c] + Lt[0][k * 3 + c] * gl[0] + Lt[1][k * 3 + c] * gl[1] + Lt[2][k * 3 + c] * gl[2];
      if (glass[k] > 0) { float g[3], fr = frost[k]; static const float SN[3] = {.20f, .27f, .42f}, FR[3] = {.085f, .100f, .150f}; float warm = 0; for (int i = 0; i < NC; i++) { float dx = (x - X[i]) / 330, dy = (y - Yy[i] + 60) / 330; warm += gl[i] * expf(-(dx * dx + dy * dy)); }
        for (int c = 0; c < 3; c++) { static const float WA[3] = {.16f, .078f, .026f}; g[c] = mix(outs[k * 3 + c], SN[c], A[k]); g[c] = mix(g[c], FR[c] + WA[c] * warm * .8f, fr) + WA[c] * warm * .045f; }
        for (int i = 0; i < NC; i++) flame(g, x + .5f - RX[i], y + .5f - RY[i], .235f * ht[i] * RS[i], sw[i], ln[i], .035f);
        for (int c = 0; c < 3; c++) q[c] += g[c] * glass[k]; }
      for (int i = 0; i < NC; i++) flame(q, x + .5f - X[i], y + .5f - Yy[i], .235f * ht[i] * S[i], sw[i], ln[i], gl[i]); }
    #pragma omp parallel for
    for (int y = 0; y < h4; y++) for (int x = 0; x < w4; x++) for (int c = 0; c < 3; c++) { float s = 0; for (int j = 0; j < 4; j++) for (int i = 0; i < 4; i++) s += fminf(img[((y * 4 + j) * W + x * 4 + i) * 3 + c], 6); G[(y * w4 + x) * 3 + c] = s / 16; }
    blur(G, w4, h4, 5, tmp); memcpy(G2, G, w4 * h4 * 12); blur(G2, w4, h4, 34, tmp);
    #pragma omp parallel for
    for (int y = 0; y < H; y++) { float fy = cl((y + .5f) / 4 - .5f, 0, h4 - 1.01f); int j = fy; fy -= j; for (int x = 0; x < W; x++) { float fx = cl((x + .5f) / 4 - .5f, 0, w4 - 1.01f); int i = fx; fx -= i; int k0 = (j * w4 + i) * 3; float vx = (x - W / 2) / (float)W, vy = (y - H / 2) / (float)H, vg = 1 - .8f * (vx * vx + vy * vy), dn = hsh(x, y, f) - .5f;
      for (int c = 0; c < 3; c++) { int q = k0 + c;
        #define BB(M) ((M[q] * (1 - fx) + M[q + 3] * fx) * (1 - fy) + (M[q + w4 * 3] * (1 - fx) + M[q + w4 * 3 + 3] * fx) * fy)
        float z = (img[(y * W + x) * 3 + c] + .07f * BB(G) + .26f * BB(G2)) * vg * 1.15f; z = 1 - expf(-z); out[(y * W + x) * 3 + c] = cl(powf(z, 1 / 2.2f) * 255 + dn * 1.3f + .5f, 0, 255); } } }
    if (test) { char nm[64]; sprintf(nm, "c%04d.ppm", f); FILE *o = fopen(nm, "wb"); fprintf(o, "P6 %d %d 255\n", W, H); fwrite(out, 1, NP * 3, o); fclose(o); }
    else if (fwrite(out, 1, NP * 3, stdout) != (size_t)NP * 3) return 1;
  }
  return 0;
}
