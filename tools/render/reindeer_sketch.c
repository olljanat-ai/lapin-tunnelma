// Reindeer made only of formulas: smooth union of cones on a posed skeleton, sphere traced.
// deer <W> <H> <mode> <out.raw RGBA float>  mode: t0 list on stdin -> frames. camera orthographic-ish side view.
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct{float x,y,z;}V;
static V v(float x,float y,float z){V a={x,y,z};return a;}
static V add(V a,V b){return v(a.x+b.x,a.y+b.y,a.z+b.z);} static V sub(V a,V b){return v(a.x-b.x,a.y-b.y,a.z-b.z);}
static V mul(V a,float s){return v(a.x*s,a.y*s,a.z*s);} static float dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
static float len(V a){return sqrtf(dot(a,a));} static V nrm(V a){return mul(a,1/(len(a)+1e-9f));}
static float cl(float x,float a,float b){return x<a?a:x>b?b:x;} static float mixf(float a,float b,float t){return a+(b-a)*t;}
static float ss(float a,float b,float x){x=cl((x-a)/(b-a),0,1);return x*x*(3-2*x);}
static float h3(int x,int y,int z){unsigned h=x*374761393u+y*668265263u+z*2147483647u;h=(h^(h>>13))*1274126177u;return((h^(h>>16))&0xffffff)/16777215.f;}
static float noise(V p){int i=floorf(p.x),j=floorf(p.y),k=floorf(p.z);float u=p.x-i,w=p.y-j,q=p.z-k;u=u*u*(3-2*u);w=w*w*(3-2*w);q=q*q*(3-2*q);
 #define L(a,b,t) mixf(a,b,t)
 return L(L(L(h3(i,j,k),h3(i+1,j,k),u),L(h3(i,j+1,k),h3(i+1,j+1,k),u),w),L(L(h3(i,j,k+1),h3(i+1,j,k+1),u),L(h3(i,j+1,k+1),h3(i+1,j+1,k+1),u),w),q);}
// part: cone a(ra)-b(rb), flat = squash in z, k = blend, colour id
typedef struct{V a,b;float ra,rb,fz,k;int c;V r0,r1;}Part;
static Part P[96];static int N;static int calf;static float bcx,bcy,bcz,bcr;
static void cone(V a,float ra,V b,float rb,float fz,float k,int c){Part p={a,b,ra,rb,fz,k,c};P[N++]=p;}
static V ik(V a,V c,float l1,float l2,float dir){V d=sub(c,a);float L=cl(len(d),fabsf(l1-l2)+.001f,(l1+l2)*.999f);V u=nrm(d);
 float x=(L*L+l1*l1-l2*l2)/(2*L),y=sqrtf(fmaxf(0,l1*l1-x*x));V n=v(-u.y*dir,u.x*dir,0);return add(add(a,mul(u,x)),mul(n,y));}
static float gait(float ph,float duty,float stride,float lift,float*up){ph-=floorf(ph);if(ph<duty){*up=0;return stride*(.5f-ph/duty);}
 float s=(ph-duty)/(1-duty);*up=lift*sinf(3.14159f*powf(s,.8f));float e=s*s*(3-2*s);return stride*(-.5f+e);}
static void pose(int isCalf,float t,float speed,float headDown){N=0;calf=isCalf;
 float stride=isCalf?.62f:.80f,duty=.64f;float cyc=t*speed*duty/stride;           // stance length/duty = travel in one cycle
 float bob=.012f*sinf(4*3.14159f*cyc),nod=.035f*sinf(4*3.14159f*cyc+.8f),sway=.012f*sinf(2*3.14159f*cyc);
 float lg=isCalf?1.06f:1,by=bob+(isCalf?.03f:0),bt=isCalf?.88f:1,xl=isCalf?.88f:1;
 #define B(x,y,z) v((x)*xl,(y)+by,(z)+sway)
 // trunk
 cone(B(-.50f,.90f,0),.185f*bt,B(-.05f,.815f,0),.235f*bt,.86f,.12f,0);
 cone(B(-.05f,.815f,0),.235f*bt,B(.40f,.82f,0),.222f*bt,.84f,.12f,0);
 cone(B(-.52f,.97f,0),.105f*bt,B(.34f,.985f,0),.115f*bt,.8f,.13f,0);
 cone(B(.40f,.80f,0),.20f*bt,B(.50f,.86f,0),.17f*bt,.8f,.12f,0);
 // neck and head
 float ny=isCalf?.05f:0;V poll=B(mixf(.95f,.90f,headDown)*(isCalf?.94f:1),mixf(1.10f+ny,.52f,headDown)+nod*(1-headDown),0);
 V nose=add(poll,isCalf?v(.24f,mixf(-.13f,-.22f,headDown),0):v(.31f,mixf(-.18f,-.27f,headDown),0));
 V nb=B(.47f,.92f,0);
 cone(nb,.175f*bt,add(poll,v(-.03f,-.02f,0)),.098f*bt,.72f,.10f,1);
 cone(B(.52f,.77f,0),.115f*bt,add(poll,v(-.01f,-.115f,0)),.062f*bt,.55f,.09f,1);          // mane under the neck
 V hd=nrm(sub(nose,poll));V hu=v(-hd.y,hd.x,0);
 cone(add(poll,mul(hd,.02f)),.088f*(isCalf?.92f:1),add(poll,mul(hd,.17f)),.07f*(isCalf?.92f:1),.78f,.05f,2);
 cone(add(poll,mul(hd,.12f)),.066f,nose,.047f,.8f,.05f,2);
 cone(add(nose,mul(hd,-.03f)),.050f,add(nose,mul(hd,.012f)),.046f,.95f,.03f,3);
 for(int s=-1;s<2;s+=2){float fl=.02f*sinf(t*1.7f+s);
  V e0=add(add(poll,mul(hu,.045f)),v(-.01f,0,s*.06f));cone(e0,.022f,add(e0,v(-.045f+fl,.045f,s*.075f)),.030f,1,.012f,2);cone(add(e0,v(-.045f+fl,.045f,s*.075f)),.030f,add(e0,v(-.07f+fl,.07f,s*.12f)),.010f,1,.01f,2);
  V ey=add(add(poll,mul(hd,.125f)),add(mul(hu,.028f),v(0,0,s*.056f)));cone(ey,.0135f,ey,.0135f,1,.002f,7);}
 // antlers
 if(!isCalf)for(int s=-1;s<2;s+=2){V b=add(add(poll,mul(hu,.075f)),v(.03f,0,s*.035f));V q[7];
  float X[7]={0,-.07f,-.15f,-.17f,-.10f,.01f,.09f},Y[7]={0,.08f,.17f,.29f,.40f,.47f,.50f},Z[7]={0,.05f,.11f,.17f,.19f,.18f,.15f};
  for(int i=0;i<7;i++)q[i]=add(b,v(X[i],Y[i],s*Z[i]));
  for(int i=0;i<6;i++)cone(q[i],.0155f-.0015f*i,q[i+1],.014f-.0015f*i,1,.006f,6);
  cone(q[0],.012f,add(b,v(.12f,.07f,s*.03f)),.009f,1,.006f,6);cone(add(b,v(.12f,.07f,s*.03f)),.009f,add(b,v(.17f,.13f,s*.02f)),.005f,1,.005f,6);
  cone(q[2],.011f,add(b,v(.02f,.25f,s*.13f)),.005f,1,.006f,6);cone(q[4],.010f,add(q[4],v(-.07f,.10f,s*.02f)),.004f,1,.006f,6);cone(q[5],.009f,add(q[5],v(-.02f,.11f,-s*.01f)),.004f,1,.005f,6);}
 cone(B(-.665f,.95f,0),.045f,B(-.725f,.84f,0),.030f,.8f,.04f,4);                          // tail
 // legs: order LH LF RH RF
 for(int i=0;i<4;i++){int front=i&1,s=i<2?1:-1;float up,ph=cyc-(i==0?0:i==1?.25f:i==2?.5f:.75f),gx=gait(ph,duty,stride,front?.13f:.11f,&up);
  float z=s*(front?.085f:.095f);if(speed<=0){gx=(front?.06f:-.05f)*s;up=0;}
  float lift=up/.13f;
  if(front){V sh=B(.36f,.86f,z*1.1f);V el=B(.31f+gx*.12f,.645f,z*1.15f);V ft=v((.38f)*xl+gx,.105f*lg+up,z);ft.x-=lift*.05f;
   V kn=ik(el,ft,.285f*lg,.27f*lg,1);
   cone(sh,.125f*bt,el,.075f*bt,.62f,.09f,0);cone(el,.066f*bt,kn,.034f,.8f,.05f,5);cone(kn,.036f,ft,.025f,.9f,.02f,5);
   V hf=add(ft,v(.035f-lift*.05f,-.075f*lg,0));cone(ft,.028f,hf,.032f,1,.015f,8);cone(add(hf,v(-.015f,0,0)),.034f,add(hf,v(.045f,-.012f,0)),.024f,1.15f,.012f,9);}
  else{V hp=B(-.46f,.87f,z);V st=B(-.33f+gx*.20f,.655f,z*1.2f);V ft=v((-.50f)*xl+gx,.105f*lg+up,z);ft.x-=lift*.04f;
   V hk=ik(st,ft,.325f*lg,.335f*lg,-1);
   cone(hp,.165f*bt,st,.10f*bt,.6f,.10f,0);cone(st,.092f*bt,hk,.040f,.72f,.06f,5);cone(hk,.040f,ft,.027f,.8f,.02f,5);cone(add(hk,v(-.02f,.02f,0)),.022f,hk,.03f,.8f,.02f,5);
   V hf=add(ft,v(.035f-lift*.05f,-.075f*lg,0));cone(ft,.029f,hf,.032f,1,.015f,8);cone(add(hf,v(-.015f,0,0)),.034f,add(hf,v(.045f,-.012f,0)),.024f,1.15f,.012f,9);}
 }
}
static float cd(V p,const Part*q){V a=q->a,b=q->b;p.z=a.z+(p.z-a.z-0)/q->fz;b.z=a.z+(b.z-a.z)/q->fz;V ba=sub(b,a),pa=sub(p,a);float l=dot(ba,ba);float h=l>1e-9f?cl(dot(pa,ba)/l,0,1):0;
 return (len(sub(pa,mul(ba,h)))-mixf(q->ra,q->rb,h))*fminf(1,q->fz+.12f);}
static float fur(V p){return noise(v(p.x*42+p.y*18,p.y*95,p.z*80))*.6f+noise(v(p.x*95+p.y*40,p.y*200,p.z*170))*.4f;}
static float map(V p,float*w){float d=9;if(w)memset(w,0,40);for(int i=0;i<N;i++){float e=cd(p,&P[i]);float k=P[i].k;if(w){float g=expf(-e/(k*.28f+.004f));if(g>1e9f)g=1e9f;w[P[i].c]+=g;}
  float h=cl(.5f+.5f*(d-e)/k,0,1);d=mixf(d,e,h)-k*h*(1-h);}return d;}
static float mapf(V p){float w[10];float d=map(p,0);if(d>.05f)return d;d=map(p,w);float s=0;for(int i=0;i<10;i++)s+=w[i];float hair=(w[0]+w[4]+1.5f*w[1]+.25f*w[2]+.25f*w[5]+.4f*w[8])/(s+1e-9f);return d-(fur(p)-.45f)*.030f*hair;}
static void shade(V p,V n,float*rgb){float w[10];map(p,w);float s=0;for(int i=0;i<10;i++)s+=w[i]*(i==2?3.5f:1);
 float y=p.y,x=p.x,nn=noise(mul(p,7)),f=fur(p);
 float back[3]={.150f,.122f,.105f},side[3]={.40f,.37f,.34f},neck[3]={.56f,.535f,.50f},face[3]={.115f,.092f,.080f},nosec[3]={.33f,.30f,.28f},leg[3]={.125f,.10f,.085f},white[3]={.66f,.64f,.61f},ant[3]={.27f,.21f,.16f},eye[3]={.008f,.007f,.007f},hoof[3]={.03f,.027f,.025f};
 float m=calf?.88f:1;float n2=noise(v(p.x*3.1f,p.y*3.7f,p.z*3+9));float flank=ss(1.0f,.74f,y+nn*.10f+n2*.08f-.04f)*ss(.58f,.76f,y)*ss(-.60f,-.05f,x);float shd=ss(-.12f,.52f,x+(n2-.5f)*.35f+(nn-.5f)*.15f);
 for(int c=0;c<3;c++){float b=mixf(back[c],side[c],cl(flank*.8f+shd*.62f,0,1));b=mixf(b,white[c],ss(-.56f,-.66f,x)*ss(1.0f,.93f,y)*.8f);
  float nk=mixf(neck[c],back[c]*1.5f,ss(.25f,.9f,n.y)*.55f);
  float col=b*w[0]+nk*w[1]+face[c]*w[2]*3.5f+nosec[c]*w[3]+white[c]*w[4]+leg[c]*w[5]+ant[c]*w[6]+eye[c]*w[7]+white[c]*.75f*w[8]+hoof[c]*w[9];
  rgb[c]=col/(s+1e-9f)*m*(.72f+.55f*f)*(.85f+.3f*nn);}}
int main(int c,char**a){int W=atoi(a[1]),H=atoi(a[2]);float x0=atof(a[3]),y0=atof(a[4]),wid=atof(a[5]);float yaw=atof(a[6]);FILE*o=fopen(a[7],"wb");
 float t,sp,hd;int cf;float*im=malloc(W*H*16);float ca=cosf(yaw),sa=sinf(yaw);
 while(scanf("%d %f %f %f",&cf,&t,&sp,&hd)==4){float sc=cf?.72f:1;pose(cf,t,sp/sc,hd);memset(im,0,W*H*16);
 #pragma omp parallel for schedule(dynamic,4)
 for(int j=0;j<H;j++)for(int i=0;i<W;i++){float px=(x0+(i+.5f)/W*wid)/sc,py=(y0+wid*H/W-(j+.5f)/W*wid)/sc;
  V ro=v(px*ca+2*sa,py+.16f,-px*sa+2*ca),rd=nrm(v(-sa,-.08f,-ca));float d=0;int hit=0;
  for(int s=0;s<110&&d<4;s++){float e=mapf(add(ro,mul(rd,d)));if(e<.0012f){hit=1;break;}d+=e*.72f;}
  if(!hit)continue;V p=add(ro,mul(rd,d));float e=.0035f;V n=nrm(v(mapf(add(p,v(e,0,0)))-mapf(add(p,v(-e,0,0))),mapf(add(p,v(0,e,0)))-mapf(add(p,v(0,-e,0))),mapf(add(p,v(0,0,e)))-mapf(add(p,v(0,0,-e)))));
  float al[3];shade(p,n,al);float ao=1;for(int s=1;s<5;s++){float h=.045f*s;ao-=(h-cl(map(add(p,mul(n,h)),0),0,h))*1.9f/s;}ao=cl(ao,.22f,1);
  float sky=.5f+.5f*n.y,L=cl(dot(n,nrm(v(.35f,.75f,.55f)))*.55f+.45f,0,1);float rim=powf(1-cl(-dot(n,rd),0,1),3)*.25f;float bounce=cl(-n.y,0,1)*.38f;
  float I=(sky*.62f+L*.42f+bounce+rim)*ao;float*q=im+4*(j*W+i);for(int k=0;k<3;k++)q[k]=al[k]*I;q[3]=1;}
 fwrite(im,16,W*H,o);}
}
