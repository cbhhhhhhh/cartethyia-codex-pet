// Frame-specific light cue on the bow only. Positions are measured on take C.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <vector>
using namespace std;
constexpr int N=2048;
struct Cue {int frame;double hx,hy,tx,ty,span,power;};
Cue cues[]={
 {8,232,430,133,331,.02,.08},{9,232,429,134,329,.05,.2},
 {10,233,427,135,325,.13,.36},{11,233,423,134,319,.29,.55},
 {12,234,419,135,308,.56,.74},{13,241,410,139,294,.82,.91},
 {14,254,399,145,282,1,1},{15,256,394,156,266,1,.87},
 {16,259,391,168,253,1,.62},{17,262,385,176,247,1,.40},
 {18,263,383,179,247,1,.22},{19,263,382,179,247,1,.09},
 {20,263,382,179,247,1,.03},
 {229,246,393,162,257,1,.04},{230,243,398,155,271,1,.12},
 {231,240,404,145,303,1,.24},{232,235,412,141,324,1,.45},
 {233,233,418,142,350,1,.72},{234,232,425,144,379,1,1},
 {235,232,427,144,386,.82,.91},{236,232,429,144,391,.60,.75},
 {237,232,430,144,394,.38,.57},{238,232,430,144,396,.18,.39},
 {239,232,430,144,396,.07,.22},{240,232,430,144,396,.01,.08}
};
double sat(double x){return clamp(x,0.,1.);}
double s(double t){t=sat(t);return t*t*(3-2*t);}
double g(double d,double r){return exp(-d*d/(2*r*r));}
void over(unsigned char *p,double a,double r,double green,double b){
 a=sat(a);
 double c[4]={b,green,r,255};for(int k=0;k<4;k++)p[k]=lround(c[k]*a+p[k]*(1-a));
}
void paint(vector<unsigned char>&im,Cue c){
 double dx=c.tx-c.hx,dy=c.ty-c.hy,L=hypot(dx,dy);dx/=L;dy/=L;
 double end=L*c.span;
 for(int y=191*N/672;y<481*N/672;y++)for(int x=88*N/672;x<287*N/672;x++){
   auto *p=&im[(y*N+x)*4];double u=(x+.5)*672/N-c.hx,v=(y+.5)*672/N-c.hy;
   double t=u*dx+v*dy,h=abs(u*dy-v*dx),q=clamp(t,0.,end);
   double dist=hypot(h,t-q), grip=.34+.66*s(t/20);
   double k=c.power*grip;
   over(p,k*.20*g(dist,8.0),255,184,45);
   over(p,k*.65*g(dist,3.1),255,198,59);
   over(p,k*.93*g(dist,1.35),255,253,202);
   double a=u-dx*end,b=v-dy*end,d=hypot(a,b);
   over(p,c.power*.38*g(d,7.6),255,204,53);
   over(p,c.power*.94*g(d,2.8),255,247,159);
   over(p,c.power*max(g(a,.7)*g(b,5.2),g(b,.6)*g(a,4.1)),255,255,235);
   for(int j=0;j<9;j++){
    double time=c.frame<100?(c.frame-8.)/12.:(c.frame-229.)/11.;
    double tt=(.13+fmod(j*.38197,.80))*L;
    double side=(j%2?-1.:1.)*(8+fmod(7*j,18)+time*6);
    double px=dx*tt-dy*side+sin(j*1.2)*time*5;
    double py=dy*tt+dx*side-time*14;
    double fade=s((end-tt+17)/29)*pow(sin(3.14159265*time),2)*(.6+.4*cos(j*3+time*5));
    double sx=u-px,sy=v-py,rad=hypot(sx,sy);
    if(rad>10 || fade<.01)continue;
    over(p,fade*.43*g(rad,3.3),255,210,84);
    over(p,fade*max(g(rad,1.3),max(g(sx,.63)*g(sy,2.6),g(sx,2.1)*g(sy,.59))),255,252,197);
   }
 }
}
int main(){
 vector<unsigned char> im(N*N*4);int n=0;
 while(fread(im.data(),1,im.size(),stdin)==im.size()){
   for(auto c:cues)if(c.frame==n)paint(im,c);
   if(fwrite(im.data(),1,im.size(),stdout)!=im.size())return 3;
   n++;
 }
 return n==243?0:1;
}
