"use strict";
// Fetch with the existing Authorization header. Video elements receive only
// short-lived blob URLs. Colour and coverage always come from the same frame.
class PetStageFilm {
  constructor(pet, api, clips, atlas) {
    Object.assign(this,{pet,api,clips,atlas});
    this.cache=new Map();
    const canvas=this.canvas=document.createElement("canvas");
    canvas.width=canvas.height=640;
    canvas.style.cssText="position:absolute;left:50%;bottom:0;height:auto;width:100%;pointer-events:none;transform:translateX(-50%)";
    pet.style.position="relative";
    const look=this.look=document.createElement("span");
    // Same neutral registration as FilmPlayer.gazeRect, in a 192:208 stage.
    look.style.cssText="position:absolute;left:5.79%;bottom:6.01%;width:88.42%;height:88.42%;pointer-events:none;background-size:800% 1100%;background-repeat:no-repeat";
    look.hidden=true;
    pet.append(canvas,look);
    this.draw=this.renderer(canvas);
    this.visibility=()=>{if(document.hidden)this.stop();else if(this.state)this.select(this.state);};
    document.addEventListener("visibilitychange",this.visibility);
  }
  renderer(canvas) {
    const gl=canvas.getContext("webgl",{alpha:true,premultipliedAlpha:true,antialias:false,
                                        preserveDrawingBuffer:true,depth:false,stencil:false});
    if (!gl) {
      // Software fallback also unpremultiplies before writing ImageData.
      const ctx=canvas.getContext("2d"),tmp=document.createElement("canvas");
      tmp.width=640;tmp.height=1280;
      const src=tmp.getContext("2d",{willReadFrequently:true});
      return video=>{
        src.drawImage(video,0,0);
        const rgb=src.getImageData(0,0,640,640),p=rgb.data,a=src.getImageData(0,640,640,640).data;
        for(let i=0;i<p.length;i+=4) {
          const alpha=a[i+1],s=alpha?255/alpha:0;
          p[i]*=s;p[i+1]*=s;p[i+2]*=s;p[i+3]=alpha;
        }
        ctx.putImageData(rgb,0,0);
      };
    }
    const program=gl.createProgram();
    for(const [type,code] of [
      [gl.VERTEX_SHADER,"attribute vec2 p;varying vec2 t;void main(){gl_Position=vec4(p,0.,1.);t=vec2(.5+.5*p.x,.25-.25*p.y);}"],
      [gl.FRAGMENT_SHADER,"precision highp float;varying vec2 t;uniform sampler2D frame;void main(){float a=texture2D(frame,t+vec2(0.,.5)).g;gl_FragColor=vec4(min(texture2D(frame,t).rgb,vec3(a)),a);}"]
    ]) {
      const shader=gl.createShader(type);gl.shaderSource(shader,code);gl.compileShader(shader);
      gl.attachShader(program,shader);gl.deleteShader(shader);
    }
    gl.linkProgram(program);
    if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error("透明视频着色器初始化失败");
    gl.useProgram(program);
    const p=gl.getAttribLocation(program,"p");
    gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);
    gl.enableVertexAttribArray(p);gl.vertexAttribPointer(p,2,gl.FLOAT,false,0,0);
    gl.bindTexture(gl.TEXTURE_2D,gl.createTexture());
    for(const k of [gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])gl.texParameteri(gl.TEXTURE_2D,k,gl.CLAMP_TO_EDGE);
    for(const k of [gl.TEXTURE_MIN_FILTER,gl.TEXTURE_MAG_FILTER])gl.texParameteri(gl.TEXTURE_2D,k,gl.LINEAR);
    return video=>{
      gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,video);
      gl.drawArrays(gl.TRIANGLES,0,3);
    };
  }
  drop(key) {
    const e=this.cache.get(key);
    if(!e)return;
    this.cache.delete(key);
    if(e.url)URL.revokeObjectURL(e.url);
    e.video.pause();e.video.removeAttribute("src");e.video.load();
  }
  load(key) {
    if(this.cache.has(key))return this.cache.get(key).ready;
    const video=document.createElement("video"),e={video};
    video.muted=true;video.playsInline=true;video.preload="auto";
    this.cache.set(key,e);
    e.ready=(async()=>{
      const response=await this.api("film/"+encodeURIComponent(key));
      if(!response.ok)throw Error("无法读取动画");
      const blob=await response.blob();
      if(this.cache.get(key)!==e)return null;
      return new Promise((resolve,reject)=>{
        video.onloadeddata=()=>resolve(video);
        video.onerror=()=>reject(Error("无法解码动画"));
        video.src=e.url=URL.createObjectURL(blob);
      });
    })().catch(error=>{if(this.cache.get(key)===e)this.drop(key);console.warn(error.message);return null;});
    return e.ready;
  }
  stop() {
    if(this.video){
      this.video.pause();
      if(this.cb!=null)this.video.cancelVideoFrameCallback?.(this.cb);
    }
    cancelAnimationFrame(this.raf);this.video=null;this.cb=null;
  }
  async select(state) {
    this.state=state;
    if(document.hidden || this.disposed)return;
    const key=state.filmAction, gaze=state.gazeIndex;
    if(gaze>=0 && gaze<16) {
      this.stop();this.canvas.hidden=true;
      this.pet.style.backgroundImage="none";
      this.look.hidden=false;
      this.look.style.backgroundImage="url("+this.atlas+")";
      this.look.style.backgroundPosition=(gaze%8/7*100)+"% "+((9+Math.floor(gaze/8))*10)+"%";
      return;
    }
    if(!this.clips[key]?.film)return;
    for(const k of this.cache.keys())if(k!==key && k!==state.filmNext)this.drop(k);
    if(this.clips[state.filmNext]?.film)this.load(state.filmNext);
    const v=await this.load(key);
    if(!v || this.disposed || this.state!==state || document.hidden)return;
    const rate=Math.max(.5,Math.min(2,state.filmRate||1));
    const t=state.filmRate===0 ? 0 : Math.max(0,Math.min(v.duration-1/24,(Date.now()-state.clipStart)*rate/1000));
    v.playbackRate=rate;
    if(Math.abs(v.currentTime-t)>.105)v.currentTime=t;
    const render=()=>{
      if(this.video!==v)return;
      if(v.readyState>=2 && !v.seeking) {
        this.draw(v);
        this.look.hidden=true;this.canvas.hidden=false;
        this.canvas.style.transform="translateX(-50%) scaleX("+(this.state.filmFlip?-1:1)+")";
        this.pet.style.backgroundImage="none";
      }
      if(v.requestVideoFrameCallback)this.cb=v.requestVideoFrameCallback(render);
      else this.raf=requestAnimationFrame(render);
    };
    if(this.video!==v){this.stop();this.video=v;render();}
    if(state.filmRate===0){v.pause();return;}
    if(v.paused && t<v.duration-1/24)await v.play().catch(()=>{});
  }
  dispose() {
    this.disposed=true;this.stop();
    document.removeEventListener("visibilitychange",this.visibility);
    for(const k of this.cache.keys())this.drop(k);
    this.canvas.getContext("webgl")?.getExtension("WEBGL_lose_context")?.loseContext();
    this.canvas.remove();this.look.remove();
  }
}
