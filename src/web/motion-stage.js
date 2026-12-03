"use strict";
// The stage uses the same joint solver and painted textures as the macOS compositor.
class StageMotion {
  constructor(element,role,images){
    this.element=element;this.role=role;this.images=images;this.actor=new PetMotion.Motion(role);
    this.canvas=document.createElement("canvas");this.canvas.setAttribute("aria-hidden","true");
    Object.assign(this.canvas.style,{display:"block",width:"100%",height:"100%",pointerEvents:"none"});
    element.replaceChildren(this.canvas);element.style.backgroundImage="none";
    this.handle=0;this.key="";this.stamp=0;this.disposed=false;
  }
  static async load(element,api){
    const res=await api("motion/rig.json",undefined,true);if(!res.ok)return null;
    const role=await res.json();if(role.version!==1)return null;
    const images={};
    try{
      await Promise.all((role.armCels?["body","eyes","props","arm0","arm1"]:["body","eyes","props"]).map(async id=>{
        const response=await api("motion/"+id+".webp");if(!response.ok)throw Error("角色绘制素材不完整");
        images[id]=await createImageBitmap(await response.blob());
      }));
      return new StageMotion(element,role,images);
    }catch(e){Object.values(images).forEach(image=>image.close());throw e;}
  }
  select(action,starts,loop,gaze){
    const key=action?.startsWith("clip:")?action.slice(5):"@"+(action||"idle");
    if((this.key===key&&starts===this.stamp)||!this.role.actions[key])return;
    const now=performance.now()/1000;
    this.key=key;this.stamp=starts;
    const start=starts?now-Math.max(0,(Date.now()-starts)/1000):now;
    this.actor.cue(key,["idle","running-right","running-left","waving","jumping","failed","waiting","running","review"].includes((action||"idle"))||Boolean(loop),start,Number.isInteger(gaze)&&gaze>=0&&gaze<16?gaze:null);
    this.paint();
  }
  paint(){
    cancelAnimationFrame(this.handle);
    if(this.disposed||document.hidden||!this.actor.state)return;
    const canvas=this.canvas,scale=Math.min(3,window.devicePixelRatio||1);
    const w=Math.max(1,Math.round(canvas.clientWidth*scale)),h=Math.max(1,Math.round(canvas.clientHeight*scale));
    if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}
    const context=canvas.getContext("2d");context.setTransform(w/288,0,0,h/312,0,0);
    context.clearRect(0,0,288,312);context.imageSmoothingQuality="high";
    const time=performance.now()/1000;
    const reduced=matchMedia("(prefers-reduced-motion: reduce)").matches;
    const at=reduced?this.actor.state.start+this.role.actions[this.key].seconds*.46:time;
    for(const v of this.actor.layersAt(at)){
      if(v.show<=.001)continue;
      const part=this.role.parts[v.tex];let atlas,rect,pivot;
      if(part){
        pivot=part.pivot;
        if(v.tex==="head"){atlas=this.images.eyes;const cw=atlas.width/this.role.headCells;rect=[cw*v.cel,0,cw,atlas.height]}
        else if(this.role.armCels && (v.tex==="arm0" || v.tex==="arm1")){
          atlas=this.images[v.tex];
          const cols=this.role.armCels.columns, [, ,cw,ch]=part.rect;
          rect=[(v.cel%cols)*cw,Math.floor(v.cel/cols)*ch,cw,ch];
        }else{atlas=this.images.body;rect=part.rect;}
      }else{atlas=this.images.props;rect=this.role.objects[v.tex];pivot=[.5,.5];}
      context.save();context.translate(v.x,v.y);context.rotate(v.a*Math.PI/180);
      context.translate(-pivot[0]*v.w,-pivot[1]*v.h);
      if(v.show<.999){context.beginPath();context.rect(0,(1-v.show)*v.h,v.w,v.h*v.show);context.clip();}
      context.drawImage(atlas,...rect,0,0,v.w,v.h);context.restore();
    }
    if(!reduced)this.handle=requestAnimationFrame(()=>this.paint());
  }
  dispose(){
    this.disposed=true;cancelAnimationFrame(this.handle);this.canvas.remove();
    Object.values(this.images).forEach(image=>image.close());
  }
}
globalThis.PetStageMotion=StageMotion;

