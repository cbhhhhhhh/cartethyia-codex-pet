// Match broad colours to the approved H3 take while retaining SeedVR2's
// fine ink and silhouette. Both inputs are premultiplied. A normalized box
// mean excludes green-screen pixels and never mixes neighbouring frames.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <vector>
using namespace std;
constexpr int W=2048,R=9;
using S=array<float,4>;
using B=array<unsigned char,4>;
float sat(float a){return clamp(a,0.f,1.f);}
int main(int argc,char**argv){
 if(argc!=2)return 2;
 FILE *ref=fopen(argv[1],"rb");if(!ref)return 3;
 vector<B>a(W*W),b(W*W);
 vector<S> sums((W+1)*(W+1));
 while(fread(a.data(),4,a.size(),stdin)==a.size()){
  if(fread(b.data(),4,b.size(),ref)!=b.size())return 4;
  // Keep per-row prefix sums and a sliding vertical window.
  for(int y=0;y<W;y++){
   S row{};
   for(int x=0;x<W;x++){
    const auto p=a[y*W+x],q=b[y*W+x];
    const float w=sat((min(p[3],q[3])-114)/135.f);
    for(int c=0;c<3;c++)row[c]+=w*(q[c]*255.f/max(1,int(q[3]))-p[c]*255.f/max(1,int(p[3])));
    row[3]+=w;
    auto &v=sums[(y+1)*(W+1)+x+1];
    v=row;
   }
  }
  vector<S> vertical(W+1);
  for(int y=0;y<W;y++){
   auto add=[&](int line,float sign){
    if(line<0 || line>=W)return;
    for(int x=0;x<=W;x++)for(int c=0;c<4;c++)vertical[x][c]+=sign*sums[(line+1)*(W+1)+x][c];
   };
   if(y==0)for(int j=0;j<R;j++)add(j,1);
   add(y+R,1);add(y-R-1,-1);
   for(int x=0;x<W;x++){
    auto &p=a[y*W+x];const auto q=b[y*W+x];
    if(!p[3])continue;
    S d{};
    for(int c=0;c<4;c++)d[c]=vertical[min(W,x+R+1)][c]-vertical[max(0,x-R)][c];
    const float cover=p[3]/255.f,both=sat((min(p[3],q[3])-150)/95.f);
    float delta[3];
    for(int c=0;c<3;c++)delta[c]=q[c]*255.f/max(1,int(q[3]))-p[c]/cover;
    float dy=.0722f*delta[0]+.7152f*delta[1]+.2126f*delta[2];
    float low[3];
    for(int c=0;c<3;c++)low[c]=clamp(d[c]/max(12.f,d[3]),-46.f,46.f);
    float ly=.0722f*low[0]+.7152f*low[1]+.2126f*low[2];
    for(int c=0;c<3;c++){
      float correction=.65f*ly+.83f*(low[c]-ly)+both*(.16f*(dy-ly)+.57f*clamp((delta[c]-dy)-(low[c]-ly),-65.f,65.f));
      p[c]=lround(clamp(p[c]+correction*cover,0.f,float(p[3])));
    }
   }
  }
  if(fwrite(a.data(),4,a.size(),stdout)!=a.size())return 5;
 }
 return fgetc(ref)==EOF?0:6;
}
