// Green-screen video matte. Recover fine ink edges with local luminance,
// since chroma is subsampled in the source movie. No temporal frame synthesis.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>
using namespace std;
float sat(float x) {return clamp(x,0.f,1.f);}
int asByte(float x) {return int(clamp(round(x),0.f,255.f));}
struct RGB {float r,g,b;
 RGB operator+(RGB c)const{return{r+c.r,g+c.g,b+c.b};}
 RGB operator-(RGB c)const{return{r-c.r,g-c.g,b-c.b};}
 RGB operator*(float t)const{return{r*t,g*t,b*t};}
 float y()const{return r*.2126f+g*.7152f+b*.0722f;}
 float green()const{return g-max(r,b);}
};
float dot(RGB a,RGB b){return a.r*b.r+a.g*b.g+a.b*b.b;}
int main(int argc,char**argv){
 if(argc<3)return 2;
 int w=atoi(argv[1]),h=atoi(argv[2]),n=w*h,frame=0;
 bool premul=argc>3 && argv[3][0]=='p';
 vector<unsigned char> in(n*3),out(n*4);vector<RGB> image(n);
 vector<float> coarse(n);
 while(fread(in.data(),1,in.size(),stdin)==in.size()){
  RGB bg{0,0,0};int count=0;
  for(int i=0;i<n;i++){
   auto c=image[i]=RGB{float(in[3*i]),float(in[3*i+1]),float(in[3*i+2])};
   if((i<w*10 || i>n-10*w || i%w<8 || i%w>w-8) && c.green()>95){bg=bg+c;count++;}
  }
  if(count<10){fprintf(stderr,"Missing green in frame %d\n",frame);return 3;}
  bg=bg*(1.f/count);float base=bg.green();
  for(int i=0;i<n;i++){
   auto c=image[i];
   float a=sat((base-c.green()-9)/(base-14));
   coarse[i]=a;
  }
  for(int y=0;y<h;y++)for(int x=0;x<w;x++){
   int i=y*w+x;auto c=image[i];
   float a=coarse[i];
   bool border=(a>.005f && a<.999f);
   if(!border && x>=2 && x<w-2 && y>=2 && y<h-2){
    for(int k:{-2,2,-2*w,2*w}) if(abs(coarse[i+k]-a)>.13f){border=true;break;}
   }
   RGB f=c;
#include "edge.inc"
   if(f.g>max(f.r,f.b)+2)f.g=.60f*f.r+.40f*f.b;
   if(a<.014f){a=0;f={0,0,0};}
   float m=premul?a:1.f;
   out[4*i]=asByte(clamp(f.b,0.f,255.f)*m);
   out[4*i+1]=asByte(clamp(f.g,0.f,255.f)*m);
   out[4*i+2]=asByte(clamp(f.r,0.f,255.f)*m);
   out[4*i+3]=asByte(a*255);
  }
  if(fwrite(out.data(),1,out.size(),stdout)!=out.size())return 4;
  frame++;
 }
 fprintf(stderr,"keyed %d frames\n",frame);
 return frame?0:5;
}
