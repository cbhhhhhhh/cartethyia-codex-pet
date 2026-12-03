import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import {createRequire} from "node:module";
import {fileURLToPath} from "node:url";

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),".."),require=createRequire(import.meta.url);
const paintedArm=require("./motion-arm-probe.cjs");
require(path.join(root,"src/web/phrases.js"));
require(path.join(root,"src/web/motion.js"));
const roles=["cartethyia","lily","phrolova","phoebe","denia","shorekeeper","sigrika"],rad=Math.PI/180;
const report={hz:60,canvas:[288,312],roles:{},namedActions:0,totalDefinitions:0,samples:0};
const error=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
function tip(layer,angle,length){return [layer.x-Math.sin(angle*rad)*length,layer.y+Math.cos(angle*rad)*length];}
function solePoints(foot,leg,paintAngle){
 const a=(foot.a-paintAngle)*rad,co=Math.cos(a),si=Math.sin(a);
 return leg.sole.map(([x,y])=>[foot.x+x*co-y*si,foot.y+x*si+y*co]);
}

for(const [i,role] of roles.entries()){
 const folder=path.join(root,i<2?"art/pets":"characters/packs",role);
 const rig=JSON.parse(fs.readFileSync(path.join(folder,"motion/rig.json")));
 assert.ok(rig.armCels?.count===197 && ["hand0","hand1","sleeve0","sleeve1","upper0","upper1","forearm0","forearm1"].every(k=>!rig.parts[k]),role+" separate floating hand texture");
 const stats={samples:0,definitions:0,maxRelativeWristDegrees:0,maxElbowFlexionDegrees:0,minShoeClearanceX:Infinity,
   maxToeYawDegrees:0,maxIdleKneeAnkleOffset:0,
   maxPaintedGraspError:0,maxArmLayersPerSide:1,maxJointGap:0,maxFloorPenetration:0,maxPlantedDrift:0,maxLaceHandDistance:0,maxKickContactError:0,lacingSamples:0,kickContacts:0};
 for(const [title,score] of Object.entries(rig.actions)){
  stats.definitions++;if(!title.startsWith("@"))report.namedActions++;
  const n=Math.ceil(score.seconds*60),feet=PetPhrases[score.gesture].feet;
  let previousFeet=[null,null];
  for(let f=0;f<=n;f++){
   const time=f*score.seconds/n,pose=PetMotion.pose(rig,title,time);
   const layers=Object.fromEntries(PetMotion.geometry(rig,pose).map(l=>[l.key,l]));
   const soles=[],palms=[],contact=[];
   for(const side of [0,1]){
    const arm=layers["arm"+side],n=9+side*3,actual=paintedArm(rig,arm);
    const thigh=layers["thigh"+side],shin=layers["shin"+side],shoe=layers["foot"+side];
    const angle=l=>l.a-rig.parts[l.key].artAngle;
    const wrist=Math.abs(pose.j[11+3*side]-pose.j[10+3*side]),elbow=Math.abs(pose.j[n+1]-pose.j[n]);
    assert.ok(!layers["hand"+side],title+" duplicate hand layer");
    const extent=side?1:-1,localShoulder=pose.j[n];
    const elbowChestX=extent*rig.span-Math.sin(localShoulder*rad)*rig.upper;
    assert.ok(extent*elbowChestX>=1.999,title+" elbow crossed to the opposite shoulder");
    stats.maxRelativeWristDegrees=Math.max(stats.maxRelativeWristDegrees,wrist);
    stats.maxElbowFlexionDegrees=Math.max(stats.maxElbowFlexionDegrees,elbow);
    assert.ok(Math.abs(pose.j[11+3*side]-pose.j[10+3*side])<.00001 && elbow<=146.001,title+" rotated palm or backwards elbow");
    const b=layers.body.a*rad,root=[144+pose.j[0],rig.hip+pose.j[1]];
    const lane=extent*rig.span,level=rig.neck-rig.hip+9;
    const shoulder={x:root[0]+lane*Math.cos(b)-level*Math.sin(b),y:root[1]+lane*Math.sin(b)+level*Math.cos(b)};
    const e=tip(shoulder,layers.body.a+pose.j[n],rig.upper);
    const grasp=tip({x:e[0],y:e[1]},layers.body.a+pose.j[n+1],rig.lower+8);
    const observed=[actual.grasp.x,actual.grasp.y],miss=error(grasp,observed);
    stats.maxPaintedGraspError=Math.max(stats.maxPaintedGraspError,miss);
    assert.ok(miss<.62 && Math.abs(actual.flex-(pose.j[n+1]-pose.j[n]))<=.75001,title+" detached painted grasp "+miss);
    const joins=[error([actual.shoulder.x,actual.shoulder.y],[shoulder.x,shoulder.y]),
      error([thigh.x,thigh.y],[shin.x,shin.y]),
      error(tip(shin,angle(shin),rig.legs[side].shin),[shoe.x,shoe.y])];
    stats.maxJointGap=Math.max(stats.maxJointGap,...joins);
    assert.ok(Math.max(...joins)<.001,title+" detached painted joint");
    const yaw=Math.abs(angle(shoe));
    stats.maxToeYawDegrees=Math.max(stats.maxToeYawDegrees,yaw);
    assert.ok(yaw<.00001,title+" shoe turned outward");
    if(title==="@idle"){
      stats.maxIdleKneeAnkleOffset=Math.max(stats.maxIdleKneeAnkleOffset,Math.abs(shin.x-shoe.x));
      assert.ok(Math.abs(shin.x-shoe.x)<.02,title+" splayed standing knee");
    }
    const outline=solePoints(shoe,rig.legs[side],rig.parts[shoe.key].artAngle),bottom=Math.max(...outline.map(p=>p[1]));
    soles.push(outline);palms.push(observed);contact.push(Math.abs(bottom-294)<.0001);
    stats.maxFloorPenetration=Math.max(stats.maxFloorPenetration,bottom-294);
    assert.ok(bottom<=294.001,title+" shoe below ground");
    if(contact[side] && previousFeet[side]){
     const drift=error([shoe.x,shoe.y],previousFeet[side]);
     stats.maxPlantedDrift=Math.max(stats.maxPlantedDrift,drift);assert.ok(drift<.002,title+" sliding support foot");
    }
    previousFeet[side]=contact[side]?[shoe.x,shoe.y]:null;
   }
   const separation=Math.min(...soles[1].map(p=>p[0]))-Math.max(...soles[0].map(p=>p[0]));
   stats.minShoeClearanceX=Math.min(stats.minShoeClearanceX,separation);
   assert.ok(separation>2 && layers.shin1.x>layers.shin0.x,title+" crossed shoes or knees");
   if(feet!=="hop" && feet!=="hover")assert.ok(contact.some(Boolean),title+" unsupported ground action");
   if(score.gesture==="lace" && f/n>=.30 && f/n<=.70){
    const cord=layers["p0.cord"],reach=Math.max(...palms.map(p=>error(p,[cord.x,cord.y])));
    stats.lacingSamples++;stats.maxLaceHandDistance=Math.max(stats.maxLaceHandDistance,reach);
    const ends=palms.map((p,side)=>error(p,[cord.x+(side?5:-5)*Math.cos(layers.body.a*rad),cord.y+(side?5:-5)*Math.sin(layers.body.a*rad)]));
    assert.ok(reach<7.5 && Math.max(...ends)<3 && !contact[1] && contact[0],title+" laces out of reach");
   }
   if(score.gesture==="kick" && layers["p0.shuttle"]?.show>.95){
    const obj=layers["p0.shuttle"],ankle=layers.foot0;
    if(obj.y+obj.h/2>=ankle.y+1.8){
     const miss=error([obj.x,obj.y+obj.h/2],[ankle.x,ankle.y+2]);
     stats.kickContacts++;stats.maxKickContactError=Math.max(stats.maxKickContactError,miss);
     assert.ok(miss<1 && contact[1],title+" shuttle missed kicking foot");
    }
   }
   stats.samples++;
  }
 }
 if(role==="cartethyia")assert.ok(stats.lacingSamples>50 && stats.kickContacts>10);
 for(const k of Object.keys(stats))stats[k]=+stats[k].toFixed(4);
 report.roles[role]=stats;report.samples+=stats.samples;report.totalDefinitions+=stats.definitions;
}
assert.equal(report.namedActions,698);assert.equal(report.totalDefinitions,1034);
if(process.argv[2])fs.writeFileSync(process.argv[2],JSON.stringify(report,null,2)+"\n");
console.log(JSON.stringify(report));
