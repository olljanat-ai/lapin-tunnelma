#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
#include <stdint.h>
#include <omp.h>
#define W 1920
#define H 1080
#define NP (W*H)
#define FPS 30
#define NF 900
#define NL 6
#define LAY 4
typedef struct{float x,y,z;}V;
static inline V v(float a,float b,float c){V r={a,b,c};return r;}
static inline V add(V a,V b){return v(a.x+b.x,a.y+b.y,a.z+b.z);}
static inline V sub(V a,V b){return v(a.x-b.x,a.y-b.y,a.z-b.z);}
static inline V mul(V a,float s){return v(a.x*s,a.y*s,a.z*s);}
static inline float dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
static inline float len(V a){return sqrtf(dot(a,a));}
static inline V norm(V a){return mul(a,1.f/(len(a)+1e-9f));}
static inline V cross(V a,V b){return v(a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x);}
static inline float cl(float x,float a,float b){return x<a?a:x>b?b:x;}
static inline float ss(float a,float b,float x){x=cl((x-a)/(b-a),0,1);return x*x*(3-2*x);}
static inline float mix(float a,float b,float t){return a+(b-a)*t;}
static inline float hsh(int x,int y,int z){uint32_t h=(uint32_t)x*374761393u+(uint32_t)y*668265263u+(uint32_t)z*2147483647u;h=(h^(h>>13))*1274126177u;h^=h>>16;h*=2246822519u;h^=h>>13;return (h&0xffffff)/16777216.f;}
static float ns(float x,float y,float z){float fx=floorf(x),fy=floorf(y),fz=floorf(z);int i=fx,j=fy,k=fz;x-=fx;y-=fy;z-=fz;x=x*x*(3-2*x);y=y*y*(3-2*y);z=z*z*(3-2*z);
 float a=mix(mix(hsh(i,j,k),hsh(i+1,j,k),x),mix(hsh(i,j+1,k),hsh(i+1,j+1,k),x),y);
 float b=mix(mix(hsh(i,j,k+1),hsh(i+1,j,k+1),x),mix(hsh(i,j+1,k+1),hsh(i+1,j+1,k+1),x),y);return mix(a,b,z);}
static float fbm(float x,float y,float z,int o){float s=0,a=.5,t=0;for(int i=0;i<o;i++){s+=a*ns(x,y,z);t+=a;a*=.5;x=x*2.03f+7;y=y*2.03f+3;z=z*2.03f+5;}return s/t;}
/* ---------- scene ---------- */
typedef struct{V a,b;float r;}Log;
static Log L[]={{{-.78,.180,.56},{.74,.165,.59},.118},{{-.72,.150,.23},{.79,.168,.25},.108},{{-.58,.350,.27},{.45,.405,.53},.092},{{.70,.335,.22},{.08,.575,.47},.074}};
#define NLOG 4
static inline float arch(float x){return 1.10f-.17f*x*x;}
static float seg(V p,V a,V b,float r){V pa=sub(p,a),ba=sub(b,a);float h=cl(dot(pa,ba)/dot(ba,ba),0,1);return len(sub(pa,mul(ba,h)))-r;}
static float brick(float u,float vv,float w,float h,int*id){float r=floorf(vv/h);float uu=u/w+(((int)r)&1)*.5f;float c=floorf(uu);float fu=(uu-c)*w,fv=vv-r*h;float e=fminf(fminf(fu,w-fu),fminf(fv,h-fv));*id=(int)c*131+(int)r*17+4000;return e;}
static float bedh(float x,float z){float r=(x*x)/(.76f*.76f)+(z-.40f)*(z-.40f)/(.42f*.42f);return .075f*expf(-r*r*.8f);}
typedef struct{float d;int m,id;float u,w,e;}Hit;
static inline float ringr(float x,float z){x/=1.10f;z=(z-.40f)/.74f;return sqrtf(x*x+z*z);}
#define NR 17
static float RK[NR][6];
static void rocks(void){for(int i=0;i<NR;i++){float a=(i+.35f*hsh(i,1,2))*6.2831853f/NR,q=1.02f+.07f*hsh(i,2,2);RK[i][0]=1.10f*q*cosf(a);RK[i][1]=.40f+.74f*q*sinf(a);RK[i][2]=.115f+.055f*hsh(i,3,2);RK[i][3]=.075f+.045f*hsh(i,4,2);RK[i][4]=.10f+.045f*hsh(i,5,2);RK[i][5]=a+1.57f+hsh(i,6,2)-.5f;}}
static const float TR[7][3]={{-2.05f,2.5f,.13f},{1.75f,3.1f,.16f},{-1.05f,4.2f,.12f},{2.75f,2.3f,.12f},{.55f,5.2f,.15f},{-3.3f,3.6f,.17f},{3.6f,4.4f,.15f}};
static Hit map(V p,int det){Hit h={1e9,0,0,0,0,0};
 // ground: ash inside the stone ring, snow outside
 {float rr=ringr(p.x,p.z),sn=ss(.98f,1.14f,rr);float hh=sn*(.055f+.10f*ss(1.1f,2.4f,rr)*(.4f+ns(p.x*1.3f+9,2,p.z*1.3f)));if(p.y<.5f)hh+=sn*.035f*fbm(p.x*3.1f,4,p.z*3.1f,2);float d=(p.y-hh);if(det)d-=sn>.5f?.007f*fbm(p.x*24,1,p.z*24,3):.012f*fbm(p.x*22,p.y*22,p.z*22,3);h.d=d*.85f;h.m=sn>.5f?11:8;}
 if(p.y<.4f&&ringr(p.x,p.z)<1.6f)for(int i=0;i<NR;i++){float x=p.x-RK[i][0],z=p.z-RK[i][1],c=cosf(RK[i][5]),q=sinf(RK[i][5]);float u=(x*c+z*q)/RK[i][2],w=(z*c-x*q)/RK[i][4],y=(p.y-.045f)/RK[i][3];float k=sqrtf(u*u+w*w+y*y);float d=(k-1)*RK[i][3]*.85f;if(d<h.d+.05f){d-=.020f*(ns(p.x*9+i*3,p.y*9,p.z*9)-.5f);if(det)d-=.008f*fbm(p.x*30,p.y*30,p.z*30,4);if(d<h.d){h.d=d;h.m=10;h.id=i;}}}
 if(p.z>1.5f)for(int i=0;i<7;i++){float x=p.x-TR[i][0]-.05f*sinf(p.y*1.1f+i),z=p.z-TR[i][1];float d=sqrtf(x*x+z*z)-TR[i][2]*(1-.06f*p.y);if(det&&d<.08f)d-=.022f*fbm(p.x*14,p.y*3,p.z*14,4);d*=.85f;if(d<h.d){h.d=d;h.m=12;h.id=i;}}
 // ember bed
 if(p.z>-.4f){float b=bedh(p.x,p.z);if(b>.0015f){float n=0;if(det||p.y<b+.08f){float q=ns(p.x*16,3,p.z*16),q2=ns(p.x*37,8,p.z*37);n=.038f*q*q+.018f*q2+(det?.006f*ns(p.x*90,p.y*90,p.z*90):0);}float d=(p.y-b-n*ss(0,.03f,b))*.55f;if(d<h.d){h.d=d;h.m=7;}}}
 // logs
 for(int i=0;i<NLOG;i++){V ba=sub(L[i].b,L[i].a);float l=len(ba);V ax=mul(ba,1/l);V pa=sub(p,L[i].a);float t=dot(pa,ax);V q=sub(pa,mul(ax,t));float r=len(q);
  float R=L[i].r*(1+.06f*sinf(t*5+i*2));float dr=r-R,da=fabsf(t-l*.5f)-l*.5f;float d=fmaxf(dr,da);if(dr>0&&da>0)d=sqrtf(dr*dr+da*da);
  if(d<h.d+.04f){float bk=0;if(det){V u=mul(q,1/(r+1e-6f));float n=fbm(u.x*3.5f+i*9,u.y*3.5f+t*2.2f,u.z*3.5f,3);float rg=1-fabsf(2*ns(u.x*5+t*1.2f+i*5,u.y*5,u.z*5+t*.8f)-1);float cr=1-fabsf(2*ns(u.x*2.4f+i,u.y*2.4f+t*9,u.z*2.4f)-1);bk=ss(.72f,1,rg)*.7f+ss(.88f,1,cr)*.5f*ss(.45f,.65f,ns(u.x*2+i*4,u.y*2,t*3.1f));dr+=.017f*bk-.016f*(n-.5f)-.006f*fbm(t*16,u.y*18+i,u.x*18+u.z*7,3)+.004f;da+=.004f*sinf(r*260+3*n)+.006f*n;d=fmaxf(dr,da)*.8f;}
   if(d<h.d){h.d=d;h.m=da>dr?5:4;h.id=i;h.u=t/l;h.w=r/R;h.e=bk;}}}
 return h;}
static V nrm(V p){float e=.0012f;float a=map(v(p.x+e,p.y-e,p.z-e),1).d,b=map(v(p.x-e,p.y-e,p.z+e),1).d,c=map(v(p.x-e,p.y+e,p.z-e),1).d,d=map(v(p.x+e,p.y+e,p.z+e),1).d;return norm(v(a-b-c+d,-a-b+c+d,-a+b-c+d));}
static float shad(V p,V l,float k){float jj=hsh((int)(p.x*9173),(int)(p.y*8111),(int)(p.z*7013+l.x*99));V d=sub(l,p);float D=len(d);d=mul(d,1/D);float t=.010f+.012f*jj,r=1;float sf=.35f+.35f*jj;for(int i=0;i<110&&t<D-.03f;i++){float h=map(add(p,mul(d,t)),0).d;float w=k*h/t*(1.f);r=fminf(r,w);if(r<.004f)return 0;t+=cl(h*sf,.008f,.05f);}r=cl(r,0,1);return r*r*(3-2*r);}
static V LP[NL]={{-.42,.44,.38},{0,.50,.36},{.42,.46,.38},{-.20,.78,.40},{.20,.78,.40},{0,.17,.04}};
static float *base,*Lt[NL],*em,*ph,*dep,*vis[LAY];
static const float LZ[LAY]={.66f,.43f,.33f,.10f};
static V ro,fw,rt,up;static float th;
static V rayd(float x,float y){float a=(x/W*2-1)*th*W/H,b=(1-y/H*2)*th;return norm(add(fw,add(mul(rt,a),mul(up,b))));}
static void scene(int step,int ssn){
 #pragma omp parallel for schedule(dynamic,4)
 for(int y=0;y<H;y+=step)for(int x=0;x<W;x+=step){int i=y*W+x;float w=1.f/(ssn*ssn);
  for(int s=0;s<ssn*ssn;s++){V rd=rayd(x+((s%ssn)+.5f)/ssn,y+((s/ssn)+.5f)/ssn);float t=1.4f;Hit h;int k;
   for(k=0;k<200;k++){V p=add(ro,mul(rd,t));h=map(p,0);if(h.d<.045f){h=map(p,1);if(h.d<.0006f*t*.3f)break;t+=h.d*.75f;}else t+=(h.d-.03f)*.95f;if(t>13)break;}
   V p=add(ro,mul(rd,t));h=map(p,1);if(t>13||h.d>.05f)h.m=9;V n=nrm(p);V al=v(.3,.3,.3);float rough=.0f,sp=.0f,shn=20,E=0;
   float f=fbm(p.x*9,p.y*9,p.z*9,4),f2=ns(p.x*70,p.y*70,p.z*70);float hv=hsh(h.id,7,2),hw=hsh(h.id,1,9);
   if(h.m==1||h.m==2){V a=v(.36f,.135f,.082f),b=v(.23f,.085f,.06f),c=v(.42f,.21f,.13f);al=hv<.5f?a:hv<.8f?b:c;al=mul(al,.7f+.5f*hw);al=mul(al,.65f+.55f*f+.2f*(f2-.5f));if(h.e<.0085f){al=mul(v(.30f,.27f,.23f),.7f+.5f*f);}
     if(h.m==2){float soot=ss(.0f,1.1f,p.y+.5f*(f-.5f))*.55f+.38f;al=v(mix(al.x,.022f,soot),mix(al.y,.018f,soot),mix(al.z,.016f,soot));}
     else {float so=ss(.22f,0,p.y-arch(p.x))*(fabsf(p.x)<1.0f)*(.35f+.5f*f);al=mul(al,1-.75f*so);}
     sp=.03f;}
   else if(h.m==3){al=mul(v(.17f,.15f,.135f),(.7f+.35f*hv)*(.6f+.8f*f));if(h.e<.010f)al=v(.07f,.06f,.05f);sp=.20f;shn=26;}
   else if(h.m==9){al=v(0,0,0);}
   else if(h.m==10){al=mul(v(.15f,.14f,.13f),.45f+.9f*f);float so=ss(.35f,-.25f,(p.z-.40f)*(RK[h.id][1]-.40f)*0+ (ringr(p.x,p.z)-1.02f)*6);al=mul(al,1-.6f*so);float sc=ss(.45f,.75f,n.y+.35f*(f-.5f))*ss(-.02f,.05f,ringr(p.x,p.z)-1.02f);al=v(mix(al.x,.60f,sc),mix(al.y,.63f,sc),mix(al.z,.68f,sc));}
   else if(h.m==11){float gl=.90f+.12f*f2;al=mul(v(.62f,.655f,.70f),gl);float ds=ss(1.30f,1.0f,ringr(p.x,p.z)+.12f*(f-.5f));al=v(mix(al.x,.20f,ds*.6f),mix(al.y,.19f,ds*.6f),mix(al.z,.18f,ds*.6f));}
   else if(h.m==12){al=mul(v(.115f,.080f,.058f),.4f+1.1f*f);}
   else if(h.m==8){al=mul(v(.20f,.18f,.165f),.4f+.8f*f);}
   else if(h.m==4){float ch=ss(.62f,.10f,fabsf(h.u-.5f)*1.5f+.4f*(f-.5f));al=mul(v(.25f,.155f,.09f),(.45f+1.0f*f)*(1-.65f*h.e));al=v(mix(al.x,.022f,ch),mix(al.y,.019f,ch),mix(al.z,.018f,ch));float ash=ss(.55f,.75f,ns(p.x*24,p.y*24,p.z*24))*ch*ss(.0f,.8f,n.y);al=add(al,mul(v(.16f,.15f,.145f),ash));
      float under=ss(.5f,-.5f,n.y)*ch;E=under*powf(ss(.40f,.85f,fbm(p.x*17,p.y*17,p.z*17,3)),1.5f)*1.6f+ch*ss(.35f,1.f,h.e)*.9f*ss(.45f,.7f,ns(p.x*7,p.y*9,p.z*7));sp=.05f;}
   else if(h.m==5){float rg=.5f+.5f*sinf(h.w*46+5*f);al=mul(v(.50f,.33f,.19f),.55f+.35f*rg+.3f*(f-.5f));float ck=ss(.9f,1.f,h.w);al=mul(al,1-.8f*ck);}
   else if(h.m==6){al=v(.03f,.028f,.027f);sp=.22f;shn=18;}
   else {float q=ns(p.x*16,3,p.z*16);float c=fbm(p.x*26,p.y*26,p.z*26,3);al=mul(v(.13f,.12f,.115f),.35f+c);float b=ss(.012f,.07f,bedh(p.x,p.z));E=b*(powf(ss(.36f,.72f,c),1.7f)*2.4f+.30f*(1-q));}
   float ao=0,sc=1;for(int j=1;j<=4;j++){float hh=.028f*j*j*.6f+.01f;ao+=(hh-map(add(p,mul(n,hh)),0).d)*sc;sc*=.62f;}ao=cl(1-3.2f*ao,0.05f,1);
   V po=add(p,mul(n,.006f));
   // room fill : dim warm lamp up-left + ambient
   V ld=norm(v(-.45f,.75f,-1.f));float df=fmaxf(dot(n,ld),0);float inside=1;
   float amb=(.020f*(.6f+.4f*n.y)*ao+.060f*df*ao)*inside+.0008f;
   amb*=.62f*expf(-.10f*fmaxf(p.z,0));
   #pragma omp critical(z)
   {}
   base[i*3]+=al.x*amb*.42f*w;base[i*3+1]+=al.y*amb*.68f*w;base[i*3+2]+=al.z*amb*1.25f*w;
   for(int l=0;l<NL;l++){V d=sub(LP[l],p);float D2=dot(d,d),D=sqrtf(D2);d=mul(d,1/D);float nl=dot(n,d);float wrap=cl((nl+.18f)/1.18f,0,1);float at=1/(D2+.045f);float s1=0;
     if(wrap>0)s1=shad(po,LP[l],3.2f)*wrap; V hf=norm(sub(d,rd));float spc=sp*powf(fmaxf(dot(n,hf),0),shn)*(s1>0?s1/wrap:0)*4;
     float bounce=.045f*ao*(p.z>0?1.f:.0f);
     // room bounce onto outer face
     float outer=p.z<-9.f?.030f*ao*expf(-.55f*(p.x*p.x+(p.y-.3f)*(p.y-.3f)*1.2f))*(.55f+.45f*fmaxf(0,dot(n,norm(v(-p.x*.5f,-.75f,-1.f))))):0;
     float k=(s1+bounce)*at*w*.42f+outer*w*(h.m==3?2.6f:1.15f);float q=spc*at*w*.42f;
     Lt[l][i*3]+=(al.x*k+q)*1.0f;Lt[l][i*3+1]+=(al.y*k+q)*.47f;Lt[l][i*3+2]+=(al.z*k+q)*.17f;}
   em[i]+=E*w;ph[i]=6*fbm(p.x*6,p.y*6,p.z*6,2);
   float tz=p.z; for(int l=0;l<LAY;l++)vis[l][i]+=w*ss(-.05f,.07f,tz-LZ[l]);
  }}}
/* ---------- fluid ---------- */
#define SX 640
#define SY 432
#define HC (2.0f/SX)
#define Y0 .09f
#define IX(i,j) ((j)*SX+(i))
typedef struct{float *u,*v,*T,*p,*a,*b,*c,*src,*tg;int id,j0,j1;}Sim;
static float *fa(size_t n){return calloc(n,4);}
static inline float bil(const float*f,float x,float y){x=cl(x,0,SX-1.001f);y=cl(y,0,SY-1.001f);int i=x,j=y;x-=i;y-=j;const float*q=f+IX(i,j);return (q[0]*(1-x)+q[1]*x)*(1-y)+(q[SX]*(1-x)+q[SX+1]*x)*y;}
static inline float bsp(const float*f,float x,float y){int i=x+.5f,j=y+.5f;if(i<1||j<1||i>SX-2||j>SY-2)return bil(f,x,y);x-=i;y-=j;float a0=.5f*(.5f-x)*(.5f-x),a1=.75f-x*x,a2=.5f*(.5f+x)*(.5f+x),b0=.5f*(.5f-y)*(.5f-y),b1=.75f-y*y,b2=.5f*(.5f+y)*(.5f+y);const float*q=f+IX(i,j);
 return b0*(a0*q[-SX-1]+a1*q[-SX]+a2*q[-SX+1])+b1*(a0*q[-1]+a1*q[0]+a2*q[1])+b2*(a0*q[SX-1]+a1*q[SX]+a2*q[SX+1]);}
static float srcy(int l,float x,float*st){ // flame base height per layer
 *st=1;float y;
 if(l==0){y=.265f;*st=ss(.70f,.44f,fabsf(x));}
 else if(l==1){y=.285f;*st=ss(.64f,.38f,fabsf(x+.03f));}
 else if(l==2){y=mix(.49f+.05f*x,mix(.52f,.60f,ss(.5f,.1f,x)),ss(-.08f,.24f,x));*st=ss(.50f,.28f,fabsf(x+.02f));}
 else {y=.125f;*st=.75f*ss(.58f,.30f,fabsf(x));}
 return l==2?y-.092f:y;}
static void siminit(Sim*s,int id){int n=SX*SY;s->id=id;s->j0=9999;s->j1=0;s->tg=fa(n);s->u=fa(n);s->v=fa(n);s->T=fa(n);s->p=fa(n);s->a=fa(n);s->b=fa(n);s->c=fa(n);s->src=fa(n);
 for(int j=0;j<SY;j++)for(int i=0;i<SX;i++){float x=(i+.5f)*HC-1,y=(j+.5f)*HC+Y0,st;float yb=srcy(id,x,&st);float d=(y-yb)/.030f;d*=d;s->src[IX(i,j)]=st*expf(-d*d*d);if(s->src[IX(i,j)]>.01f){if(j<s->j0)s->j0=j;if(j>s->j1)s->j1=j;}}}
static void step(Sim*s,float t,float dt){int id=s->id;float r=dt/HC;float cool=id==3?2.9f:id==0?1.42f:id==1?1.55f:1.9f;float buoy=id==3?5.f:8.2f;
 // sources + forces
 for(int j=0;j<SY;j++)for(int i=0;i<SX;i++){int k=IX(i,j);float x=i*HC,y=j*HC;
  if(s->src[k]>.02f){float n=ns(x*7+id*31,t*1.5f,id*7.3f)*.62f+ns(x*19+id*11,t*3.4f,id*3.1f)*.38f;float slow=ns(x*2.6f,t*.45f,id*5+.5f);float qq=ss(.36f,.62f,n*.72f+slow*.36f);float q=qq*s->src[k];float tg=qq*fminf(1,s->src[k]*2.5f)*1.12f;
    s->tg[k]=tg;s->v[k]+=q*dt*5;}
  s->v[k]+=buoy*s->T[k]*dt;}
 // turbulence
 for(int j=2;j<SY-2;j++)for(int i=2;i<SX-2;i++){int k=IX(i,j);if(s->T[k]>.02f){float x=i*HC,y=j*HC;float n=ns(x*9+id*3,y*9-t*7,t*2.2f+id*9)-.5f,n2=ns(x*22+id*3,y*22-t*16,t*4+id*9)-.5f;s->u[k]+=(n*19+n2*17)*dt;}}
 // vorticity confinement
 float*w=s->a;for(int j=1;j<SY-1;j++)for(int i=1;i<SX-1;i++){int k=IX(i,j);w[k]=(s->v[k+1]-s->v[k-1]-s->u[k+SX]+s->u[k-SX])*.5f;}
 for(int j=2;j<SY-2;j++)for(int i=2;i<SX-2;i++){int k=IX(i,j);float gx=fabsf(w[k+1])-fabsf(w[k-1]),gy=fabsf(w[k+SX])-fabsf(w[k-SX]);float g=1/sqrtf(gx*gx+gy*gy+1e-6f);float e=5.5f*dt;s->u[k]+=e*gy*g*w[k];s->v[k]-=e*gx*g*w[k];}
 // projection with expansion in hot gas
 float*d=s->b,*p=s->p;for(int j=1;j<SY-1;j++)for(int i=1;i<SX-1;i++){int k=IX(i,j);d[k]=(s->u[k+1]-s->u[k-1]+s->v[k+SX]-s->v[k-SX])*.5f-HC*2.6f*s->src[k]*s->T[k];}
 for(int it=0;it<36;it++)for(int c=0;c<2;c++)for(int j=1;j<SY-1;j++){float*q=p+j*SX,*dd=d+j*SX;
   #pragma omp simd
   for(int i=1+((j+c)&1);i<SX-1;i+=2)q[i]+=1.75f*(.25f*(q[i-1]+q[i+1]+q[i-SX]+q[i+SX]-dd[i])-q[i]);
   if(c){q[0]=q[1];q[SX-1]=q[SX-2];if(j==1)memcpy(p,p+SX,SX*4);}}
 for(int j=1;j<SY-1;j++)for(int i=1;i<SX-1;i++){int k=IX(i,j);s->u[k]-=.5f*(p[k+1]-p[k-1]);s->v[k]-=.5f*(p[k+SX]-p[k-SX]);}
 for(int j=0;j<SY;j++){s->u[IX(0,j)]=s->u[IX(SX-1,j)]=0;}
 for(int i=0;i<SX;i++){s->v[i]=0;s->v[IX(i,SY-1)]=s->v[IX(i,SY-2)];s->u[IX(i,SY-1)]=s->u[IX(i,SY-2)];}
 // advect (MacCormack for T)
 float dmp=1-.55f*dt;
 for(int k=0;k<SX*SY;k++){s->u[k]*=1-3.2f*dt;}
 static __thread float*bu=0,*bv=0;if(!bu){bu=fa(SX*SY);bv=fa(SX*SY);}
 for(int j=0;j<SY;j++)for(int i=0;i<SX;i++){int k=IX(i,j);float x=i*HC-1,y=j*HC;float hh=y+Y0-(id==3?.11f:id==2?.39f:.275f);hh=hh<0?0:hh;float V0=(id==3?.45f:.62f)+1.15f*sqrtf(hh);
  float n=ns(x*4.2f+id*13,y*3.4f-t*1.9f,t*.7f+id*3)-.5f,n2=ns(x*11+id*7,y*8-t*7.f,t*1.6f+id*5)-.5f,g=ss(0,.25f,hh);
  bu[k]=(n*1.7f+n2*.95f)*g*(id==3?.5f:1)-x*.62f*ss(.0f,.4f,hh);bv[k]=V0*(1+.5f*n2);}
 for(int j=0;j<SY;j++)for(int i=0;i<SX;i++){int k=IX(i,j);float mx=i-.5f*r*s->u[k],my=j-.5f*r*s->v[k];float uu=bil(s->u,mx,my),vv=bil(s->v,mx,my);float x=i-r*uu,y=j-r*vv;s->a[k]=bil(s->u,x,y)*dmp;s->b[k]=bil(s->v,x,y)*dmp;bu[k]+=.42f*uu;bv[k]+=.42f*vv;s->c[k]=bil(s->T,i-r*bu[k],j-r*bv[k]);}
 float*nt=s->u;/*reuse old u after computing*/ static __thread float*tmp=0;if(!tmp)tmp=fa(SX*SY);
 for(int j=0;j<SY;j++)for(int i=0;i<SX;i++){int k=IX(i,j);float uu=bu[k],vv=bv[k];float bk=bil(s->c,i+r*uu,j+r*vv);float val=s->c[k]+.2f*(s->T[k]-bk);
   float x=cl(i-r*uu,0,SX-1.001f),y=cl(j-r*vv,0,SY-1.001f);const float*q=s->T+IX((int)x,(int)y);float lo=fminf(fminf(q[0],q[1]),fminf(q[SX],q[SX+1])),hi=fmaxf(fmaxf(q[0],q[1]),fmaxf(q[SX],q[SX+1]));
   val=cl(val,lo,hi);{float cx=i*HC-1;float cn=ns(cx*6.5f+id*17-(j*HC)*.6f,j*HC*2.2f-t*2.4f,t*.8f+id*4);float cd=cool*dt*(.75f+.75f*(1-val))*(.80f+1.25f*cn+1.5f*(ns(cx*21+id*5+2.2f*cn,j*HC*6-t*8.f,t*1.3f+id*2)-.5f)*ss(0,.5f,cn+.2f))*(1+1.5f*cx*cx);val-=cd;if(j>=s->j0-2&&j<=s->j1+14)for(int m=0;m<6;m++){float fs=m/6.f;float cand=bil(s->tg,i-fs*r*uu,j-fs*r*vv)-cd*fs;if(cand>val)val=cand;};}if(j>SY-20)val-=.05f;tmp[k]=val>0?val:0;}
 (void)nt;memcpy(s->T,tmp,SX*SY*4);float*q;q=s->u;s->u=s->a;s->a=q;q=s->v;s->v=s->b;s->b=q;}
static inline float emis(float T){float a=ss(.02f,.62f,T);return a*(.13f+.86f*T*T*T);}
/* ---------- main ---------- */
static void blur(float*f,int w,int h,int r,float*t){ // 3ch box, both axes, x3
 for(int it=0;it<3;it++){
 #pragma omp parallel for
 for(int y=0;y<h;y++)for(int c=0;c<3;c++){float s=0;float*a=f+y*w*3+c,*b=t+y*w*3+c;for(int x=-r;x<=r;x++)s+=a[3*(x<0?0:x)];for(int x=0;x<w;x++){b[3*x]=s/(2*r+1);int p=x+r+1,q=x-r;s+=a[3*(p>=w?w-1:p)]-a[3*(q<0?0:q)];}}
 #pragma omp parallel for
 for(int x=0;x<w*3;x++){float s=0;for(int y=-r;y<=r;y++)s+=t[(y<0?0:y)*w*3+x];for(int y=0;y<h;y++){f[y*w*3+x]=s/(2*r+1);int p=y+r+1,q=y-r;s+=t[(p>=h?h-1:p)*w*3+x]-t[(q<0?0:q)*w*3+x];}}}}
#define PRE 230
#define XF 42
int main(int c,char**a){ // mode: "test f1 f2.." writes ppm ; "run" writes raw to stdout
 int test=!strcmp(a[1],"test");rocks();ro=v(0,1.10f,-3.95f);fw=norm(sub(v(0,.555f,.3f),ro));rt=norm(cross(v(0,1,0),fw));up=cross(fw,rt);th=.2f;
 base=fa(NP*3);em=fa(NP);ph=fa(NP);for(int i=0;i<NL;i++)Lt[i]=fa(NP*3);for(int i=0;i<LAY;i++)vis[i]=fa(NP);
 double t0=omp_get_wtime();
 FILE*g=fopen("scene.bin","rb");if(g){fread(base,4,NP*3,g);fread(em,4,NP,g);fread(ph,4,NP,g);for(int i=0;i<NL;i++)fread(Lt[i],4,NP*3,g);for(int i=0;i<LAY;i++)fread(vis[i],4,NP,g);fclose(g);}
 else{scene(1,2);g=fopen("scene.bin","wb");fwrite(base,4,NP*3,g);fwrite(em,4,NP,g);fwrite(ph,4,NP,g);for(int i=0;i<NL;i++)fwrite(Lt[i],4,NP*3,g);for(int i=0;i<LAY;i++)fwrite(vis[i],4,NP,g);fclose(g);}
 fprintf(stderr,"scene %.1fs\n",omp_get_wtime()-t0);
 // Snow scatters far more light than one bounce gives: lift firelight where the moonlit base is bright.
 for(int i=0;i<NP;i++){float k=1+1.9f*ss(.006f,.016f,base[i*3+2]);if(k>1)for(int l=0;l<NL;l++)for(int c=0;c<3;c++)Lt[l][i*3+c]*=k;}
 int n=SX*SY;Sim S[LAY];float*cur[LAY];uint16_t*pre[LAY];for(int l=0;l<LAY;l++){siminit(S+l,l);cur[l]=fa(n);pre[l]=malloc((size_t)n*PRE*2);}
 // coordinates of each pixel in each layer's plane
 float*cx[LAY],*cy[LAY];for(int l=0;l<LAY;l++){cx[l]=fa(NP);cy[l]=fa(NP);
  #pragma omp parallel for
  for(int i=0;i<NP;i++){V d=rayd(i%W+.5f,i/W+.5f);float t=(LZ[l]-ro.z)/d.z;float x=(ro.x+d.x*t+1)/HC-.5f,y=(ro.y+d.y*t-Y0)/HC-.5f;if(x<0||y<0||x>SX-2||y>SY-2||vis[l][i]==0)x=-1;cx[l][i]=x;cy[l][i]=y;}}
 float*img=fa(NP*3),*q4=fa(NP/16*3),*q5=fa(NP/16*3),*tm=fa(NP/16*3);uint8_t*out=malloc(NP*3);
 static uint8_t lut[4096];for(int i=0;i<4096;i++){}
 static float sinl[1024];for(int i=0;i<1024;i++)sinl[i]=sinf(i*6.2831853f/1024);
 static float ramp[1025][3];for(int i=0;i<=1024;i++){float e=i/1024.f*2.4f;ramp[i][0]=e*3.0f;ramp[i][1]=.86f*powf(e,1.5f);ramp[i][2]=.13f*powf(e,2.4f);}
 int last=test?atoi(a[c-1]):NF-1;int warm=90;
 for(int f=-warm-PRE;f<=last;f++){
  #pragma omp parallel for schedule(dynamic,1)
  for(int l=0;l<LAY;l++){for(int k=0;k<2;k++)step(S+l,50+(f+k*.5f)/FPS,.5f/FPS);
   if(f<-PRE)continue;if(f<0){uint16_t*o=pre[l]+(size_t)(f+PRE)*n;for(int i=0;i<n;i++)o[i]=cl(emis(S[l].T[i]),0,2.4f)*27000;continue;}
   int ws=NF-PRE+10+l*(XF+8);float w=ss(ws,ws+XF,f);if(f<ws)for(int i=0;i<n;i++)cur[l][i]=emis(S[l].T[i]);
   else{uint16_t*o=pre[l]+(size_t)(f-NF+PRE)*n;for(int i=0;i<n;i++)cur[l][i]=(1-w)*emis(S[l].T[i])+w*o[i]/27000.f;}}
  if(f<0)continue;
  if(test){int ok=0;for(int i=2;i<c;i++)ok|=atoi(a[i])==f;if(!ok)continue;}
  float wt[NL]={0};for(int l=0;l<LAY;l++)for(int j=0;j<SY;j+=2)for(int i=0;i<SX;i+=2){float e=cur[l][IX(i,j)];if(e<=0)continue;float x=i*HC-1,y=j*HC+Y0;if(l==3)wt[5]+=e*2;else if(y>.72f)wt[x<0?3:4]+=e;else wt[x<-.3f?0:x<.3f?1:2]+=e;}
  float gn[NL]={4300,4300,4300,2600,2600,3600};for(int l=0;l<NL;l++)wt[l]=.16f+1.15f*powf(wt[l]/gn[l],.8f);
  if(f%60==0)fprintf(stderr,"f%d wt %.2f %.2f %.2f %.2f %.2f %.2f  %.1fs\n",f,wt[0],wt[1],wt[2],wt[3],wt[4],wt[5],omp_get_wtime()-t0);
  float tl=(float)f/NF;float s1=tl*11*1024,s2=tl*19*1024;
  #pragma omp parallel for
  for(int y=0;y<H;y++){int o=y*W;float*r=img+o*3;
   #pragma omp simd
   for(int i=0;i<W*3;i++){int k=o*3+i;r[i]=base[k]+wt[0]*Lt[0][k]+wt[1]*Lt[1][k]+wt[2]*Lt[2][k]+wt[3]*Lt[3][k]+wt[4]*Lt[4][k]+wt[5]*Lt[5][k];}
   for(int x=0;x<W;x++){int k=o+x;if(em[k]>.004f){float p=ph[k];float m=.62f+.24f*sinl[(int)(p*512+s1)&1023]+.20f*sinl[(int)(p*930+300+s2)&1023];float e=em[k]*m;r[x*3]+=1.25f*e;r[x*3+1]+=.30f*e*sqrtf(e);r[x*3+2]+=.030f*e*e;}
    float e=0;for(int l=0;l<LAY;l++)if(cx[l][k]>=0){float z=bsp(cur[l],cx[l][k],cy[l][k])*vis[l][k];e+=z*(l==0?.62f:l==1?.72f:l==2?.72f:.55f);}
    if(e>.0005f){int q=e/2.4f*1024;if(q>1024)q=1024;float tr=1-.55f*cl(e,0,1);r[x*3]=r[x*3]*tr+ramp[q][0];r[x*3+1]=r[x*3+1]*tr+ramp[q][1];r[x*3+2]=r[x*3+2]*tr+ramp[q][2];}}}
  // sparks
  for(int s=0;s<170;s++){float b=hsh(s,1,5)*NF,life=(.9f+1.5f*hsh(s,2,5))*FPS;float ag=f-b;if(ag<0)ag+=NF;if(ag>=life)continue;float x0=(hsh(s,3,5)-.5f)*1.5f,y0=.33f+.2f*hsh(s,4,5),z0=.15f+.35f*hsh(s,6,5),sp=.35f+.45f*hsh(s,7,5),br=.5f+1.2f*hsh(s,8,5);
   float px=0,py=0;for(int k=0;k<=8;k++){float t=(ag-(k/8.f)*.7f)/FPS;if(t<0)break;float yy=y0+sp*t*(1+.25f*t)+.03f*sinf(t*7+s),xx=x0+.05f*sinf(t*4.5f+s*2)+.025f*sinf(t*11+s*5)+(hsh(s,9,5)-.5f)*.35f*t;V d=sub(v(xx,yy,z0),ro);float dz=dot(d,fw);float sx=(dot(d,rt)/dz/(th*W/H)+1)*.5f*W,sy=(1-dot(d,up)/dz/th)*.5f*H;
    float fd=powf(1-ag/life,.8f)*br*(.7f+.3f*sinf(ag*1.9f+s))*.45f;float R=1.0f+.6f*hsh(s,10,5);for(int yy2=sy-4;yy2<=sy+4;yy2++)for(int xx2=sx-4;xx2<=sx+4;xx2++)if(xx2>=0&&yy2>=0&&xx2<W&&yy2<H){float dx=xx2+.5f-sx,dy=yy2+.5f-sy;float g=expf(-(dx*dx+dy*dy)/(R*R))*fd;float*q=img+(yy2*W+xx2)*3;q[0]+=g*2.2f;q[1]+=g*.95f;q[2]+=g*.2f;}}}
  // bloom
  int w4=W/4,h4=H/4;
  #pragma omp parallel for
  for(int y=0;y<h4;y++)for(int x=0;x<w4;x++)for(int k=0;k<3;k++){float s=0;for(int j=0;j<4;j++)for(int i=0;i<4;i++)s+=fminf(img[((y*4+j)*W+x*4+i)*3+k],5.f);q4[(y*w4+x)*3+k]=s/16;}
  blur(q4,w4,h4,4,tm);memcpy(q5,q4,NP/16*3*4);blur(q5,w4,h4,26,tm);
  #pragma omp parallel for
  for(int y=0;y<H;y++){float fy=cl((y+.5f)/4-.5f,0,h4-1.01f);int j=fy;fy-=j;for(int x=0;x<W;x++){float fx=cl((x+.5f)/4-.5f,0,w4-1.01f);int i=fx;fx-=i;int k0=(j*w4+i)*3;float vx=(x-W/2)/(float)W,vy=(y-H/2)/(float)H;float vg=1-.75f*(vx*vx+vy*vy);
    float dn=(hsh(x,y,f)-.5f);for(int k=0;k<3;k++){int q=k0+k;
     #define BB(A) ((A[q]*(1-fx)+A[q+3]*fx)*(1-fy)+(A[q+w4*3]*(1-fx)+A[q+w4*3+3]*fx)*fy)
     float z=img[(y*W+x)*3+k]+.07f*BB(q4)+.035f*BB(q5);z*=vg*1.25f;z=1-expf(-z);z=powf(z,1/2.2f)*255+dn*1.2f;out[(y*W+x)*3+k]=cl(z+.5f,0,255);}}}
  if(test){char nm[64];sprintf(nm,"t%04d.ppm",f);FILE*o=fopen(nm,"wb");fprintf(o,"P6 %d %d 255\n",W,H);fwrite(out,1,NP*3,o);fclose(o);}else if(fwrite(out,1,NP*3,stdout)!=NP*3)return 1;}
 fprintf(stderr,"done %.1fs\n",omp_get_wtime()-t0);return 0;}
