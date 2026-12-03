// Source is AVFoundation-decoded premultiplied BGRA.
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <vector>
int main(int argc,char**argv){
 if(argc!=3)return 2;
 int w=atoi(argv[1]),v=strtol(argv[2],nullptr,16),bg[3]={v&255,(v>>8)&255,(v>>16)&255};
 std::vector<unsigned char> p(w*w*4);
 while(fread(p.data(),1,p.size(),stdin)==p.size()){
   for(size_t i=0;i<p.size();i+=4){
     int a=p[i+3];
     for(int k=0;k<3;k++)p[i+k]=std::min<int>(p[i+k],a)+(bg[k]*(255-a)+127)/255;
     p[i+3]=255;
   }
   if(fwrite(p.data(),1,p.size(),stdout)!=p.size())return 3;
 }
}
