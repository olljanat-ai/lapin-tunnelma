// Reindeer mother and calf from code. Proportions measured from a photo of a walking female (shoulder hump = 0.95 m).
// Pictures:       reindeer W H x0 y0 width yaw hairs out.raw
// Blender model:  reindeer model CALF hairs out.rdr        (read by blender/forest_reindeer/reindeer_model.py)
// Bones as text:  reindeer bones out.txt                    (read by blender/forest_reindeer/skeletons.py)
// All read one line a frame from the standard input: calf(0/1) time_s distance_m walk(0-1) head_down(0-1)
// A longer line, from blender/forest_reindeer/move.py, places each foot by itself. After those five: slope of the back, head turned
// (radians, + = to its right), right ear, left ear, tail (0-1), and for the right hind, right front, left hind and left front foot:
// metres forward, height of the ground, lift, metres to the right, folded (0-1), heel up (0-1). The feet are in real metres.
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <omp.h>
typedef struct{float x,y,z;}V;
static inline V v(float x,float y,float z){V a={x,y,z};return a;}
static inline V add(V a,V b){return v(a.x+b.x,a.y+b.y,a.z+b.z);} static inline V sub(V a,V b){return v(a.x-b.x,a.y-b.y,a.z-b.z);}
static inline V mul(V a,float s){return v(a.x*s,a.y*s,a.z*s);} static inline float dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
static inline V crs(V a,V b){return v(a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x);}
static inline float len(V a){return sqrtf(dot(a,a));} static inline V nrm(V a){return mul(a,1/(len(a)+1e-9f));}
static inline float cl(float x,float a,float b){return x<a?a:x>b?b:x;} static inline float mx(float a,float b,float t){return a+(b-a)*t;}
static inline float ss(float a,float b,float x){x=cl((x-a)/(b-a),0,1);return x*x*(3-2*x);}
static float h3(int x,int y,int z){unsigned h=x*374761393u+y*668265263u+z*2147483647u;h=(h^(h>>13))*1274126177u;return((h^(h>>16))&0xffffff)/16777215.f;}
static float noise(V p){int i=floorf(p.x),j=floorf(p.y),k=floorf(p.z);float u=p.x-i,w=p.y-j,q=p.z-k;u=u*u*(3-2*u);w=w*w*(3-2*w);q=q*q*(3-2*q);
 return mx(mx(mx(h3(i,j,k),h3(i+1,j,k),u),mx(h3(i,j+1,k),h3(i+1,j+1,k),u),w),mx(mx(h3(i,j,k+1),h3(i+1,j,k+1),u),mx(h3(i,j+1,k+1),h3(i+1,j+1,k+1),u),w),q);}
enum{BODY,NECK,HEAD,NOSE,TAIL,LEG,ANT,EYE,SOCK,HOOF,MANE,EAR};
typedef struct{V a,b;float ra,rb,fz,k;int c,g;}Part;
typedef struct{Part p[400];int n;}Pose;
static int calf,grp;static Pose*Q;                 // grp: 0 trunk, neck and head, 1 legs
static void cone(V a,float ra,V b,float rb,float fz,float k,int c){Part p={a,b,ra,rb,fz,k,c,grp};Q->p[Q->n++]=p;}
static V ik(V a,V c,float l1,float l2,float dir){V d=sub(c,a);d.z=0;float L=cl(len(d),fabsf(l1-l2)+.001f,(l1+l2)*.998f);V u=nrm(d);
 float x=(L*L+l1*l1-l2*l2)/(2*L),y=sqrtf(fmaxf(0,l1*l1-x*x));V n=v(-u.y*dir,u.x*dir,0);V r=add(add(a,mul(u,x)),mul(n,y));r.z=mx(a.z,c.z,.5f);return r;}
static float gait(float ph,float duty,float S,float lift,float*up,float*fold){ph-=floorf(ph);*fold=0;if(ph<duty){*up=0;return S*(.5f-ph/duty);}
 float s=(ph-duty)/(1-duty);*up=lift*powf(sinf(3.14159f*powf(s,.75f)),1.2f);*fold=sinf(3.14159f*powf(s,.7f));return S*(-.5f+s*s*(3-2*s));}
static struct{int on;float slope,turn,ear[2],tail,f[4][6];}rig;static float stretch[4];   // the longer line, and the most that a leg was stretched
static int line(int*c,float*t,float*d,float*w,float*hd){char s[1024];float a[34];while(fgets(s,sizeof s,stdin)){int n=0;char*p=s,*e;for(;n<34;n++){a[n]=strtof(p,&e);if(e==p)break;p=e;}if(n<5)continue;
 *c=a[0];*t=a[1];*d=a[2];*w=a[3];*hd=a[4];rig.on=n==34;if(rig.on)memcpy(&rig.slope,a+5,29*4);return 1;}return 0;}
static V spin(V p,V o,float a){float c=cosf(a),s=sinf(a);p=sub(p,o);return add(o,v(p.x*c-p.z*s,p.y,p.x*s+p.z*c));}   // to its right, round an upright axis
static V face0,face1;                             // poll and direction of the face in the resting pose, for the colours
static float wob(float a,float b,int s){float m=ss(.03f,.15f,fabsf(a)+fabsf(b));return m*.018f*(h3((int)(a*900),(int)(b*900),s*7+3)-.5f);}
static void spline(V*q,int n,float r0,float r1,int c,float k){for(int i=0;i<n-1;i++)for(int j=0;j<5;j++){V a=q[i?i-1:0],b=q[i],d=q[i+1],e=q[i+2<n?i+2:n-1];V o[2];
  for(int m=0;m<2;m++){float t=(j+m)/5.f,t2=t*t,t3=t2*t;o[m]=mul(add(add(mul(b,2),mul(sub(d,a),t)),add(mul(add(sub(mul(a,2),mul(b,5)),sub(mul(d,4),e)),t2),mul(add(sub(mul(b,3),a),sub(e,mul(d,3))),t3))),.5f);}
  float u=(i+j/5.f)/(n-1),w=(i+(j+1)/5.f)/(n-1);  // uneven thickness, the same where two pieces meet
  #define KNOB(M) (.94f+.12f*h3(M,(int)(r0*1e4f),n))
  cone(o[0],mx(r0,r1,u)*KNOB(i*5+j),o[1],mx(r0,r1,w)*KNOB(i*5+j+1)*(i==n-2&&j==4?.40f:1),1,k,c);}}   // worn to a point
// Walk measured from a video of a walking female, 25 pictures a second: one cycle 0.96 s and 1.31 shoulder heights, each front foot
// down 66 % and hind foot 70 % of it, a front foot lands 0.29 cycles after the hind foot of its side, and the hind foot lands in its print.
// dist = distance walked. It drives the steps, so that feet never slide. w = 0 standing, 1 walking.
static void pose(Pose*out,float t,float dist,float w,float hd){Q=out;Q->n=0;grp=0;int C=calf,walk=w>0;
 float stride=C?1.22f:1.18f,cyc=dist/stride,T=6.28318f*cyc;
 float bob=-.012f*w+w*.009f*sinf(2*T+.4f),pitch=w*.010f*sinf(2*T+1.2f),nod=w*.030f*sinf(2*T+2.2f),roll=w*.012f*sinf(T);if(rig.on)pitch+=rig.slope/1.5f;
 float bt=C?.86f:1,xs=1,rise=C?.035f:0;     // the calf: slimmer, and its belly higher from the ground, but 70 % of its mother in length too
 #define B(X,Y,Z) v((X)*xs,(Y)+bob+pitch*(X)*1.5f,(Z)+roll*(Y))
 // trunk: rump, dip in the back, hump at the withers, deep chest, belly rising to the flank
 cone(B(-.32f,.745f,0),.160f*bt,B(-.06f,.715f,0),.185f*bt,.80f,.09f,BODY);
 cone(B(-.06f,.715f,0),.185f*bt,B(.20f,.705f,0),.200f*bt,.80f,.09f,BODY);
 cone(B(.20f,.705f,0),.200f*bt,B(.30f,.715f,0),.180f*bt,.72f,.09f,BODY);
 cone(B(-.37f,.825f,0),.070f*bt,B(-.10f,.845f,0),.062f*bt,.85f,.08f,BODY);
 cone(B(-.10f,.845f,0),.062f*bt,B(.18f,.850f,0),.055f*bt,.75f,.08f,BODY);
 cone(B(.18f,.850f,0),.055f*bt,B(.33f,.880f,0),.062f*bt,.62f,.09f,BODY);
 cone(B(-.10f,.575f+rise,0),.070f*bt,B(.22f,.545f+rise,0),.085f*bt,.95f,.08f,BODY);
 // neck and head
 // measured from the photo, corrected for its sloping ground: nose 1.05 m in front of the hips' zero, face about 52 degrees down
 float hx=C?.765f:.775f,hy=C?.900f:.832f;V poll=B(mx(hx,.68f,hd),mx(hy,C?.315f:.375f,hd)+nod*(1-hd),0);
 float hl=C?.285f:.365f,an0=C?-.74f:-.90f,an=mx(an0,-1.27f,hd)+nod*.8f;V hdv=v(cosf(an),sinf(an),0),hu=v(-hdv.y,hdv.x,0);V nose=add(poll,mul(hdv,hl));
 if(!walk&&hd==0){face0=poll;face1=hdv;}
 float nk=C?.76f:.93f;int n0=Q->n;
 cone(B(.30f,.775f,0),.165f*bt,add(poll,add(mul(hdv,.00f),mul(hu,-.045f))),.088f*nk,.62f,.09f,NECK);
 cone(B(.34f,.68f,0),.130f*bt,add(poll,add(mul(hdv,.03f),mul(hu,-.115f))),.075f*nk,.60f,.08f,NECK);
 if(!C)cone(B(.43f,.61f,0),.060f,add(poll,add(mul(hdv,.02f),mul(hu,-.17f))),.045f,.60f,.07f,MANE);
 float hs=C?1.0f:1;
 cone(add(poll,add(mul(hdv,.02f),mul(hu,-.004f))),.074f*hs,add(poll,add(mul(hdv,hl*.42f),mul(hu,-.004f))),.066f*hs,.74f,.05f,HEAD);
 cone(add(poll,add(mul(hdv,hl*.16f),mul(hu,-.052f))),.060f*hs,add(poll,add(mul(hdv,hl*.62f),mul(hu,-.020f))),.040f*hs,.66f,.05f,HEAD);
 cone(add(poll,add(mul(hdv,hl*.42f),mul(hu,-.002f))),.056f*hs,add(nose,add(mul(hdv,-.05f),mul(hu,.004f))),.040f*hs,.84f,.05f,HEAD);
 cone(add(nose,add(mul(hdv,-.04f),mul(hu,.002f))),.046f*hs,add(nose,add(mul(hdv,-.006f),mul(hu,-.008f))),.039f*hs,.98f,.03f,NOSE);
 for(int s=-1;s<2;s+=2){float fl=.25f*sinf(t*1.3f+s*1.7f)*noise(v(t*.7f,s*3,1));if(rig.on)fl+=rig.ear[s<0];
  V e0=add(add(poll,add(mul(hu,.045f),mul(hdv,-.02f))),v(0,0,s*.058f)),ed=nrm(add(add(mul(hu,.42f),mul(hdv,-.72f+fl)),v(0,0,s*.62f)));
  float eb=C?1.15f:1;cone(e0,.021f*eb,add(e0,mul(ed,.042f*eb)),.028f*eb,.60f,.02f,EAR);cone(add(e0,mul(ed,.040f*eb)),.028f*eb,add(e0,mul(ed,.086f*eb)),.013f*eb,.60f,.02f,EAR);   // small, round and woolly
  float er=C?.0205f:.0165f;V ey=add(add(poll,mul(hdv,hl*(C?.40f:.36f))),add(mul(hu,.026f),v(0,0,s*(.0525f*hs-(C?.003f:0)))));cone(ey,er,ey,er,1,.001f,EYE);
  // lids: a heavy one above and a thin one below, so that only a slanting opening of the eye is seen
  #define F(X,Y,Z) add(ey,add(add(mul(hdv,(X)*er),mul(hu,(Y)*er)),v(0,0,s*(Z)*er)))
  cone(F(-1.15f,.25f,.35f),er*.30f,F(.10f,.86f,.55f),er*.42f,1,.004f,HEAD);cone(F(.10f,.86f,.55f),er*.42f,F(1.15f,.20f,.30f),er*.28f,1,.004f,HEAD);
  cone(F(-1.05f,-.35f,.30f),er*.24f,F(.95f,-.62f,.30f),er*.26f,1,.004f,HEAD);
  // nostril and the line of the mouth
  #define N(X,Y,Z) add(nose,add(add(mul(hdv,(X)*hs),mul(hu,(Y)*hs)),v(0,0,s*(Z)*hs)))
  cone(N(.008f,.010f,.0210f),.0065f*hs,N(-.010f,.019f,.0265f),.0045f*hs,1,.001f,HOOF);
  cone(N(.010f,-.022f,.0185f),.0022f*hs,N(-.070f,-.024f,.0325f),.0014f*hs,1,.001f,HOOF);
  cone(add(poll,add(mul(hu,.035f),add(mul(hdv,.030f),v(0,0,s*.030f)))),.030f,add(poll,add(mul(hu,.074f),add(mul(hdv,.030f),v(0,0,s*.034f)))),C?.016f:.0215f,1,.025f,HEAD);  // hair round the foot of the antler
  // the left antler is shorter, turned a little and bent in its own way
  V bs=add(add(poll,add(mul(hu,.070f),mul(hdv,.035f))),v(0,0,s*.033f));float q=s>0?1:.83f,qa=s>0?0:.16f,cq=cosf(qa),sq=sinf(qa);
  #define A(X,Y,Z) add(bs,v(((X)*cq-(Y)*sq)*q+wob(X,Y,s),((X)*sq+(Y)*cq)*q+wob(Y,X,s+3),s*(Z)*(s>0?1:1.18f)))
  if(C){cone(bs,.012f,A(-.03f,.10f,.03f),.007f,1,.0008f,ANT);}
  else{V m[6]={bs,A(-.045f,.09f,.045f),A(-.10f,.20f,.10f),A(-.10f,.31f,.14f),A(-.03f,.40f,.14f),A(.045f,.47f,.11f)};spline(m,6,.0165f,.007f,ANT,.0008f);
   V b[4]={A(.0f,.012f,0),A(.08f,.0f,.01f),A(.17f,-.005f,.005f),A(.245f,.03f,-.01f)};spline(b,4,.0125f,.006f,ANT,.0008f);
   cone(b[2],.008f,A(.20f,.045f,.0f),.004f,1,.0008f,ANT);if(s>0)cone(b[2],.007f,A(.165f,.045f,.012f),.004f,1,.0008f,ANT);
   V g[3]={m[2],A(-.05f,.255f,.115f),A(.005f,.275f,.12f)};spline(g,3,.009f,.004f,ANT,.0008f);
   V h[3]={m[3],A(-.155f,.37f,.15f),A(-.18f,.43f,.13f)};spline(h,3,.009f,.004f,ANT,.0008f);
   if(s>0)cone(m[4],.007f,A(-.045f,.475f,.13f),.0035f,1,.0008f,ANT);}}
 if(rig.on&&rig.turn!=0){V o=B(.32f,.75f,0),q=spin(poll,o,rig.turn*.4f);   // the neck bends a part of the way, the head turns the rest
  for(int i=n0;i<Q->n;i++){Part*p=&Q->p[i];int nc=p->c==NECK||p->c==MANE;p->b=spin(p->b,o,rig.turn*.4f);if(!nc){p->a=spin(p->a,o,rig.turn*.4f);p->a=spin(p->a,q,rig.turn*.6f);p->b=spin(p->b,q,rig.turn*.6f);}}}
 float tu=rig.on?rig.tail:0;V tl=B(-.462f,.830f,0);cone(tl,.026f,add(tl,v(-.045f-.045f*tu,-.085f+.13f*tu,.012f*sinf(t*2.1f))),.022f,.8f,.04f,TAIL);
 grp=1;for(int i=0;i<4;i++){int fr=i&1,s=i<2?1:-1;float up=0,fo=0,ph=cyc-(i==0?0:i==1?.29f:i==2?.5f:.79f),duty=fr?.66f:.70f,S=stride*duty;
  float g=gait(ph,duty,S,fr?.125f:.085f,&up,&fo),g0=(fr?.085f:-.075f)*s+(hd>0&&fr?.15f*s*hd:0);g=mx(g0,g,w);up=up*w+.035f*sinf(3.14159f*w)*(w<1);fo*=w;
  float z=s*(fr?.080f:.088f)*bt;float late=w*cl((ph-floorf(ph)-duty+.16f)/.16f,0,1)*(ph-floorf(ph)<duty),fz=z,gy=0;
  if(rig.on){const float*r=rig.f[i];float u=1/(C?.70f:1);g=r[0]*u-(fr?.265f:-.375f);gy=r[1]*u;up=r[2]*u+gy;fz=r[3]*u;fo=r[4];late=r[5];}
  if(fr){V sh=B(.29f+g*.10f,.77f,z*1.05f),el=B(.222f+g*mx(.30f,.48f,ss(-.25f,.25f,g)),.530f-.10f*fmaxf(g,0)+fo*.035f+.4f*gy-(rig.on?rig.slope*.18f:0),z*1.12f),ft=v(.265f*xs+g-fo*.045f,.088f+up+late*.045f,fz);
   V kn=ik(el,ft,.245f,.205f,1);if(rig.on)stretch[i]=fmaxf(stretch[i],len(sub(ft,kn))/.205f);
   cone(sh,.115f*bt,add(el,v(.02f,.02f,0)),.066f*bt,.50f,.08f,BODY);cone(el,.060f*bt,add(el,mul(sub(kn,el),.55f)),.034f,.72f,.030f,LEG);cone(add(el,mul(sub(kn,el),.55f)),.034f,kn,.026f,.82f,.010f,LEG);
   cone(kn,.026f,add(kn,mul(sub(ft,kn),.35f)),.0215f,.85f,.010f,LEG);cone(add(kn,mul(sub(ft,kn),.35f)),.0215f,ft,.024f,.88f,.008f,LEG);
   V hf=add(ft,v(mx(.040f,-.045f,fo),mx(-.055f,-.060f,fo),0));cone(ft,.029f,hf,.036f,1,.015f,SOCK);V tp=nrm(v(mx(1,-.1f,fo),mx(-.30f,-1,fo),0));
   for(int d=-1;d<2;d+=2)cone(add(hf,v(0,0,d*.014f)),.027f,add(add(hf,mul(tp,.054f)),v(0,-.004f,d*.021f)),.018f,.9f,.004f,HOOF);
   for(int d=-1;d<2;d+=2)cone(add(hf,v(-.030f,.012f,d*.018f)),.011f,add(hf,v(-.044f,-.008f,d*.022f)),.006f,1,.004f,HOOF);}
  else{V hp=B(-.30f,.755f,z*.9f),st=B(-.205f+g*.50f,.575f-fabsf(g)*.04f+fo*.03f+.4f*gy+(rig.on?rig.slope*.18f:0),z*1.15f),ft=v(-.375f*xs+g-fo*.02f,.092f+up+late*.050f,fz);
   V hk=ik(st,ft,.315f,.265f,-1);if(rig.on)stretch[i]=fmaxf(stretch[i],len(sub(ft,hk))/.265f);
   cone(hp,.135f*bt,st,.100f*bt,.56f,.09f,BODY);cone(B(-.40f,.72f,z*.8f),.070f*bt,add(st,v(-.07f,-.06f,0)),.055f*bt,.60f,.08f,BODY);
   cone(st,.092f*bt,add(st,mul(sub(hk,st),.50f)),.054f,.56f,.07f,LEG);cone(add(st,mul(sub(hk,st),.55f)),.052f,hk,.026f,.60f,.012f,LEG);
   cone(add(hk,v(-.014f,.020f,0)),.013f,hk,.025f,.75f,.03f,LEG);cone(hk,.027f,add(hk,mul(sub(ft,hk),.35f)),.024f,.80f,.010f,LEG);cone(add(hk,mul(sub(ft,hk),.35f)),.024f,ft,.025f,.85f,.008f,LEG);
   V hf=add(ft,v(mx(.040f,-.0215f,fo),mx(-.058f,-.064f,fo),0));cone(ft,.030f,hf,.036f,1,.015f,SOCK);V tp=nrm(v(mx(1,.15f,fo),mx(-.30f,-1,fo),0));
   for(int d=-1;d<2;d+=2)cone(add(hf,v(0,0,d*.014f)),.027f,add(add(hf,mul(tp,.054f)),v(0,-.004f,d*.021f)),.018f,.9f,.004f,HOOF);
   for(int d=-1;d<2;d+=2)cone(add(hf,v(-.030f,.012f,d*.018f)),.011f,add(hf,v(-.044f,-.008f,d*.022f)),.006f,1,.004f,HOOF);}}
}
static inline float cd(V p,const Part*q){V a=q->a,b=q->b;float iz=1/q->fz;p.z=a.z+(p.z-a.z)*iz;b.z=a.z+(b.z-a.z)*iz;V ba=sub(b,a),pa=sub(p,a);float l=dot(ba,ba),h=l>1e-9f?cl(dot(pa,ba)/l,0,1):0;
 return (len(sub(pa,mul(ba,h)))-mx(q->ra,q->rb,h))*fminf(1,q->fz+.10f);}
static float map(const Pose*P,V p,int*id,int only){float d=9,b=9;for(int i=0;i<P->n;i++){const Part*q=&P->p[i];if(only==1&&(q->c==ANT||q->c==EYE||q->c==HOOF))continue;float e=cd(p,q);if(e<b){b=e;if(id)*id=q->c;}
  float h=cl(.5f+.5f*(d-e)/q->k,0,1);d=mx(d,e,h)-q->k*h*(1-h);}return d;}
static float mapg(const Pose*P,V p,int g,int*id){float d=9,b=9;for(int i=0;i<P->n;i++){const Part*q=&P->p[i];if(q->g!=g||q->c==ANT||q->c==EYE||q->c==HOOF)continue;float e=cd(p,q);if(e<b){b=e;*id=q->c;}
  float h=cl(.5f+.5f*(d-e)/q->k,0,1);d=mx(d,e,h)-q->k*h*(1-h);}return d;}
static V grad(const Pose*P,V p){float e=.004f;return nrm(v(map(P,add(p,v(e,0,0)),0,0)-map(P,add(p,v(-e,0,0)),0,0),map(P,add(p,v(0,e,0)),0,0)-map(P,add(p,v(0,-e,0)),0,0),map(P,add(p,v(0,0,e)),0,0)-map(P,add(p,v(0,0,-e)),0,0)));}
// colours, from the photos; x,y of the rest pose
static V colour(V p,int c,V n){float along=dot(sub(p,face0),face1)/(calf?.78f:1);float x=p.x,y=p.y,a=noise(v(x*9,y*9,p.z*9)),b=noise(v(x*3.3f+7,y*3.3f,p.z*3.3f)),f=noise(v(x*26,y*26,p.z*26));x+=(b-.5f)*.07f+(a-.5f)*.035f;y+=(a-.5f)*.035f+(b-.5f)*.03f;
 V back=v(.112f,.082f,.061f),pale=v(.39f,.325f,.255f),neck=v(.50f,.435f,.35f),dark=v(.050f,.031f,.021f),leg=v(.046f,.028f,.019f),face=v(.150f,.106f,.076f),blk=v(.018f,.014f,.012f),wh=v(.74f,.71f,.66f);
 #define M(A,BB,T) add(mul(A,1-(T)),mul(BB,T))
 V o=back;
 if(c==BODY||c==NECK||c==MANE||c==TAIL){
  float w1=noise(v(x*5+3,y*5,p.z*5))-.5f,w2=noise(v(x*13,y*13+9,p.z*13))-.5f;float yy=y+w1*.10f+w2*.05f,xx=x+w1*.12f+w2*.06f;
  float e=mx(.655f,.745f,ss(-.25f,.30f,x));float up=ss(e-.12f,e+.13f,yy);V side=M(pale,back,up);side=M(side,mul(back,.72f),ss(.80f,.90f,yy));
  side=M(side,mul(dark,1.35f),ss(.665f,.605f,yy)*.85f);                                                   // dark stripe along the flank
  side=M(side,mul(wh,.72f),ss(.555f,.505f,yy)*ss(-.17f,-.03f,xx)*ss(.24f,.10f,xx)*.75f);                  // and the pale belly below it
  float hind=ss(-.10f,-.30f,xx);side=M(side,M(back,v(.21f,.16f,.12f),ss(.80f,.62f,yy)),hind*.9f);side=M(side,dark,hind*ss(.62f,.50f,yy)*.7f);
  float sh=ss(.02f,.50f,xx-(y-.70f)*.45f+.05f);side=M(side,neck,sh*ss(.55f,.68f,yy)*.80f);
  side=M(side,dark,ss(.10f,.22f,xx)*ss(.63f,.54f,yy)*ss(.42f,.30f,xx)*.85f);
  side=M(side,mul(back,1.3f),ss(.845f,.90f,yy)*ss(.44f,.30f,xx)*ss(.1f,.2f,xx)*.7f);
  side=M(side,wh,ss(-.425f,-.490f,x+w2*.06f+w1*.06f+fabsf(p.z)*.35f)*ss(.60f,.74f,y+w1*.10f));  /* only round the tail */
  if(c==TAIL)side=wh;if(c==MANE)side=M(neck,wh,.60f);
  {float cr=fabsf(noise(v(x*13+y*7,y*2.5f+x*2,p.z*4+3))-.5f);side=mul(side,1-.22f*ss(.010f,.002f,cr)*ss(.08f,.22f,xx)*ss(.70f,.78f,y)*ss(.55f,.62f,noise(v(x*4,y*4+5,p.z*4))));}   // creases where the coat opensif(c==TAIL)side=wh;if(c==MANE)side=M(neck,wh,.75f);
  side=mul(side,.86f+.55f*w2+.35f*w1+.10f);
  side=M(side,mul(neck,.50f),ss(.25f,.9f,n.y)*(c==NECK)*.7f);
  if(c==NECK)side=M(side,v(.19f,.145f,.11f),ss(-.24f,-.05f,along+(a-.5f)*.12f+w2*.08f));           // no straight line behind the head
  if(calf)side=M(side,v(.150f,.125f,.105f),.38f);o=side;}
 else if(c==LEG){o=M(leg,v(.135f,.095f,.070f),ss(.38f,.56f,p.y));o=M(o,v(.34f,.285f,.225f),ss(.15f,.8f,p.z>0?-n.z:n.z)*ss(.14f,.30f,p.y+(a-.5f)*.1f)*.75f);}   // pale inside
 else if(c==HEAD||c==EAR){float u=along;o=M(face,v(.17f,.115f,.08f),ss(.16f,.02f,u)*.8f);o=M(o,v(.24f,.18f,.13f),ss(.07f,-.02f,u+(a-.5f)*.06f)*.75f);o=M(o,blk,ss(.45f,.9f,n.y+n.x*.5f)*.7f);o=M(o,mul(blk,1.4f),ss(.17f,.33f,u+(a-.5f)*.05f));o=M(o,v(.19f,.145f,.11f),ss(.15f,.02f,u+(a-.5f)*.09f+(f-.5f)*.04f));if(c==EAR)o=mul(v(.225f,.185f,.145f),.55f+.9f*a);}
 else if(c==NOSE){o=M(mul(blk,1.4f),v(.20f,.175f,.155f),ss(.25f,.75f,-n.y+n.x*.5f)*.6f);o=M(face,o,ss(.17f,.33f,along+(a-.5f)*.05f));}
 else if(c==SOCK)o=M(v(.060f,.041f,.029f),v(.36f,.31f,.245f),ss(.30f,.62f,a+(f-.5f)*.5f)*.85f);
 if(calf){float g=dot(o,v(.3f,.6f,.1f));o=mul(M(o,v(g,g,g),.30f),.82f);}      // darker and greyer than its mother
 return mul(o,.80f+.40f*f);}
typedef struct{V p,n,d,c;float l,r;int b[4];float w[4];int id;float snow;}Hair;
static Hair*H;static int NH;
static unsigned rs=12345;static float rf(unsigned*s){*s^=*s<<13;*s^=*s>>17;*s^=*s<<5;return(*s&0xffffff)/16777216.f;}
static void plant(const Pose*R,int want){H=malloc(sizeof(Hair)*(want+8));NH=0;int nt=omp_get_max_threads();
 #pragma omp parallel
 {unsigned s=rs+977*omp_get_thread_num();while(NH<want){float a=6.28318f*rf(&s),z=2*rf(&s)-1,q=sqrtf(1-z*z);V A=v(q*cosf(a),q*sinf(a),z);a=6.28318f*rf(&s);z=2*rf(&s)-1;q=sqrtf(1-z*z);V BB=v(q*cosf(a),q*sinf(a),z);
  V c0=v(.2f,.62f,0);A=add(mul(A,1.05f),c0);BB=add(mul(BB,1.05f),c0);V d=nrm(sub(BB,A));float L=len(sub(BB,A));
  for(int set=0;set<3;set++){float t=0;int hit=0,id=0;for(int k=0;k<70&&t<L;k++){V q=add(A,mul(d,t));float e=set?mapg(R,q,set-1,&id):map(R,q,&id,1);if(e<.0015f){hit=1;break;}t+=e*.8f;}
  if(!hit)continue;Hair h;h.p=add(A,mul(d,t));if(set&&map(R,h.p,0,1)>-.010f)continue;              // set 1, 2: only what is hidden now
  if(set){float e=.004f;int q;V p=h.p;h.n=nrm(v(mapg(R,add(p,v(e,0,0)),set-1,&q)-mapg(R,add(p,v(-e,0,0)),set-1,&q),mapg(R,add(p,v(0,e,0)),set-1,&q)-mapg(R,add(p,v(0,-e,0)),set-1,&q),mapg(R,add(p,v(0,0,e)),set-1,&q)-mapg(R,add(p,v(0,0,-e)),set-1,&q)));}else h.n=grad(R,h.p);
  h.id=id;float e[400];int best=0;float eb=9;for(int i=0;i<R->n;i++){int c=R->p[i].c;e[i]=(c==ANT||c==EYE||c==HOOF||(set&&R->p[i].g!=set-1))?9:cd(h.p,&R->p[i]);if(e[i]<eb){eb=e[i];best=i;}}
  float sw=0;for(int m=0;m<4;m++){int j=0;for(int i=1;i<R->n;i++)if(e[i]<e[j])j=i;h.b[m]=j;h.w[m]=expf(-(e[j]-eb)/.022f);sw+=h.w[m];e[j]=99;}for(int m=0;m<4;m++)h.w[m]/=sw;
  V u=nrm(sub(R->p[best].b,R->p[best].a));int c=R->p[best].c;V fl;float up=.35f;h.r=1;
  switch(c){case BODY:fl=v(-.85f,-.42f-.35f*ss(.8f,.55f,h.p.y),0);h.l=.020f;up=.26f;break;case NECK:fl=add(mul(u,-.75f),v(0,-.75f,0));h.l=.026f;up=.26f;break;case MANE:fl=v(-.22f,-1,0);h.l=.095f;up=.30f;break;
   case HEAD:fl=mul(u,-1);h.l=.011f;break;case NOSE:fl=mul(u,-1);h.l=.005f;break;case EAR:fl=u;h.l=.015f;break;case TAIL:fl=add(u,v(-.3f,0,0));h.l=.050f;break;case SOCK:fl=v(.55f,-1,0);h.l=.030f;up=.22f;break;default:fl=v(-.12f,-1,0);h.l=.013f+.012f*ss(.35f,.55f,h.p.y);}
  if((c==BODY||c==NECK)&&h.p.y>.45f){float q=ss(.12f,.62f,h.p.x+(noise(mul(h.p,14))-.5f)*.12f);fl=add(mul(v(-.85f,-.50f,0),1-q),mul(v(-.62f,-.78f,0),q));h.l=mx(.020f,.027f,q);}
  if(c==NECK&&h.n.y<-.2f)h.l*=1.5f;if(calf)h.l*=h.id==HEAD||h.id==NOSE?1.2f:1.35f;
  V cp=mul(h.p,34);float n1=noise(cp)-.5f,n2=noise(add(cp,v(50,0,0)))-.5f,n3=noise(add(cp,v(0,70,0)))-.5f;V cp2=mul(h.p,9);float m1=noise(add(cp2,v(5,5,5)))-.5f,m2=noise(add(cp2,v(9,1,4)))-.5f;
  fl=nrm(fl);fl=add(fl,v(n1*.40f+m1*.4f,n2*.40f+m2*.4f,n3*.45f));
  // damp hair hangs together in tufts: it leans towards the middle of its tuft, in some places much and in others not at all
  if(h.l>.016f){float cs=.024f;V g=mul(h.p,1/cs),bc=h.p;float bd=9;int gx=floorf(g.x),gy=floorf(g.y),gz=floorf(g.z),bh=0;for(int i=-1;i<2;i++)for(int j=-1;j<2;j++)for(int k=-1;k<2;k++){int X=gx+i,Y=gy+j,Z=gz+k;
    V cc=mul(v(X+h3(X,Y,Z),Y+h3(X+31,Y,Z),Z+h3(X,Y+57,Z)),cs);float dd=len(sub(cc,h.p));if(dd<bd){bd=dd;bc=cc;bh=X*73+Y*179+Z*283;}}
   float wet=ss(.40f,.68f,noise(add(mul(h.p,7),v(3,8,2))));fl=nrm(fl);V to=sub(bc,h.p);to=sub(to,mul(h.n,dot(to,h.n)));fl=add(fl,mul(to,(c==MANE?.8f:.03f+.22f*wet)/h.l));fl=add(fl,mul(v(h3(bh,1,1)-.5f,h3(bh,2,1)-.5f,h3(bh,3,1)-.5f),c==MANE?.4f:.14f));h.l*=.92f+.18f*h3(bh,4,1);}fl=sub(fl,mul(h.n,dot(fl,h.n)));fl=nrm(fl);h.d=nrm(add(fl,mul(h.n,up*(.6f+.8f*rf(&s)))));
  h.l*=(.55f+.75f*rf(&s))*(rf(&s)<.04f?1.5f:1);{V cq=h.p;if(set==2&&cq.x<.06f)cq.x=fminf(cq.x,-.27f);h.c=colour(cq,h.id,h.n);}   // hidden hair of the thigh is brown, not pale like the flankh.c=mul(h.c,.78f+.44f*rf(&s));
  float sn=noise(mul(h.p,9))*.35f+noise(mul(h.p,38))*.35f+noise(mul(h.p,95))*.30f;h.snow=(h.id==LEG||h.id==SOCK||h.id==NOSE||h.id==HEAD||h.id==EAR)?0:ss(.62f,.93f,h.n.y)*ss(.47f,.58f,sn)*.92f;
  int k;
  #pragma omp atomic capture
  k=NH++;
  if(k<want)H[k]=h;}}}
 NH=want;}
typedef struct{V o0,x0,y0,z0,o1,x1,y1,z1;}Fr;
static void frame3(V a,V b,V*x,V*y,V*z){V u=sub(b,a);u=len(u)<1e-5f?v(1,0,0):nrm(u);V w=v(0,0,1);w=nrm(sub(w,mul(u,dot(w,u))));*x=u;*z=w;*y=crs(w,u);}
static inline V rt(const Fr*f,V d){return add(add(mul(f->x1,dot(d,f->x0)),mul(f->y1,dot(d,f->y0))),mul(f->z1,dot(d,f->z0)));}
// ---- Blender model: the surface as a mesh, the hairs as curves, and one matrix for each bone and frame.
// Blender's directions: the animal faces -y, z is up, metres. The file holds the resting shape and the poses.
static float mapsel(const Pose*P,V p,int horn,int*id){float d=9,b=9;for(int i=0;i<P->n;i++){const Part*q=&P->p[i];if(q->c==EYE||(q->c==ANT||q->c==HOOF)!=horn)continue;float e=cd(p,q);if(e<b){b=e;if(id)*id=q->c;}
  float h=cl(.5f+.5f*(d-e)/q->k,0,1);d=mx(d,e,h)-q->k*h*(1-h);}return d;}
static void bind(const Pose*R,V p,int horn,int*b,float*w){float e[400],eb=9,sw=0;for(int i=0;i<R->n;i++){int c=R->p[i].c;e[i]=(c==EYE||(c==ANT||c==HOOF)!=horn)?9:cd(p,&R->p[i]);eb=fminf(eb,e[i]);}
 for(int m=0;m<4;m++){int j=0;for(int i=1;i<R->n;i++)if(e[i]<e[j])j=i;b[m]=j;w[m]=expf(-(e[j]-eb)/(horn?.004f:.022f));if(e[j]>8)w[m]=0;sw+=w[m];e[j]=99;}for(int m=0;m<4;m++)w[m]/=sw;}
static inline V bl(V a){return v(-a.z,-a.x,a.y);}
typedef struct{V p,c;int b[4];float w[4];}Vert;static Vert*VX;static int NV;static int(*QD)[4];static int NQ;
static void mesh(const Pose*R,int horn,float h){V lo=v(-.62f,-.03f,-.40f),hi=v(1.45f,1.62f,.40f);int nx=((hi.x-lo.x)/h),ny=((hi.y-lo.y)/h),nz=((hi.z-lo.z)/h);nx=(nx/8+1)*8;ny=(ny/8+1)*8;nz=(nz/8+1)*8;
 float*g=malloc((size_t)nx*ny*nz*4);int*ix=malloc((size_t)nx*ny*nz*4);
 #define G(i,j,k) (((size_t)(k)*ny+(j))*nx+(i))
 #pragma omp parallel for collapse(3) schedule(dynamic,16)
 for(int K=0;K<nz;K+=8)for(int J=0;J<ny;J+=8)for(int I=0;I<nx;I+=8){float m=mapsel(R,add(lo,mul(v(I+3.5f,J+3.5f,K+3.5f),h)),horn,0);int far=fabsf(m)>14*h;
  for(int k=K;k<K+8;k++)for(int j=J;j<J+8;j++)for(int i=I;i<I+8;i++)g[G(i,j,k)]=far?m:mapsel(R,add(lo,mul(v(i,j,k),h)),horn,0);}
 int v0=NV;
 for(int k=0;k<nz-1;k++)for(int j=0;j<ny-1;j++)for(int i=0;i<nx-1;i++){int neg=0;float f[8];for(int q=0;q<8;q++){f[q]=g[G(i+(q&1),j+(q>>1&1),k+(q>>2))];neg+=f[q]<0;}ix[G(i,j,k)]=-1;if(!neg||neg==8)continue;
  V c=v(0,0,0);int n=0;for(int q=0;q<8;q++)for(int x=1;x<8;x<<=1){if(q&x)continue;int r=q|x;if((f[q]<0)==(f[r]<0))continue;float t=f[q]/(f[q]-f[r]);c=add(c,v((q&1)+(x==1?t:0),(q>>1&1)+(x==2?t:0),(q>>2)+(x==4?t:0)));n++;}
  if(NV%65536==0)VX=realloc(VX,sizeof(Vert)*(NV+65536));ix[G(i,j,k)]=NV;VX[NV++].p=add(lo,mul(add(v(i,j,k),mul(c,1.f/n)),h));}
 for(int k=1;k<nz-1;k++)for(int j=1;j<ny-1;j++)for(int i=1;i<nx-1;i++)for(int x=0;x<3;x++){int a=g[G(i,j,k)]<0,b=g[G(i+(x==0),j+(x==1),k+(x==2))]<0;if(a==b)continue;int q[4];
  if(x==0){q[0]=ix[G(i,j-1,k-1)];q[1]=ix[G(i,j,k-1)];q[2]=ix[G(i,j,k)];q[3]=ix[G(i,j-1,k)];}else if(x==1){q[0]=ix[G(i-1,j,k-1)];q[1]=ix[G(i-1,j,k)];q[2]=ix[G(i,j,k)];q[3]=ix[G(i,j,k-1)];}
  else{q[0]=ix[G(i-1,j-1,k)];q[1]=ix[G(i,j-1,k)];q[2]=ix[G(i,j,k)];q[3]=ix[G(i-1,j,k)];}
  if(NQ%65536==0)QD=realloc(QD,sizeof(*QD)*(NQ+65536));for(int m=0;m<4;m++)QD[NQ][m]=a?q[m]:q[3-m];NQ++;}
 #pragma omp parallel for schedule(dynamic,500)
 for(int n=v0;n<NV;n++){Vert*w=&VX[n];V p=w->p;int id=0;mapsel(R,p,horn,&id);bind(R,p,horn,w->b,w->w);float e=.003f;V nn=nrm(v(mapsel(R,add(p,v(e,0,0)),horn,0)-mapsel(R,add(p,v(-e,0,0)),horn,0),mapsel(R,add(p,v(0,e,0)),horn,0)-mapsel(R,add(p,v(0,-e,0)),horn,0),mapsel(R,add(p,v(0,0,e)),horn,0)-mapsel(R,add(p,v(0,0,-e)),horn,0)));
  if(id==ANT){float up=ss(.06f,.42f,len(sub(p,face0))),g=noise(mul(p,60)),st=noise(v(p.x*140,p.y*25,p.z*140));   // dark and stained at the foot, worn pale at the points
    w->c=mul(add(mul(v(.120f,.055f,.028f),1-up),mul(v(.23f,.125f,.066f),up)),(.55f+.5f*g+.45f*st));p=add(p,mul(nn,(st-.5f)*.0012f));w->p=p;}else if(id==HOOF)w->c=v(.022f,.018f,.016f);else w->c=mul(colour(p,id,nn),.8f);}
 free(g);free(ix);}
#define HP 6
static int model(int cf,int want,const char*name){static Pose R,P;calf=cf;float sc=cf?.70f:1,t,ds,wk,hd;int x;FILE*o=fopen(name,"wb");if(!o){fprintf(stderr,"cannot write %s\n",name);return 1;}
 pose(&R,0,0,0,0);mesh(&R,0,.0055f);int skin=NQ;mesh(&R,1,.0025f);plant(&R,want);
 int nf=0;float*M=0;float worst[4]={0};int when[4]={0};while(line(&x,&t,&ds,&wk,&hd)){pose(&P,t,ds/sc,wk,hd);if(rig.on)for(int i=0;i<4;i++)if(stretch[i]>worst[i]){worst[i]=stretch[i];when[i]=nf+1;if(stretch[i]>1.2f)printf("  frame %d leg %d %.2f: forward %.2f ground %.2f lift %.2f\n",nf+1,i,stretch[i],rig.f[i][0]/sc,rig.f[i][1]/sc,rig.f[i][2]/sc);}M=realloc(M,(size_t)(nf+1)*R.n*48);for(int i=0;i<R.n;i++){Fr f;f.o0=R.p[i].a;f.o1=P.p[i].a;frame3(R.p[i].a,R.p[i].b,&f.x0,&f.y0,&f.z0);frame3(P.p[i].a,P.p[i].b,&f.x1,&f.y1,&f.z1);
   V T=bl(mul(sub(f.o1,rt(&f,f.o0)),sc)),cx=bl(rt(&f,v(0,0,-1))),cy=bl(rt(&f,v(-1,0,0))),cz=bl(rt(&f,v(0,1,0)));float m[12]={cx.x,cy.x,cz.x,T.x,cx.y,cy.y,cz.y,T.y,cx.z,cy.z,cz.z,T.z};memcpy(M+((size_t)nf*R.n+i)*12,m,48);}nf++;}
 int ne=0;for(int i=0;i<R.n;i++)ne+=R.p[i].c==EYE;int hdr[9]={0x31524452,NV,NQ,skin,NH,HP,R.n,nf,ne};fwrite(hdr,4,9,o);
 for(int i=0;i<NV;i++){V p=bl(mul(VX[i].p,sc));fwrite(&p,12,1,o);}for(int i=0;i<NV;i++)fwrite(&VX[i].c,12,1,o);for(int i=0;i<NV;i++)fwrite(VX[i].b,16,1,o);for(int i=0;i<NV;i++)fwrite(VX[i].w,16,1,o);fwrite(QD,16,NQ,o);
 float*pp=malloc((size_t)NH*HP*12),*cc=malloc((size_t)NH*HP*12),*rr=malloc(NH*4);for(int k=0;k<NH;k++){Hair*h=&H[k];V q=sub(h->p,mul(h->n,.0015f)),D=h->d;for(int i=0;i<HP;i++){float u=i/(HP-1.f),sn=h->snow*ss(.35f,.75f,u);V w=bl(mul(q,sc)),col=add(mul(h->c,1-sn),mul(v(.66f,.68f,.71f),sn));memcpy(pp+((size_t)k*HP+i)*3,&w,12);memcpy(cc+((size_t)k*HP+i)*3,&col,12);q=add(q,mul(D,h->l/(HP-1)));D=nrm(add(D,v(0,-.07f,0)));}
  rr[k]=(h->id==HEAD||h->id==NOSE||h->id==EAR?.00022f:.00034f)*sqrtf(300000.f/want)*sc;}
 fwrite(pp,12,(size_t)NH*HP,o);fwrite(cc,12,(size_t)NH*HP,o);fwrite(rr,4,NH,o);for(int k=0;k<NH;k++)fwrite(H[k].b,16,1,o);for(int k=0;k<NH;k++)fwrite(H[k].w,16,1,o);
 for(int i=0;i<R.n;i++)if(R.p[i].c==EYE){V p=bl(mul(R.p[i].a,sc));float e[5]={p.x,p.y,p.z,R.p[i].ra*sc,i};fwrite(e,4,5,o);}fwrite(M,48,(size_t)nf*R.n,o);fclose(o);
 printf("%s: %d points, %d faces, %d hairs, %d bones, %d frames\n",cf?"calf":"mother",NV,NQ,NH,R.n,nf);if(stretch[0]>0)printf("lower legs, longest against their real length: %.2f %.2f %.2f %.2f\n",stretch[0],stretch[1],stretch[2],stretch[3]);return 0;}
// The parts of each pose as text, for drawings: frame, kind (BODY = 0 ...), both ends (x y z), both radii, flatness. Real size.
static int bones(const char*name){static Pose P;float t,ds,wk,hd;FILE*o=fopen(name,"w");if(!o){fprintf(stderr,"cannot write %s\n",name);return 1;}for(int f=0;line(&calf,&t,&ds,&wk,&hd);f++){float s=calf?.70f:1;pose(&P,t,ds/s,wk,hd);
  for(int i=0;i<P.n;i++){const Part*q=&P.p[i];fprintf(o,"%d %d %.4f %.4f %.4f %.4f %.4f %.4f %.4f %.4f %.3f\n",f,q->c,q->a.x*s,q->a.y*s,q->a.z*s,q->b.x*s,q->b.y*s,q->b.z*s,q->ra*s,q->rb*s,q->fz);}}fclose(o);return 0;}
int main(int c,char**a){if(c==3&&!strcmp(a[1],"bones"))return bones(a[2]);if(c==5&&!strcmp(a[1],"model"))return model(atoi(a[2]),atoi(a[3]),a[4]);if(c!=9){fprintf(stderr,"see the first lines of reindeer.c\n");return 1;}int W=atoi(a[1]),HH=atoi(a[2]);float x0=atof(a[3]),y0=atof(a[4]),wid=atof(a[5]),yaw=atof(a[6]);int want=atoi(a[7]);FILE*o=fopen(a[8],"wb");
 float ca=cosf(yaw),sa=sinf(yaw),t,ds,wk,hd;int cf;V rd=nrm(v(-sa,-.09f,-ca)),R=v(ca,0,-sa),U=crs(R,rd);if(U.y<0)U=mul(U,-1);
 float*im=malloc(W*HH*16),*zb=malloc(W*HH*4);static Pose rest,P;int planted=-1;float px=W/wid;omp_lock_t*lk=malloc(sizeof(omp_lock_t)*HH);for(int i=0;i<HH;i++)omp_init_lock(lk+i);
 while(line(&cf,&t,&ds,&wk,&hd)){calf=cf;float sc=cf?.70f:1;if(planted!=cf){pose(&rest,0,0,0,0);free(H);plant(&rest,want);planted=cf;}
  pose(&P,t,ds/sc,wk,hd);Fr F[400];for(int i=0;i<P.n;i++){F[i].o0=rest.p[i].a;F[i].o1=P.p[i].a;frame3(rest.p[i].a,rest.p[i].b,&F[i].x0,&F[i].y0,&F[i].z0);frame3(P.p[i].a,P.p[i].b,&F[i].x1,&F[i].y1,&F[i].z1);}
  memset(im,0,W*HH*16);for(int i=0;i<W*HH;i++)zb[i]=1e9f;
  #pragma omp parallel for schedule(dynamic,4)
  for(int j=0;j<HH;j++)for(int i=0;i<W;i++){float X=(x0+(i+.5f)/px)/sc,Y=(y0+(HH-j-.5f)/px)/sc;V ro=sub(add(mul(R,X),mul(U,Y)),mul(rd,3));float d=2.1f;int hit=0,id=0;
   for(int s=0;s<90&&d<4.1f;s++){float e=map(&P,add(ro,mul(rd,d)),&id,0);if(e<.0008f){hit=1;break;}d+=e*.85f;}if(!hit)continue;V p=add(ro,mul(rd,d)),n=grad(&P,p);V al=v(.05f,.038f,.03f);int bare=1;float gl=0;
   if(id==ANT){float g=noise(mul(p,60));al=mul(v(.20f,.125f,.072f),.7f+.6f*g);float sn=ss(.35f,.8f,n.y)*ss(.38f,.5f,noise(mul(p,17)));al=add(mul(al,1-sn),mul(v(.8f,.82f,.85f),sn));}else if(id==EYE){al=v(.006f,.005f,.005f);gl=powf(cl(dot(nrm(add(n,mul(rd,-.0f))),nrm(v(.25f,.8f,.55f))),0,1),40)*.8f;}else if(id==HOOF)al=v(.022f,.018f,.016f);else{bare=0;if(id==NECK)al=v(.42f,.365f,.29f);else if(id==BODY)al=v(.20f,.15f,.11f);}
   float ao=1;for(int s=1;s<4;s++){float h=.04f*s;ao-=(h-cl(map(&P,add(p,mul(n,h)),0,0),0,h))*2.2f/s;}ao=cl(ao,.2f,1);float I=(.62f*(.5f+.5f*n.y)+.42f*cl(dot(n,nrm(v(.35f,.75f,.55f)))*.55f+.45f,0,1)+.36f*cl(-n.y,0,1))*ao;
   float*q=im+4*(j*W+i);if(!bare)I*=.62f;q[0]=al.x*I+gl;q[1]=al.y*I+gl;q[2]=al.z*I+gl;q[3]=1;zb[j*W+i]=d+(bare?0:.012f);}
  #pragma omp parallel for schedule(dynamic,2000)
  for(int k=0;k<NH;k++){Hair*h=&H[k];V p=v(0,0,0),n=p,d=p;for(int m=0;m<4;m++){if(h->w[m]<.004f)continue;Fr*f=&F[h->b[m]];p=add(p,mul(add(f->o1,rt(f,sub(h->p,f->o0))),h->w[m]));n=add(n,mul(rt(f,h->n),h->w[m]));d=add(d,mul(rt(f,h->d),h->w[m]));}
   n=nrm(n);if(dot(n,rd)>.45f)continue;d=nrm(d);{float m=map(&P,p,0,1);if(m<-.045f)continue;p=sub(p,mul(n,cl(m,-.045f,.02f)));}float ao=1;   // onto the skin of this pose
   for(int s=1;s<4;s++){float g=.055f*s;ao-=(g-cl(map(&P,add(p,mul(n,g)),0,0),0,g))*2.0f/s;}ao=cl(ao,.18f,1);
   float grd=cl(p.y*3.2f,0,1);
   int S=7;V q=p,D=d;float step=h->l/S;V last=q;for(int s=0;s<S;s++){q=add(q,mul(D,step));D=nrm(add(D,v(0,-.055f*(h->l/.035f>2.5f?1.6f:1),0)));if(s==0){last=q;continue;}
    float u=(s+.5f)/S;V T=nrm(sub(q,last));V sun=nrm(v(.35f,.75f,.55f));float tl=dot(T,sun);float dif=sqrtf(fmaxf(0,1-tl*tl));float I=(.62f*(.5f+.5f*n.y)+.42f*dif*cl(dot(n,sun)*.6f+.5f,0,1)+.36f*cl(-n.y,0,1)*mx(1,.8f,grd))*ao*mx(.42f,1.18f,u);
    V V0=mul(rd,-1);V Hf=nrm(add(sun,V0));float th=dot(T,Hf);float sp2=powf(fmaxf(0,1-th*th),30)*.035f*ao*u;
    float sn=h->snow*ss(.35f,.75f,u);V col=add(mul(h->c,1-sn),mul(v(.66f,.68f,.71f),sn));
    float X0=(dot(last,R)*sc-x0)*px,Y0=HH-(dot(last,U)*sc-y0)*px,Z0=dot(last,rd)+3,X1=(dot(q,R)*sc-x0)*px,Y1=HH-(dot(q,U)*sc-y0)*px,Z1=dot(q,rd)+3;int m=(int)fmaxf(fabsf(X1-X0),fabsf(Y1-Y0))+1;
    for(int i=0;i<=m;i++){float w=i/(float)m;int X=mx(X0,X1,w),Y=mx(Y0,Y1,w);if(X<0||Y<0||X>=W||Y>=HH)continue;float z=mx(Z0,Z1,w);int ix=Y*W+X;if(z>=zb[ix])continue;omp_set_lock(lk+Y);if(z<zb[ix]){zb[ix]=z;float*r=im+4*ix;r[0]=col.x*I+sp2;r[1]=col.y*I+sp2;r[2]=col.z*I+sp2;r[3]=1;}omp_unset_lock(lk+Y);}
    last=q;}}
  fwrite(im,16,W*HH,o);fflush(o);}
}
