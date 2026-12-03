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
  const m={pairs:titles.length*titles.length,handoffs:0,maxPositionStep:0,maxRotationStep:0,maximumPositionExample:[],maximumRotationExample:[]};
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
          assert.ok(B && Math.max(Math.hypot(B.x-A.x,B.y-A.y),Math.abs(PetMotion.delta(B.a,A.a)),Math.abs(A.show-B.show))<1e-5,id+" "+outgoing+" → "+incoming);
        }
        // Validate the visible path between the endpoints as well as the junction itself.
        const ticks=Math.ceil(actor.state.bridge*60)+1;
        for(let i=1;i<=ticks;i++){
          const next=actor.layersAt(time+i/60),named=new Map(layers.map(x=>[x.key,x]));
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
  report.roles[id]=m;report.orderedTitlePairs+=m.pairs;report.timedInterruptions+=m.handoffs;
  console.log(id,m.pairs,m.handoffs,m.maxPositionStep,m.maxRotationStep);
}
if(process.argv[2])fs.writeFileSync(process.argv[2],JSON.stringify(report,null,2)+"\n");
for(const [id,m] of Object.entries(report.roles)){
  assert.ok(m.maxPositionStep<20 && m.maxRotationStep<27,id+" abrupt handoff: "+JSON.stringify(m));
}
