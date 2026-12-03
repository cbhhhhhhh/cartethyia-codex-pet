// Check every directed title pair through the shipped solver. No display clock or network needed.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import {createRequire} from "node:module";
import {fileURLToPath} from "node:url";
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),".."),require=createRequire(import.meta.url);
require(path.join(root,"src/web/phrases.js"));require(path.join(root,"src/web/motion.js"));
const roles=["cartethyia","lily","phrolova","phoebe","denia","shorekeeper","sigrika"];
const report={hz:60,phases:[.15,.50,.82],roles:{},orderedTitlePairs:0,timedInterruptions:0};
for(const [index,id] of roles.entries()){
  const base=path.join(root,index<2?"art/pets":"characters/packs",id),rig=JSON.parse(fs.readFileSync(path.join(base,"motion/rig.json")));
  const titles=Object.keys(rig.actions).filter(k=>!k.startsWith("@")),actor=new PetMotion.Motion(rig);
 const m={pairs:titles.length*titles.length,handoffs:0,maxPositionStep:0,maxRotationStep:0,maximumPositionExample:[],maximumRotationExample:[],
          anatomicalSamples:0,maxRelativeWrist:0,maxElbowFlexion:0,minimumKneeSpacing:Infinity};
  for(const outgoing of titles){
    actor.state=null;actor.cue("@idle",true,0);actor.cue(outgoing,false,1);
    const source=actor.state;
    for(const phase of report.phases){
      const time=1+rig.actions[outgoing].seconds*phase;actor.state=source;
      const visible=actor.layersAt(time),seen=new Map(visible.filter(l=>l.show>.001).map(l=>[l.key,l]));
      for(const incoming of titles){
        actor.state=source;actor.cue(incoming,false,time);
        let layers=actor.layersAt(time),vs=layers.filter(l=>l.show>.001);
        assert.equal(vs.length,seen.size);
        for(const A of vs){
          const B=seen.get(A.key);
          assert.ok(B && A.cel===B.cel && Math.max(Math.hypot(B.x-A.x,B.y-A.y),Math.abs(PetMotion.delta(B.a,A.a)),Math.abs(A.show-B.show))<1e-5,id+" "+outgoing+" → "+incoming);
        }
        // Validate the visible path between the endpoints as well as the junction itself.
        const ticks=Math.ceil(actor.state.bridge*60)+1;
        for(let i=1;i<=ticks;i++){
          const pose=actor.poseAt(time+i/60),next=PetMotion.geometry(rig,pose),named=new Map(layers.map(x=>[x.key,x]));
          const j=pose.j,wrist=Math.max(Math.abs(j[11]-j[10]),Math.abs(j[14]-j[13]));
          const elbow=Math.max(Math.abs(j[10]-j[9]),Math.abs(j[13]-j[12]));
          const left=next.find(v=>v.key==="shin0"),right=next.find(v=>v.key==="shin1");
          const spacing=right.x-left.x;
          if(wrist>.00001 || elbow>146.0001 || spacing<=2 || (!pose.canFly && Math.min(j[20],j[23])>.0001))
            throw Error("Anatomical handoff: "+[id,outgoing,incoming,phase,i,wrist,elbow,spacing]);
          m.anatomicalSamples++;m.maxRelativeWrist=Math.max(m.maxRelativeWrist,wrist);
          m.maxElbowFlexion=Math.max(m.maxElbowFlexion,elbow);m.minimumKneeSpacing=Math.min(m.minimumKneeSpacing,spacing);
          for(const A of next){
            const B=named.get(A.key);if(!B || Math.min(A.show,B.show)<.2)continue;
            const movement=Math.hypot(A.x-B.x,A.y-B.y),angle=Math.abs(PetMotion.delta(A.a,B.a));
            if(movement>m.maxPositionStep){m.maxPositionStep=movement;m.maximumPositionExample=[outgoing,incoming,phase,i,A.key];}
            if(angle>m.maxRotationStep){m.maxRotationStep=angle;m.maximumRotationExample=[outgoing,incoming,phase,i,A.key];}
          }
          layers=next;
        }
        m.handoffs++;
      }
    }
  }
  m.maxPositionStep=+m.maxPositionStep.toFixed(3);m.maxRotationStep=+m.maxRotationStep.toFixed(3);
  for(const field of ["maxRelativeWrist","maxElbowFlexion","minimumKneeSpacing"])m[field]=+m[field].toFixed(4);
  report.roles[id]=m;report.orderedTitlePairs+=m.pairs;report.timedInterruptions+=m.handoffs;
  console.log(id,m.pairs,m.handoffs,m.maxPositionStep,m.maxRotationStep);
}
if(process.argv[2])fs.writeFileSync(process.argv[2],JSON.stringify(report,null,2)+"\n");
for(const [id,m] of Object.entries(report.roles)){
  assert.ok(m.maxPositionStep<20 && m.maxRotationStep<27,id+" abrupt handoff: "+JSON.stringify(m));
}
