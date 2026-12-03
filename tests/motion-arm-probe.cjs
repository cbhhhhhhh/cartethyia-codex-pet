// Decode the arm that actually reaches the framebuffer from the chosen painted cel.
const radians=Math.PI/180;
function offset(origin,x,y,degrees) {
  const c=Math.cos(degrees*radians),s=Math.sin(degrees*radians);
  return {x:origin.x+x*c-y*s,y:origin.y+x*s+y*c};
}
module.exports=function paintedArm(rig,layer) {
  const flex=layer.cel*rig.armCels.step-rig.armCels.limit;
  const distal=rig.lower+8,b=flex*radians;
  const turn=Math.atan2(distal*Math.sin(b),rig.upper+distal*Math.cos(b))/radians;
  const centre=.5*rig.upper*Math.sin(turn*radians);
  const shoulder=offset(layer,-centre,0,layer.a);
  const angle=layer.a-turn,elbow=offset(shoulder,0,rig.upper,angle);
  return {shoulder,angle,flex,elbow,grasp:offset(elbow,0,distal,angle+flex)};
};
