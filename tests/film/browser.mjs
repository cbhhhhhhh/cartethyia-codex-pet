export async function checkFilm(evaluate,until) {
  // Page.navigate can return before the new document has loaded its scripts.
  await until("document.readyState==='complete' && typeof filmStage!=='undefined' && !!filmStage?.video && filmStage.video.readyState>=2 && pet.style.backgroundImage==='none'");
  const rest=await evaluate("filmStage.video.paused && filmStage.video.currentTime<0.08");
  await evaluate("document.querySelector('[data-op=library]').click()");
  await until("document.querySelector('#card select')?.options.length>0");
  const choices=await evaluate("document.querySelector('#card select').options.length===Object.values(clips).filter(c=>!c.system).length");
  const chosen=await evaluate("document.querySelector('#card select').options[0].value");
  await evaluate("document.querySelector('#card select').selectedIndex=0;document.querySelector('#card button').click()");
  await until("state.filmAction==="+JSON.stringify(chosen)+" && filmStage.video?.currentTime>0.35");
  const frames=await evaluate('('+(async()=>{
    const c=document.createElement("canvas");c.width=c.height=96;
    const ctx=c.getContext("2d",{willReadFrequently:true}),seen=new Set();
    for(let i=0;i<10;i++){
      await new Promise(r=>setTimeout(r,110));
      ctx.drawImage(filmStage.canvas,0,0,96,96);
      const px=ctx.getImageData(0,0,96,96).data;
      if(px[3]!==0 || px[(48*96+48)*4+3]<200)return false;
      let hash=0;for(let k=0;k<px.length;k+=12)hash=(hash*31+px[k])|0;
      seen.add(hash);
    }
    return seen.size>=7;
  }).toString()+')()');
  await evaluate("cmd('sleep')");
  await until("filmStage?.canvas.hidden && !filmStage.look.hidden && filmStage.look.style.backgroundImage!=='none' && state.gazeIndex===4");
  await evaluate("cmd('wake')");
  await until("!filmStage?.canvas.hidden && state.filmFlip && filmStage.canvas.style.transform.includes('-1')");
  const animated=await evaluate("Object.values(clips).some(c=>c.film?.gazeIndex===4)");
  if(animated)await until("clips[state.filmAction]?.film?.gazeIndex===4 && state.gazeIndex===-1 && filmStage.look.hidden && filmStage.cache.get(state.filmAction)?.video===filmStage.video && !filmStage.video.paused && filmStage.video.currentTime>0.4");
  return {neutral_hold:rest,menu:choices,transparent_moving_frames:frames,static_gaze:true,mirror:true,
          ...(animated?{animated_gaze:true}:{}),
          no_token_in_url:await evaluate("!location.hash && filmStage.video.src.startsWith('blob:')")};
}
