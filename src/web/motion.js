/* Deterministic animation in a 288 x 312, y-down plane. The native compositor, web stage
 * and Windows port share this file. A sampled pose contains joints, not painted frames. */
(function(root){
"use strict";
const DEG=Math.PI/180,PI=Math.PI,TAU=2*PI;
const clamp=(x,a=0,b=1)=>Math.max(a,Math.min(b,x)), mix=(a,b,u)=>a+(b-a)*u;
const smooth=x=>{x=clamp(x);return x*x*x*(10+x*(-15+6*x));};
const ramp=(t,a,b)=>smooth((t-a)/(b-a)),gate=(t,a,b,c,d)=>ramp(t,a,b)*(1-ramp(t,c,d));
const vec=(x,y)=>[x,y],add=(a,b)=>[a[0]+b[0],a[1]+b[1]],sub=(a,b)=>[a[0]-b[0],a[1]-b[1]],mul=(p,k)=>[p[0]*k,p[1]*k];
const lerp=(a,b,u)=>[mix(a[0],b[0],u),mix(a[1],b[1],u)];
function rot(p,a){const c=Math.cos(a*DEG),s=Math.sin(a*DEG);return [c*p[0]-s*p[1],s*p[0]+c*p[1]];}
const down=(a,l)=>rot([0,l],a),direction=p=>Math.atan2(-p[0],p[1])/DEG;
const delta=(a,b)=>((a-b+540)%360+360)%360-180;
function joints(s,w,a,b,sign){
  const v=sub(w,s),m=Math.hypot(...v)||.001,d=clamp(m,Math.abs(a-b)+.04,a+b-.02),u=mul(v,1/m);
  const along=(a*a-b*b+d*d)/(2*d),height=Math.sqrt(Math.max(0,a*a-along*along))*sign;
  const elbow=add(s,[u[0]*along-u[1]*height,u[1]*along+u[0]*height]);
  return [direction(sub(elbow,s)),direction(sub(add(s,mul(u,d)),elbow))];
}
// Coordinates of a fingertip relative to the collar. A second hand reflects the named point.
const points={rest:[-31,72],chest:[-9,24],waist:[-32,50],hem:[-34,66],low:[-33,69],front:[-9,31],near:[-14,29],far:[-32,29],out:[-50,25],wing:[-59,12],high:[-37,-25],up:[-23,-12],ear:[-31,-9],face:[-24,-6],eye:[-19,-14],nose:[-2,-6],mouth:[-4,0],cheek:[-20,-2],chin:[-3,8],scarf:[-12,14],temple:[-36,-24],brim:[-32,-32],shoe:[-22,76],desk:[-4,47],under:[-17,47],heart:[-4,21],give:[-22,34],page:[3,37],cup:[-8,31],keys:[-11,45],float:[-33,18],skirt:[-36,62],fiddle:[-5,30],finger:[-48,15],flute:[-28,6]};
const pathRows={
 breath:"0,0 -1,-2 1,-3 2,-1",listen:"0,1 -3,-3 -2,-5 1,-3",step:"-5,2 -2,-5 5,-2 2,5",stride:"-7,-10 2,1 8,10 0,-1",float:"-3,3 0,-7 4,-3 0,5",
 hum:"0,0 -2,-3 1,-1 3,2",stretch:"1,5 -4,-9 -6,-12 -2,-4",tap:"-3,-8 0,4 2,6 3,-6",tie:"-7,0 0,-6 7,1 1,7 -4,2",
 yawn:"0,5 -2,-3 -3,-5 1,0",sleep:"0,1 -1,-2 1,0 2,2",courtesy:"0,1 -5,0 -9,-5 -2,-2",recoil:"1,4 -6,-10 -12,-6 3,1",
 orbit:"-10,0 0,-13 12,-1 2,10",bite:"1,6 2,-3 -1,-5 -3,1",fix:"-4,2 -1,-5 4,-2 2,3",inspect:"-5,6 -8,-2 -2,-8 5,-2",
 write:"-10,-3 -4,-6 -2,0 1,-4 4,1 8,-2 9,3 -5,5",type:"-2,-5 2,4 4,-1 0,3 -1,2",fan:"-9,6 -10,-7 4,-11 8,2",
 scrub:"-8,1 0,-2 9,-1 1,3",twist:"-6,3 -5,-5 4,-4 6,3",chase:"-8,5 -2,-8 12,-5 7,7",blow:"0,4 -2,-3 2,-2 5,1",
 catch:"-13,12 -10,-6 1,-13 8,3",think:"0,3 -3,0 -1,-4 2,-2",throw:"-11,12 -15,6 -9,-8 12,-14 14,0",rise:"-4,8 0,2 5,-8 9,-13",
 waltz:"-10,0 -5,-9 7,-6 12,2 1,7",sway:"-10,4 -3,-3 9,-5 13,2",hug:"-3,5 3,-3 6,-5 4,-1",kite:"-9,7 -3,-8 5,-12 9,2",
 undo:"-8,3 -4,-5 4,-1 12,-6 8,1",reveal:"-8,9 -7,0 1,-10 12,-13",flip:"-6,5 -2,-6 5,-7 7,2",spin:"-5,2 -2,-6 6,-3 6,4",
 trill:"-2,0 0,-2 3,0 1,2",land:"-8,0 -4,-6 4,-8 8,0",pat:"-2,-7 1,4 3,5 2,-5",ride:"-2,-7 3,-2 2,6 -3,2",
 juggle:"-7,6 -7,-5 -2,-11 6,2",kick:"-5,3 -12,-4 2,-7 7,2",place:"-8,-5 2,-8 7,4 1,5",swing:"-3,-4 4,-3 6,4 -2,2",
 lift:"-5,6 -3,-2 3,-8 5,-4",split:"6,2 3,-2 -8,-3 -14,2",present:"3,7 0,0 -2,-7 -4,-5",open:"5,6 2,-4 -7,-8 -13,0",
 offer:"4,6 1,-1 -7,-6 -11,-2",slice:"-7,-7 1,-5 7,4 3,7",stir:"-9,0 -3,-5 7,-4 10,1 1,6 -6,5",peek:"2,4 -5,2 -5,-7 2,-5",
 stack:"-7,6 -9,-7 2,-10 8,2",trace:"-8,5 -6,-7 4,-10 9,-3 2,4",knead:"-8,-4 0,6 7,4 2,-4",stitch:"-5,4 -1,-5 4,-6 3,3",
 ask:"2,3 -3,-3 -6,-5 -3,0",pin:"-6,5 -2,-6 2,-4 0,1",release:"-7,9 -2,-2 6,-9 12,-10",cheer:"-2,8 -6,-10 -2,-13 5,2",
 shy:"1,4 -2,-3 -6,-5 -4,1",turn:"-8,2 -4,-4 6,-1 10,3",wave:"-11,0 -7,-6 8,-6 13,1 4,4",guard:"-4,5 1,-3 4,-6 1,0",
 pour:"-5,3 -4,-6 5,-8 10,0",shake:"-7,3 -5,-5 6,-3 7,4",count:"-9,0 -5,-3 -1,1 3,-3 8,0 8,4",stow:"7,-9 2,-2 -6,6 -9,9",
 sweep:"-13,5 -9,-1 10,-4 15,1",hush:"0,4 -2,-1 1,-4 3,-1",tuck:"-10,1 -5,-5 4,-2 9,4",sigh:"-2,-4 0,-6 4,2 3,7",dream:"-2,2 -3,-3 1,-4 4,1",
 sniff:"1,5 0,-4 -2,-6 2,-1",hide:"-6,6 1,-6 6,-8 3,1",heart:"-8,4 -3,-3 2,-4 3,1",cuddle:"-5,6 3,-3 5,-4 1,1",
 cover:"-9,-2 -7,-7 6,-3 10,5",read:"-9,0 -5,-2 2,-1 9,1 5,4",press:"-3,-6 -1,4 3,5 2,-4",fold:"-8,6 -6,-4 2,-7 8,1",
 stamp:"0,-10 -2,-6 0,5 2,6 4,-4",comb:"-5,-8 1,-3 6,7 0,9",scoop:"-8,-2 -7,6 1,7 8,-4",polish:"-7,1 -4,-5 4,-6 8,1 2,5",
 separate:"7,3 0,-4 -10,-5 -15,2",wind:"-5,0 -3,-6 5,-5 6,2 0,6",snip:"-6,3 -2,-4 3,2 8,-3",pinch:"-3,4 1,-4 4,-3 2,1",
 pluck:"-4,-4 0,3 6,2 8,-4",reach:"3,8 0,-1 -6,-11 -10,-13",braid:"-7,2 -2,-5 5,1 0,6",fit:"-9,5 -5,-6 3,-4 6,4",
 draw:"-10,4 -7,-6 -1,-9 2,0 7,-4 9,3 4,6",puppet:"-4,3 -5,-5 3,-8 7,1 0,3",drizzle:"-11,0 -5,-8 6,-6 12,2",
 wrap:"-9,3 -5,-6 4,-6 9,1 1,6",dip:"-7,-7 -2,-2 3,5 5,-3",spread:"-12,2 -9,-3 5,-5 12,1",pack:"-7,-5 -1,-8 7,3 4,6",
 dot:"-5,-4 -4,3 0,-4 3,2 6,-5",soothe:"-8,-4 -3,1 5,3 8,-1",nod:"-2,-3 0,3 2,5 2,0",clap:"-12,1 -5,-3 4,0 5,2",
 cue:"-3,3 -5,-7 1,-5 4,0",smooth:"-11,1 -6,-3 6,-4 13,2",pickupBeat:"-7,7 -3,1 1,-11 6,-8",flick:"-7,5 -3,1 3,-7 8,-3",
 prepBeat:"-5,6 -6,-7 0,-12 4,-7",swell:"7,6 0,-1 -12,-8 -19,-8",triple:"0,-11 -9,7 10,3 1,-10",four:"0,-13 0,10 -12,2 12,1 2,-10",
 down:"-3,-14 -1,-9 1,15 7,3",sink:"-9,-5 -3,0 5,7 7,10",stop:"-12,-5 -5,-9 7,1 7,2",cut:"-11,4 -10,-3 10,-7 12,1",
 pass:"-12,4 0,-5 12,-3 4,4",longarc:"-17,6 -11,-5 3,-12 18,-5",pick:"-6,-3 -8,9 -2,12 5,-5",arc:"-10,5 -5,-4 2,-7 10,2",
 strike:"-11,-10 -2,-8 7,5 3,-5",latch:"-5,-6 2,2 5,5 7,-2",wink:"0,4 -3,-4 1,-5 4,1",circle:"-12,0 -7,-9 3,-12 12,-4 11,6 0,10 -9,6",
 pump:"8,1 2,-4 -12,-5 -16,1",measure:"6,2 -2,-3 -12,-3 -16,1",roll:"-7,-6 -1,-2 7,5 2,8",point:"-6,4 -3,-3 5,-5 8,0",
 meet:"-10,2 -4,-2 5,-2 6,2",walkhand:"-8,1 -5,-4 0,2 4,-4 9,1",poke:"-9,2 -3,-4 6,-2 8,1",watch:"-4,3 -7,-2 1,-5 7,0",
 tickle:"-4,3 -2,-4 3,-3 5,1",sip:"-2,5 1,-3 1,-6 -1,-1",follow:"-10,3 -6,-5 6,-8 11,1",cup:"-5,5 0,-3 4,-4 4,1",
 line:"-13,2 -7,0 3,-2 13,-3",spiral:"-11,4 -10,-6 1,-10 10,-3 6,6 -1,5 -3,0",
 diamond:"0,-13 12,-1 0,11 -11,-1",triangle:"0,-12 12,8 -11,8",hexagon:"-6,-10 6,-10 12,0 6,10 -6,10 -12,0",look:"-3,-2 -5,4 1,7 5,2"
};
const paths={};for(const [key,line] of Object.entries(pathRows))paths[key]=line.split(" ").map(pair=>pair.split(",").map(Number));
function curve(nodes,u){
 const n=nodes.length, f=((u%1)+1)%1*n, i=Math.floor(f), t=f-i;
 const a=nodes[(i+n-1)%n],b=nodes[i],c=nodes[(i+1)%n],d=nodes[(i+2)%n];
 return [0,1].map(k=>.5*((2*b[k])+(-a[k]+c[k])*t+(2*a[k]-5*b[k]+4*c[k]-d[k])*t*t+(-a[k]+3*b[k]-3*c[k]+d[k])*t*t*t));
}
const clockStroke=[[1.22,.55],[2.08,.17],[3.16,.77],[3.73,.38],[4.30,.70],[5.30,.18],[5.85,.42]];
function bowDistance(t){for(let i=1;i<clockStroke.length;i++){let [a,x]=clockStroke[i-1],[b,y]=clockStroke[i];if(t<=b)return mix(x,y,(1-Math.cos(PI*clamp((t-a)/(b-a))))/2);}return .42;}
const bendGroups=new Set(["courtesy","sleep","dream","sigh","yawn","nod","look","pick"]);
const exert=new Set(["down","stamp","stitch","strike","reach","throw","catch","stretch","swell","type","write","scoop","stir","pluck","clap"]);
const stillEyes=new Set(["sleep","sleepdream"]), ears=new Set(["listen","follow","watch","inspect","ponder","think","chin"]);
const rhythm=[1,.93,1.07,.97,1.03], sizes={
 violin:78,fiddlebow:94,staff:101,baton:55,flute:64,harp:53,swing:97,dollhorse:96,stand:64,drum:38,keyboard:68,accordion:54,piano:64,sheath:64,
 telescope:49,parasol:88,scarf:48,blanket:67,lanternstring:78,tree:82,snowman:63,skylamp:50,flag:51,kite:48,
 needle:25,pen:32,brush:36,tweezers:27,comb:28,cord:35,star:20,coin:15,coinlast:15,bead:14,marble:16,seed:11,petal:19,berry:18,candy:20,lemon:18,orange:19,sugar:13,
 tray:56,soup:44,bowl:45,cup:30,cupmilk:30,spoon:28,fork:29,book:48,bookclosed:41,score:50,map:53,chart:50,board:51,paper:40,note:32,
 lily:39,redflower:41,bouquet:52,doll:47,rabbit:46,cat:48,basket:43,pillow:58,teapot:42,vial:28,direction:27,fan:47,hat:70,ball:18,heart:22
};
// The painted grip is often near one end: the conductor holds the baton by its handle
// and an umbrella canopy belongs above its handle. Coordinates refer to trimmed source art.
const grips={parasol:[.19,.88],baton:[.10,.60],staff:[.34,.73],flag:[.20,.78],sign:[.46,.81],
 pen:[.35,.66],brush:[.43,.59],chalk:[.56,.44],spoon:[.78,.22],fork:[.26,.77],ladle:[.78,.23],
 bell:[.50,.25],feather:[.16,.86],sprig:[.20,.82],lily:[.29,.82],redflower:[.35,.80],ruler:[.28,.74]};
const rigidIDs=new Set(["arm0","arm1","body","head","hair","thigh0","shin0","foot0","thigh1","shin1","foot1","upper0","forearm0","upper1","forearm1","sleeve0","hand0","sleeve1","hand1"]);
// Both compositors and still-image hit tests paint held props between sleeves and hands.
const paintOrder=["hair","thigh1","shin1","thigh0","shin0","body","frontShin1","foot1","frontShin0","foot0","upper1","upper0","head","sleeve1","sleeve0"];
function depth(key,integrated=false,whole=false){
 if(key.endsWith(".parasol"))return -1;
 if(key==="arm1")return 40;if(key==="yoke1")return 41;
 if(key==="arm0")return 44;if(key==="yoke0")return 45;
 if(whole && key.endsWith(".violin"))return 42;
 if(whole && key.endsWith(".fiddlebow"))return 43;
 if(integrated){
   if(key==="upper1")return 40;if(key==="forearm1")return 41;
   if(key==="upper0")return 42;if(key==="forearm0")return 43;
 }
 const base=paintOrder.indexOf(key);
 if(base>=0)return base;
 if(key==="hand1")return 31;if(key==="hand0")return 32;
 return 18+Number(key.slice(1,key.indexOf(".")));
}
const jointCount=27,angular=new Set([2,3,6]);
const palmLength=8, floorY=294, hipHalf=11, stanceHalf=11;
const walking=new Set(["right","left","side","return","dance","turn","heel","tip","kick"]);
// Angles here describe the upper arm, then elbow and wrist bends relative to the preceding bone.
// A wrist never chooses its own route around the back of its sleeve.
function armTarget(r,side,tip,palmBend,branch,reference){
 const sign=side?1:-1, dx=sign*(tip[0]-sign*r.span),dy=tip[1]-9;
 const wrist=palmBend*DEG, low=Math.hypot(r.lower+palmLength*Math.cos(wrist),palmLength*Math.sin(wrist));
 const offset=Math.atan2(palmLength*Math.sin(wrist),r.lower+palmLength*Math.cos(wrist))/DEG;
 const d=clamp(Math.hypot(dx,dy),Math.abs(r.upper-low)+.5,r.upper+low-.35);
 const acos=x=>Math.acos(clamp(x,-1,1))/DEG;
 let shoulder=Math.atan2(dx,dy)/DEG+branch*acos((r.upper*r.upper+d*d-low*low)/(2*r.upper*d));
 shoulder=reference+delta(shoulder,reference);
 // A small cross-body reach is possible while the elbow remains on its own half of the chest.
 const inward=Math.asin(clamp((r.span-2)/r.upper,0,.80))/DEG;
 shoulder=clamp(shoulder,-inward,145);
 const elbow=clamp(-branch*acos((d*d-r.upper*r.upper-low*low)/(2*r.upper*low))-offset,-146,146);
 return [-sign*shoulder,-sign*elbow,-sign*palmBend];
}
function armDofs(j,side){
 const n=9+side*3;return [j[n],j[n+1]-j[n],j[n+2]-j[n+1]];
}
function reachLane(role,side,point,reference){
 const shoulder=[side?role.span:-role.span,9],line=sub(reference,shoulder);
 const d=Math.hypot(...line),axis=d>1?mul(line,1/d):[side?-.65:.65,.76];
 const v=sub(point,shoulder),along=v[0]*axis[0]+v[1]*axis[1];
 // Keep an authored close gesture on the same side of its shoulder. A hand circling
 // the shoulder pivot would otherwise make the mathematical bearing wind through 360°.
 const minimum=(role.upper+role.lower+palmLength)*.305;
 return add(point,mul(axis,Math.max(0,minimum-along)));
}
function setArm(j,side,angles){
 const n=9+side*3;j[n]=angles[0];j[n+1]=angles[0]+angles[1];j[n+2]=j[n+1]+angles[2];
}
function localJoints(j){
 const q=Float64Array.from(j);
 for(const side of [0,1])q.set(armDofs(j,side),9+side*3);
 return q;
}
function restoreJoints(role,j,grounded){
 for(const side of [0,1]){
   const sign=side?1:-1,n=9+side*3;
   const inward=Math.asin(clamp((role.span-2)/role.upper,0,.80))/DEG;
   const shoulder=-sign*clamp(-sign*j[n],-inward,145);
   setArm(j,side,[shoulder,clamp(j[n+1],-146,146),role.integratedArms?0:clamp(j[n+2],-38,38)]);
 }
 if(role.legs)fitLegs(role,j,grounded);
}
function soleDrop(leg,angle){
 const a=angle*DEG,co=Math.cos(a),si=Math.sin(a);
 let bottom=-Infinity;
 for(const p of leg.sole)bottom=Math.max(bottom,p[0]*si+p[1]*co);
 return bottom;
}
function ankleFor(r,j,side){
 // Return to the support lane over the whole last portion of a descending step.
 // Driving the lateral reach to zero only at ground contact makes the knee snap.
 const n=19+side*3,plant=(side?1:-1)*stanceHalf,weight=ramp(j[n+1],0,10);
 return [144+mix(plant,j[n],weight),floorY-j[n+1]-soleDrop(r.legs[side],0)];
}
function fitLegs(r,j,grounded){
 if(grounded){
   const lift=Math.max(0,Math.min(j[20],j[23]));
   j[20]-=lift;j[23]-=lift;
 }
 for(const side of [0,1]){
   const sign=side?1:-1,n=19+side*3,s=r.legs[side];
   j[n]=sign*clamp(sign*j[n],9.5,37);j[n+1]=clamp(j[n+1],0,24);
   const a=ankleFor(r,j,side),dx=a[0]-(144+j[0]+sign*hipHalf),reach=s.thigh+s.shin-.30;
   j[1]=Math.max(j[1],a[1]-Math.sqrt(Math.max(1,reach*reach-dx*dx))-r.hip);
 }
}
function toCollar(r,j,world){
 const p=rot(sub(world,[144+j[0],r.hip+j[1]]),-j[2]);return [p[0],p[1]+r.hip-r.neck];
}
function legsAt(r,j,side){
 const sign=side?1:-1,leg=r.legs[side],hip=[144+j[0]+sign*hipHalf,r.hip+j[1]];
 const ankle=ankleFor(r,j,side),v=sub(ankle,hip),d=Math.max(.1,Math.hypot(...v));
 // A front-facing knee bends forward in depth. The upper-leg painting travels under
 // the skirt while the shin keeps its complete silhouette and the shoe keeps its sole.
 const available=Math.acos(clamp((d*d+leg.shin**2-leg.thigh**2)/(2*d*leg.shin),-1,1))/DEG;
 const line=direction(v);
 const resting=clamp(j[16+side*2],-14,14);
 const shin=delta(line+clamp(delta(resting,line),-available,available),0);
 const knee=sub(ankle,down(shin,leg.shin)),upper=sub(knee,hip);
 // The thigh is behind the hem as it turns toward the camera. An edge-on knee
 // can pass the hip in projection without flipping a painted stocking above the waist.
 const thigh=direction([upper[0],Math.max(leg.thigh*.46,upper[1])]);
 const paintLength=clamp(upper[1]/Math.cos(thigh*DEG),0,leg.thigh);
 return {hip,knee,ankle,thigh,shin,paintLength,upperSpan:Math.hypot(...upper)};
}
function phraseFor(role, key, t, gaze){
 const spec=role.actions[key],g=spec.gesture,p=root.PetPhrases[g],duration=spec.seconds, style=spec.style, ord=Math.max(0,spec.ordinal),base=style==="base";
 if(!p)throw Error("Unknown performance "+g);
 t=clamp(t,0,duration);const u=t/duration, rest=key==="@idle", travel=p.feet, canon=role.accent;
 const entry=Math.min(1.13,duration*.253),exit=Math.min(1.12,duration*.26);
 const env=(lead=0)=>gate(t,Math.max(0,.035+lead),entry+lead,duration-exit+lead,Math.min(duration,duration-.025+lead));
 const body=rest?1:env(-.045), head=rest?1:env(-.12), arms=rest?1:env(.02), props=env(.08);
 const progress=clamp((t-entry*.62)/(duration-exit*.68-entry*.62));
 const easeEdge=x=>x*x*(.20-x)/.01;
 const core=progress<.10?easeEdge(progress):progress>.90?1-easeEdge(1-progress):progress;const cycles=p.repeats+(style==="quick"?1:style==="three"?1:0);
 const beat=core*cycles+(p.path==="bow"?0:(ord%5)*.026);const wave=Math.sin(TAU*beat),leadWave=Math.sin(TAU*beat+.57);
 const slow=Math.sin(TAU*u),breath=rest?Math.sin(TAU*u):Math.sin(TAU*(core+.08));
 const variation=style==="wide"?1.38:rhythm[ord%rhythm.length];let amp=(.84+canon*.16)*variation;
 const path=paths[p.path],strokeAt=beat=>path?mul(curve(path,beat),amp):[0,0];
 const stroke=strokeAt(beat), after=strokeAt(beat-.13);
 const activeLeg=(!["still","shift"].includes(travel)); const vx=travel==="left"?-1:1;
 const side=travel==="turn"?9*wave:travel==="side"||travel==="return"?5*wave:travel==="dance"?6.5*wave:2.2*wave;
 const hop=travel==="hop"?11*Math.pow(Math.max(0,Math.sin(PI*core)),2):travel==="hover"?6+4*Math.sin(TAU*core):
           travel==="tip"?3*(.7+.3*wave):travel==="dance"||travel==="right"||travel==="left"?3*Math.abs(wave):0;
 const compress=travel==="hop"?6*(gate(core,0,.09,.13,.25)+gate(core,.72,.87,.90,1)):0;
 const lean=(p.lean*(.66+.24*leadWave)+1.9*wave)*canon;
 const j=new Float64Array(jointCount);j[0]=body*(rest?1.0*slow:side); j[1]=rest?.32*breath:body*(p.bend*(.72+.23*leadWave)*(activeLeg||bendGroups.has(p.path)?.75:.20)+compress-hop);
 j[2]=rest?1.55*slow:body*lean;
 const gestureHead=p.head*(.55+.32*Math.sin(TAU*(core*Math.min(2,cycles)+.07)))+((exert.has(p.path)?4.0:2.1)*leadWave);
 j[3]=rest?3.4*Math.sin(TAU*u+.1):head*(gestureHead+3.3*Math.sin(TAU*(1.32*core-.19)))*canon;
 j[4]=rest?1.1*slow:head*(2.6*Math.sin(TAU*(core+.12))+p.head*.105);
 j[5]=rest?.8*breath:head*((bendGroups.has(p.path)?4.9:2.45)*(1+leadWave)*.66+(p.path==="read"||p.path==="write"?2:0));
 j[6]=rest?-2.8*Math.sin(TAU*u-.38):body*(-.39*lean-3.8*Math.sin(TAU*beat-.85));
 let close=gate(u,.285,.306,.316,.354),soft=gate(u,.761,.784,.796,.828);
 j[7]=Math.max(close,soft*.93);
 if(stillEyes.has(g))j[7]=Math.max(j[7],head);
 if(["sniff","hum","blowcup","yawn","sigh","sleepdream","violin"].includes(g))j[7]=Math.max(j[7],gate(u,.45,.51,.576,.634));
 if(g==="wink")j[7]=-gate(u,.32,.39,.53,.60);
 j[8]=0;
 if(rest&&gaze!=null){let d=gaze*TAU/16;j[3]+=8*Math.sin(d);j[4]+=3*Math.sin(d);j[5]-=2.8*Math.cos(d);}
 const paired=["shared","seat"].includes(p.objects)||["clap","heart","split","pump","measure","open","hug","waltz","swell","knead","cuddle","braid","pass","separate"].includes(p.path);
 const nearTarget=points[p.near],farTarget=points[p.far];
 const fore=add(nearTarget,stroke),far=[-farTarget[0]-(paired?after[0]*.89:after[0]*.25),farTarget[1]+(paired?after[1]*.77:after[1]*.22)];
 if(p.path==="type"){far[0]+=after[0]*1.1;far[1]+=strokeAt(beat+.46)[1]*1.55;}
 if(travel==="right"||travel==="left"||travel==="side"){fore[1]+=8*wave*vx;far[1]-=8*wave*vx;}
 if(p.path==="clap"){fore[0]=mix(-19,-1,(1+wave)/2);far[0]=-fore[0];}
 if(p.path==="heart"){fore[0]=-4-1.7*wave;far[0]=4+1.7*wave;}
 let violin;
 if(g==="violin"){
   const time=t*7.05/duration, d=bowDistance(time);
   const rise=gate(time,.13,1.22,5.98,6.98),touch=gate(time,.33,1.22,5.85,6.79);
   const a=mix(57,20+2.4*Math.sin((time-1.25)*2.85),rise);
   const tail=lerp([-9,61],[1,1],rise),vi=rot([1,0],a);
   const bow=mix(-116,-57+2.4*Math.sin((time-1.25)*2.85),touch);
   const contact=add(tail,mul(vi,26.5)),uBow=rot([1,0],bow);
   const frog=add(lerp([-32,68],sub(contact,mul(uBow,78*d)),touch),[-6*Math.sin(PI*touch),-3*Math.sin(PI*touch)]);
   const finger=add(add(tail,mul(vi,48)),rot([0,2],a));
   fore[0]=frog[0];fore[1]=frog[1];far[0]=finger[0];far[1]=finger[1];
   j[3]=head*(10+7.6*Math.sin((time-1.15)*3.05)+4.1*gate(time,3.0,3.5,3.91,4.45));
   j[4]=head*(2.1+2.4*Math.sin((time-1.1)*3));j[5]=head*(3+2.3*Math.sin((time-.9)*3.05));
   violin={tail,angle:a,bow,frog,rise,touch};
 }
 const umbrellaSide=spec.props.indexOf("parasol");
 if(umbrellaSide>=0){
   const hand=umbrellaSide===0?fore:far,sign=umbrellaSide===0?-1:1;
   hand[0]=sign*(40+2.2*wave);hand[1]=-12+2*leadWave;
 }
 for(let side=0;side<2;side++){
   const sign=side?1:-1,phase=TAU*beat+(side?PI:0);
   if(role.legs){
     const stride=Math.pow(Math.max(0,Math.sin(phase)),2.4)*body;
     const lifted=travel==="kick"?(side===0?stride:0):walking.has(travel)?stride:0;
     const jump=travel==="hop"||travel==="hover"?hop*body:0;
     const kick=travel==="kick",toe=travel==="tip"||travel==="heel";
     const lateral=kick?sign*16:["right","left","side","return","dance"].includes(travel)?vx*1.2:0;
     const h=kick?18:toe?3.2:travel==="turn"?4.0:8.0;
     const n=19+side*3;
     j[n]=sign*stanceHalf+lateral*lifted;
     j[n+1]=jump+h*lifted;
     if(g==="lace" && side===1){j[n]=stanceHalf+20*body;j[n+1]=24*body;j[25+side]=.29*body;}
     if(kick && side===0)j[25+side]=.30*lifted;
     j[16+side*2]=(kick?sign*8:vx*3)*lifted;
   }else{
     // Original third-party two-part legs still paint with their saved lengths.
   const walk=["right","left","side","return","dance","turn","kick","heel","tip"].includes(travel);
   const swing=walk?Math.sin(phase):0;
   let fx=sign*9+(walk?Math.sin(phase)*(travel==="kick"?14:travel==="dance"?8:5)*vx*body:0);
   let fy=role.hip+role.leg*1.99-.12-(walk?Math.pow(Math.max(0,swing),1.7)*(travel==="kick"?17:travel==="heel"?4:9)*body:0);
   if(travel==="hover"||travel==="hop")fy-=hop*body;
   if(travel==="seated"){fx+=sign*7*body;fy-=4*body;}
   const S=[sign*8+j[0],role.hip+j[1]],toe=[fx,fy];
   const [thigh,shin]=joints(S,toe,role.leg,role.leg*.99,side===0?1:-1);
   j[15+2*side]=thigh;j[16+2*side]=shin;
   }
 }
 if(role.legs){
   if(travel==="crouch"||travel==="seated"||travel==="curtsey"){
     j[1]+=body*Math.min(13,p.bend*.43);
   }
   if(g==="lace"){j[0]=body*4;j[1]=body*(36+1.3*wave);j[2]=body*(13+2*leadWave);}
   fitLegs(role,j,travel!=="hop" && travel!=="hover");
 }
 if(role.legs && g==="lace"){
   const ankle=ankleFor(role,j,1),shoe=toCollar(role,j,[ankle[0],ankle[1]-1.4]);
   fore[0]=shoe[0]-5+1.3*wave;fore[1]=shoe[1]+1.25*leadWave;
   far[0]=shoe[0]+5-1.3*wave;far[1]=shoe[1]-1.25*leadWave;
 }
 const poseHands=[],armPhase=g==="violin"?gate(t*7.05/duration,.03,1.17,5.95,7.015):arms;
 for(let side=0;side<2;side++){
   const sign=side?1:-1, hand=side?far:fore, named=side?p.far:p.near;
   const point=points[named], outward=-point[0];
   const raised=["high","up","brim","temple","ear"].includes(named);
   const branch=g==="violin"?(side?-1:1):side===umbrellaSide?-1:
     (outward>role.span+6 && point[1]<24 ? -1:1);
   const wrist=role.integratedArms?0:g==="violin"?(side?-17:-11+3.5*wave):side===umbrellaSide?-10:
     (["wave","fan","brushteeth","turntool"].includes(g)?14+13*wave:raised?-12:8+5*leadWave);
   const home=armTarget(role,side,[sign*(role.span+8),9+(role.upper+role.lower)*.98+5],0,1,12);
   const nominal=g==="violin"?(side?[46,18]:[6,40]):side===umbrellaSide?[sign*40,-12]:[sign*outward,point[1]];
   const ref=armTarget(role,side,nominal,wrist,branch,raised||branch<0?85:18);
   const reachable=(g==="violin"||g==="lace")?hand:reachLane(role,side,hand,nominal);
   const goal=armTarget(role,side,reachable,wrist,branch,-sign*ref[0]);
   const reach=armPhase*(rest?.16:1);
   setArm(j,side,home.map((v,i)=>mix(v,goal[i],reach)));
   poseHands.push(gripFor(role,j,side));
 }
 return {j,objects:makeProps(role,spec,p,poseHands,stroke,beat,core,arms,props,violin,j,body),core,
         canFly:travel==="hop" || travel==="hover"};
}
function makeProps(role,spec,phrase,hands,stroke,beat,core,arms,env,violin,j,body){
 const writingUnderCover=spec.gesture==="write"&&spec.props.includes("parasol")&&role.objects.note;
 const ids=writingUnderCover?[...spec.props,"note"]:spec.props,out=[],mode=phrase.objects, wave=Math.sin(TAU*beat);
 const a=hands[0],b=hands[1],mid=lerp(a,b,.5);
 for(let k=0;k<ids.length;k++){
   const id=ids[k],w=sizes[id]||36;let pos=(k===0?a:b).slice(),ang=(k===0?-12:10)+wave*8,slot=k===0?0:1,width=w;
   const shared=mode==="shared"||mode==="support"||mode==="table";
   if(k===0&&shared){pos=mode==="table"?[1,51]:mode==="support"?add(b,[-5,-1]):add(mid,[0,1]);slot=mode==="table"?-1:mode==="support"?1:2;ang=wave*6;}
   if(k>0&&mode==="tools"){pos=add(b,[-3,0]);ang=4+wave*3;}
   if(mode==="seat"&&k===ids.length-1){pos=[0,role.hip-role.neck+16];width=92;slot=-1;ang=wave*6;}
   if(mode==="free"||mode==="juggle"||mode==="inflate"){
     let f=core,n=spec.gesture;
     if(mode==="juggle"){const ph=TAU*(core*2+k/3);pos=[32*Math.sin(ph),32-47*Math.pow(Math.max(0,Math.cos(ph)),1.8)+3*(1-Math.cos(ph))];ang=26*Math.sin(ph+.4);slot=-1;}
     else if(k===0){
       if(["release","throw","scatter","spill","blow","flick"].includes(n)){let u=ramp(f,.31,.78);pos=add(a,[26*u,-32*Math.sin(u*2.0)]);ang-=32*u;}
       else if(["land","catch","follow"].includes(n)){let u=1-ramp(f,.10,.67);pos=add(a,[24*u,-30*u]);ang+=24*u;}
       else if(["spin","watch","chase","kick","pet","crouch"].includes(n)){pos=[25+12*wave,role.hip-role.neck+19+(n==="kick"?-27*Math.max(0,wave):2*Math.sin(TAU*beat))];slot=-1;ang=n==="spin"?40*Math.sin(TAU*beat):wave*10;}
       else if(n==="string"){pos=[42+8*wave,-48+4*Math.sin(beat*4)];slot=-1;}
       else pos=add(a,[2,-8+4*wave]);
       if(mode==="inflate"){width*=.72+.32*core;pos=add(a,[4,-12]);}
     }
   }
   if(role.legs && spec.gesture==="lace" && k===0){
     const ankle=ankleFor(role,j,1);pos=toCollar(role,j,[ankle[0],ankle[1]-1.4]);
     width=18;ang=-j[2]+4*wave;slot=-1;
   }
   if(role.legs && spec.gesture==="kick" && k===0){
     const cycle=(beat%1+1)%1,ankle=ankleFor(role,j,0);
     width=24;slot=-1;ang=-j[2];
     let centre=[ankle[0],ankle[1]+2-width/2];
     if(cycle>.25){
       const t=(cycle-.25)/.75;
       const lift=18*(1-t*t)+33*4*t*(1-t);
       centre=[144-stanceHalf-16*body*(1-smooth(t)),floorY-soleDrop(role.legs[0],0)+2-width/2-lift*body];
     }
     pos=toCollar(role,j,centre);
   }
   if(violin){const U=rot([1,0],violin.angle),B=rot([1,0],violin.bow);
     pos=k===0?add(violin.tail,mul(U,38)):add(violin.frog,mul(B,30));ang=k===0?violin.angle:violin.bow;width=k===0?78:82;slot=k===0?1:0;}
   if(mode==="flute"){pos=add(mid,[6,-2]);ang=8+wave*1.4;width=63;slot=2;}
   if(["pour","drizzle"].includes(phrase.path)&&k===0)ang+=55*Math.sin(PI*core);
   if(["spin","wind","twist","flip"].includes(phrase.path)&&k===0)ang+=34*wave;
   if((id==="pen"||id==="brush"||id==="needle")&&k===0)ang-=22;
   if(id==="parasol"){width=124;pos=(k===0?a:b).slice();ang=(k===0?-12:7)+wave*2;slot=k===0?0:1;}
   if(writingUnderCover&&id==="note"){pos=[-3,53];ang=-7;width=42;slot=-1;}
   const grip=grips[id];
   if(grip&&slot>=0&&slot!==2){
     const rec=role.objects[id],ratio=rec[2]/rec[3],w=width*Math.min(1,ratio),h=width/Math.max(1,ratio);
     pos=add(pos,rot([(0.5-grip[0])*w,(0.5-grip[1])*h],ang));
   }
   const unmask=ramp(env,.09,.70);out.push({id,k,slot,x:pos[0],y:pos[1],a:ang,w:width,show:unmask});
 }
 return out;
}
function smoothPose(role,key,t,gaze){return phraseFor(role,key,t,gaze);}
function gripFor(role,j,side){
 const n=9+3*side,s=[side?role.span:-role.span,9];
 return add(add(s,down(j[n],role.upper)),add(down(j[n+1],role.lower),down(j[n+2],8)));
}
function anchor(role,j,slot){
 if(slot===2)return lerp(gripFor(role,j,0),gripFor(role,j,1),.5);
 return gripFor(role,j,slot===1?1:0);
}
function partGeometry(role,pose){
 const j=pose.j,parts=role.parts,items=[];
 const hip=[144+j[0],role.hip+j[1]];
 const local=(p)=>add(hip,rot([p[0],p[1]+role.neck-role.hip],j[2]));
 function place(name,p,angle,cel=0){items.push({key:name,tex:name,x:p[0],y:p[1],a:angle+parts[name].artAngle,w:parts[name].size[0],h:parts[name].size[1],show:1,cel});}
 const neck=local([0,0]);place("hair",add(neck,[.25*j[4],.2*j[5]]),j[2]+j[6]);
 const footwear=[];
 for(const side of [1,0]){
   if(role.legs){
     const leg=legsAt(role,j,side),name="thigh"+side;
     place(name,leg.knee,leg.thigh);
     const upper=items[items.length-1],skin=parts[name],kneeAnchor=skin.pivot[1]*skin.size[1];
     upper.show=clamp((skin.size[1]-kneeAnchor+leg.paintLength+3)/skin.size[1]);
     place("shin"+side,leg.knee,leg.shin);
     const front=clamp(j[25+side]);
     if(front>.00002)footwear.push(Object.assign({},items[items.length-1],{key:"frontShin"+side,show:front}));
     place("foot"+side,leg.ankle,0);
     footwear.push(items.pop());
   }else{
     const joint=add(hip,[side===0?-8:8,0]),a=j[15+side*2],b=j[16+side*2];
     place("thigh"+side,joint,a);place("shin"+side,add(joint,down(a,role.leg)),b);
   }
 }
 place("body",hip,j[2]);items.push(...footwear);
 const hand=[],sleeves=[],wholeArms=[];
 for(const side of [1,0]){
   const sign=side===0?-1:1,n=9+3*side,S=[sign*role.span,9],e=add(S,down(j[n],role.upper)),w=add(e,down(j[n+1],role.lower));
   if(role.armCels){
     // A single shoulder-to-fingertip cel. Orient its chord continuously so the
     // painted grasp follows the same arc as a held prop, including between two elbow cels.
     const grid=role.armCels,flex=j[n+1]-j[n];
     const cel=clamp(Math.round((flex+grid.limit)/grid.step),0,grid.count-1);
     const chord=b=>Math.atan2((role.lower+8)*Math.sin(b*DEG),role.upper+(role.lower+8)*Math.cos(b*DEG))/DEG;
     const angle=j[2]+j[n]+chord(flex),shift=.5*role.upper*Math.sin(chord(cel*grid.step-grid.limit)*DEG);
     place("arm"+side,add(local(S),rot([shift,0],angle)),angle,cel);
     wholeArms.push(items.pop());
     place("yoke"+side,local(S),j[2]);wholeArms.push(items.pop());continue;
   }
   place("upper"+side,local(S),j[2]+j[n]);
   if(role.integratedArms){
     wholeArms.push(items.pop());place("forearm"+side,local(e),j[2]+j[n+1]);wholeArms.push(items.pop());
   }else{
     place("sleeve"+side,local(e),j[2]+j[n+1]);
     sleeves.push(items.pop());hand[side]=[local(w),j[2]+j[n+2]];
   }
 }
 place("head",local([j[4],j[5]]),j[2]+j[3],j[7]<-.10?6+Math.max(1,Math.round(5*-j[7])):Math.max(0,Math.round(6*j[7])));
 items.push(...sleeves);
 for(const o of pose.objects){if(o.show<.00002)continue;
   const rec=role.objects[o.id];if(!rec)continue;
   const ratio=rec[2]/rec[3],width=ratio>=1?o.w:o.w*ratio,height=ratio>=1?o.w/ratio:o.w;
   const wp=local([o.x,o.y]);
   const part={key:"p"+o.k+"."+o.id,tex:o.id,x:wp[0],y:wp[1],a:j[2]+o.a,w:width,h:height,show:o.show,cel:0};
   if(o.id==="parasol")items.unshift(part);else items.push(part);
 }
 if(role.armCels){
   items.push(...wholeArms);
   items.sort((a,b)=>depth(a.key,true,true)-depth(b.key,true,true));
 }else if(role.integratedArms)items.push(...wholeArms);
 else for(const side of [1,0])place("hand"+side,hand[side][0],hand[side][1]);
 return items;
}
class Motion {
 constructor(role){if(role.version!==1 || !role.actions["@idle"] || !Object.values(role.actions).every(a=>root.PetPhrases[a.gesture] && Number.isFinite(a.seconds) && Array.isArray(a.props) && a.props.every(id=>role.objects[id])))throw Error("Unsupported puppet");this.role=role;this.state=null;}
 bare(state,time){const d=this.role.actions[state.key].seconds;
   const t=state.loop?((time%d)+d)%d:clamp(time,0,d);
   return smoothPose(this.role,state.key,t,state.gaze);
 }
 poseAt(time){
   const s=this.state;
   if(!s)return smoothPose(this.role,"@idle",0,null);
   const elapsed=Math.max(0,time-s.start),pose=this.bare(s,elapsed+s.skip);
   if(!s.from||elapsed>=s.bridge)return pose;
   const u=clamp(elapsed/s.bridge),fall=1-smooth(u),velocity=u*Math.pow(1-u,3)*(1+3*u)*s.bridge;
   const targetCoords=localJoints(pose.j);
   for(let i=0;i<jointCount;i++){
     const origin=angular.has(i)?targetCoords[i]+delta(s.origin[i],targetCoords[i]):s.origin[i];
     pose.j[i]=mix(targetCoords[i],origin,fall)+s.vOld[i]*velocity;
   }
   const source=s.from.objects.filter(o=>o.show>.00002),target=pose.objects;
   // Hands pass the outgoing prop down beside the costume. The head, hips and the other
   // joints continue their current phrase. Consecutive orders never force a standing cel.
   const handoff=gate(u,.015,.45,.48,.94)*.39;
   const slopes=new Set();
   for(const o of source)if(o.slot>=0&&!target.some(v=>v.id===o.id&&v.k===o.k)){
     if(o.slot===2){slopes.add(0);slopes.add(1);}else slopes.add(o.slot);
   }
   for(const side of slopes){
     const n=9+3*side,sign=side?1:-1;
     const stow=armTarget(this.role,side,[sign*(this.role.span+9),this.role.hip-this.role.neck+1],0,1,12);
     for(let k=0;k<3;k++)pose.j[n+k]+=clamp(stow[k]-pose.j[n+k],-75,75)*handoff;
   }
   pose.canFly=pose.canFly||s.from.canFly;
   restoreJoints(this.role,pose.j,!pose.canFly);
   const nominal=this.bare(s,elapsed+s.skip);
   for(const n of target)if(n.slot>=0){
     const offset=sub(anchor(this.role,pose.j,n.slot),anchor(this.role,nominal.j,n.slot));
     n.x+=offset[0];n.y+=offset[1];
   }
   for(const old of source){
     const m=target.find(v=>v.k===old.k&&v.id===old.id);
     if(m){
       const b=s.target.objects.find(v=>v.k===old.k&&v.id===old.id)||m;
       const gripDelta=m.slot>=0?sub(anchor(this.role,s.from.j,m.slot),anchor(this.role,s.target.j,m.slot)):[0,0];
       m.x+=(old.x-b.x-gripDelta[0])*fall;m.y+=(old.y-b.y-gripDelta[1])*fall;m.a+=delta(old.a,b.a)*fall;
       m.w+=(old.w-b.w)*fall;m.show=clamp(m.show+(old.show-b.show)*fall);
     }else{
       const close=ramp(u,.06,.74);
       const base=[old.x,old.y],shift=old.slot>=0?sub(anchor(this.role,pose.j,old.slot),anchor(this.role,s.from.j,old.slot)):[-4*close,9*close];
       const pos=add(base,shift);
       target.push(Object.assign({},old,{x:pos[0],y:pos[1],a:old.a+close*(old.slot===1?11:-11),show:old.show*(1-ramp(u,.19,.72))}));
     }
   }
   for(const n of target){if(!source.some(o=>o.id===n.id&&o.k===n.k))n.show*=ramp(u,source.length?.44:0,1);}
   return pose;
 }
 cue(key,loop,time,gaze=null){
   if(!this.role.actions[key])return false;
   const old=this.state,dt=1/960,from=this.poseAt(time),prev=this.poseAt(time-dt);
   const idle=key==="@idle",oldIdle=!old||old.key==="@idle";
   const phase=old?time-old.start+old.skip:0;
   const inFlight=old&&!oldIdle&&(old.loop||phase<this.role.actions[old.key].seconds-.12);
   const strong=from.objects.some(o=>o.show>.06);
   const bridge=old?(idle?.72:strong?.85:(inFlight?.69:.33)):.24;
   const d=this.role.actions[key].seconds;
   const skip=!idle&&inFlight?Math.min(.56,d*.145):0;
   const origin=localJoints(from.j),prevCoords=localJoints(prev.j);
   const s={key,loop:!!loop,start:time,skip,bridge,from,origin,vOld:[],gaze};
   s.target=this.bare(s,skip);
   for(let i=0;i<jointCount;i++){
     const diff=(x,y)=>angular.has(i)?delta(x,y):x-y;
     const cap=angular.has(i)||(i>=9&&i<=14)?230:110;
     s.vOld.push(clamp(diff(origin[i],prevCoords[i])/dt,-cap,cap));
   }
   this.state=s;return true;
 }
 layersAt(time){return partGeometry(this.role,this.poseAt(time));}
 // A single contiguous transfer across JavaScriptCore contains all visible transforms for a surface.
 // Loop bodies are baked separately, so an interrupted transition can never replay every cycle.
 bake(start,seconds,hz,bodyOnly=false){
   const state=this.state,rows=[],keys=new Map(),count=Math.max(2,Math.ceil(seconds*hz)+1);
   for(let i=0;i<count;i++){
     const dt=seconds*i/(count-1);
     const p=bodyOnly?this.bare(state,dt):this.poseAt(start+dt);
     const data=partGeometry(this.role,p);rows.push(data);
     for(const item of data)if(!keys.has(item.key))keys.set(item.key,item.tex);
   }
   this.assets=Array.from(keys.entries()).sort((a,b)=>depth(a[0],this.role.integratedArms,this.role.armCels)-depth(b[0],this.role.integratedArms,this.role.armCels));
   const stride=this.assets.length*7,out=new Float32Array(count*stride),index=new Map(this.assets.map(([k],i)=>[k,i]));
   for(let i=0;i<count;i++)for(const v of rows[i]){
     const off=i*stride+index.get(v.key)*7;
     out.set([v.x,v.y,v.a,v.w,v.h,v.show,v.cel],off);
   }
   // Supply a real position on invisible lead/tail samples. A prop reveals in place as the
   // painted surface clears the sleeve, instead of flying in from (0,0).
   for(let j=0;j<this.assets.length;j++){let last=-1;for(let i=0;i<count;i++){
     const cur=i*stride+j*7;if(out[cur+5]>0){if(last<0){for(let k=0;k<i;k++)for(let c=0;c<5;c++)out[k*stride+j*7+c]=out[cur+c];}last=cur;}
     else if(last>=0)for(let c=0;c<5;c++)out[cur+c]=out[last+c];
   }}
   return out;
 }
}
root.PetMotion={Motion,legsAt,armDofs,ankleFor,geometry:partGeometry,pose:smoothPose,paths,points,rigidIDs,delta,version:1};
})(globalThis);
