// Decode one local, stacked H.264 track with the Windows Media Foundation
// software reader. stdout contains display-sized, top-down premultiplied BGRA.
// No Apple codecs, third-party codec binaries, network access or GPU required.
using System;
using System.IO;
using System.Runtime.InteropServices;

internal static unsafe class FilmDecode {
    [DllImport("mfplat.dll")] static extern int MFStartup(int version, int flags);
    [DllImport("mfplat.dll")] static extern int MFShutdown();
    [DllImport("mfplat.dll")] static extern int MFCreateMediaType(out IntPtr media);
    [DllImport("mfreadwrite.dll", CharSet=CharSet.Unicode, ExactSpelling=true)]
    static extern int MFCreateSourceReaderFromURL(string path, IntPtr attributes, out IntPtr reader);
    delegate int GuidSetter(IntPtr self, ref Guid key, ref Guid val);
    delegate int UInt64Getter(IntPtr self, ref Guid key, out long val);
    delegate int UInt32Getter(IntPtr self, ref Guid key, out int val);
    delegate int SetType(IntPtr self, int stream, IntPtr reserved, IntPtr media);
    delegate int GetTypeFn(IntPtr self, int stream, out IntPtr media);
    delegate int ReadFn(IntPtr self,int stream,int control,out int actual,out int flags,out long time,out IntPtr sample);
    delegate int BufferFn(IntPtr self,out IntPtr buffer);
    delegate int LockFn(IntPtr self,out IntPtr data,out int max,out int len);
    delegate int UnlockFn(IntPtr self);
    static T Call<T>(IntPtr obj,int slot) where T:class {
        return (T)(object)Marshal.GetDelegateForFunctionPointer(Marshal.ReadIntPtr(Marshal.ReadIntPtr(obj),slot*IntPtr.Size),typeof(T));
    }
    static void Check(int hr) {if(hr<0)Marshal.ThrowExceptionForHR(hr);}
    static void Release(ref IntPtr obj) {if(obj!=IntPtr.Zero){Marshal.Release(obj);obj=IntPtr.Zero;}}
    static int Clamp(int v,int max){return v<0?0:v>max?max:v;}
    struct Axis {internal int a,b,f;}
    static Axis[] Grid(int source,int dest){
        Axis[] r=new Axis[dest];for(int i=0;i<dest;i++){double p=Math.Max(0,Math.Min(source-1,(i+.5)*source/dest-.5));
            r[i].a=(int)p;r[i].b=Math.Min(source-1,(int)p+1);r[i].f=(int)((p-(int)p)*256);}
        return r;
    }
    static int Bilinear(byte* p,int stride,Axis x,Axis y,int step){
        byte* a=p+y.a*stride,b=p+y.b*stride;int i=x.a*step,j=x.b*step;
        int t=a[i]*(256-x.f)+a[j]*x.f,u=b[i]*(256-x.f)+b[j]*x.f;
        return (t*(256-y.f)+u*y.f+32768)>>16;
    }
    static void Convert(byte* p,int pitch,int height,int output,Axis[] ygrid,Axis[] uvgrid,byte[] dest){
        byte* alpha=p+pitch*height,uv=p+pitch*height*(sampleClip?1:2);
        fixed(byte* dst=dest){
            byte* q=dst;
            for(int row=0;row<output;row++){
                Axis y=ygrid[row],cy=uvgrid[row];
                for(int col=0;col<output;col++,q+=4){
                    Axis x=ygrid[col]; int a=sampleClip?255:Clamp((298*(Bilinear(alpha,pitch,x,y,1)-16)+128)>>8,255);
                    if(a==0){*(uint*)q=0;continue;}
                    int lum=298*(Bilinear(p,pitch,x,y,1)-16),u=Bilinear(uv,pitch,uvgrid[col],cy,2)-128,v=Bilinear(uv+1,pitch,uvgrid[col],cy,2)-128;
                    // BT.709 studio range. RGB in the file is already premultiplied.
                    q[0]=(byte)Clamp((lum+541*u+128)>>8,a);q[1]=(byte)Clamp((lum-55*u-136*v+128)>>8,a);
                    q[2]=(byte)Clamp((lum+459*v+128)>>8,a);q[3]=(byte)a;
                }
            }
        }
    }
    static bool sampleClip;
    [MTAThread] static int Main(string[] args){
        IntPtr reader=IntPtr.Zero, media=IntPtr.Zero,current=IntPtr.Zero;bool started=false;
        try{
            if(args.Length<2||args.Length>3)throw new InvalidDataException("Expected local track and pixel size");
            int size=int.Parse(args[1]), limit=args.Length==3?int.Parse(args[2]):int.MaxValue;
            if(size<8||size>2048||limit<1||!Path.IsPathRooted(args[0])||!File.Exists(args[0]))throw new InvalidDataException("Invalid local input");
            Check(MFStartup(0x20070,0));started=true;Check(MFCreateSourceReaderFromURL(args[0],IntPtr.Zero,out reader));
            Check(MFCreateMediaType(out media));
            Guid major=new Guid("48eba18e-f8c9-4687-bf11-0a74c9f96a8f"),video=new Guid("73646976-0000-0010-8000-00aa00389b71"),
                sub=new Guid("f7e34c9a-42e8-4714-b74b-cb29d72c35e5"),nv12=new Guid("3231564e-0000-0010-8000-00aa00389b71"),
                dimensions=new Guid("1652c33d-d6b2-4012-b834-72030849a37d"),strideKey=new Guid("644b4e48-1e02-4516-b0eb-c01ca9d49ac6");
            var set=Call<GuidSetter>(media,24);Check(set(media,ref major,ref video));Check(set(media,ref sub,ref nv12));
            const int stream=-4;Check(Call<SetType>(reader,7)(reader,stream,IntPtr.Zero,media));
            Check(Call<GetTypeFn>(reader,6)(reader,stream,out current));long dims;Check(Call<UInt64Getter>(current,8)(current,ref dimensions,out dims));
            int w=(int)(dims>>32),h=(int)(dims&0xffffffff),pitch;
            sampleClip=w==416&&h==416;
            if(!sampleClip&&((w!=640&&w!=2048)||h!=2*w))throw new InvalidDataException("Unexpected stacked dimensions");
            if(Call<UInt32Getter>(current,7)(current,ref strideKey,out pitch)<0)pitch=w;
            if(pitch<w||pitch>w+4096)throw new InvalidDataException("Invalid NV12 stride");
            Axis[] g=Grid(w,size),c=Grid(w/2,size);byte[] frame=new byte[size*size*4];
            var read=Call<ReadFn>(reader,9);long first=-1;int frames=0;
            using(Stream output=Console.OpenStandardOutput()){
                while(frames<limit){
                    int actual,flags;long pts;IntPtr sample=IntPtr.Zero,buffer=IntPtr.Zero;
                    Check(read(reader,stream,0,out actual,out flags,out pts,out sample));
                    try{
                        if((flags&1)!=0)throw new InvalidDataException("Media reader error");
                        if(sample!=IntPtr.Zero){
                            if(first<0)first=pts;
                            if(Math.Abs((pts-first)-frames*(10000000.0/(sampleClip?43:24)))>11000)throw new InvalidDataException("Unexpected media timing");
                            Check(Call<BufferFn>(sample,41)(sample,out buffer));IntPtr data;int max,len;
                            Check(Call<LockFn>(buffer,3)(buffer,out data,out max,out len));
                            try{if(len<pitch*h*3/2)throw new InvalidDataException("Truncated NV12 buffer");
                                Convert((byte*)data,pitch,w,size,g,c,frame);
                            }finally{Check(Call<UnlockFn>(buffer,4)(buffer));}
                            output.Write(frame,0,frame.Length);frames++;
                        }
                        if((flags&2)!=0)break;
                    }finally{Release(ref buffer);Release(ref sample);}
                }
            }
            if(frames==0)throw new InvalidDataException("No video frames");
            return 0;
        }catch(Exception e){Console.Error.WriteLine(e.GetType().Name+" 0x"+e.HResult.ToString("x8")+" "+e.Message);return 2;}
        finally{Release(ref current);Release(ref media);Release(ref reader);if(started)MFShutdown();}
    }
}
