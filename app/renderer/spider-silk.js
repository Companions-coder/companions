// The web spans the desktop in screen space. It is behind the transparent
// 3D canvas, so neither the silk nor its shadow can capture a click.
export function silkLayer(layer) {
  const ctx = layer.getContext("2d");
  let lastKey = "";
  const clamp = x => Math.min(1, Math.max(0, x));

  function stroke(path, weight, opacity = 1) {
    ctx.globalAlpha = opacity;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.lineWidth = weight + 1.35;
    ctx.strokeStyle = "rgba(18,37,70,.49)";
    ctx.stroke(path);
    ctx.lineWidth = weight;
    ctx.strokeStyle = "#e5f8ff";
    ctx.stroke(path);
  }

  function line(x, y, a, b, sag = 0) {
    const path = new Path2D();
    path.moveTo(x, y);
    path.quadraticCurveTo((a+x)/2, (b+y)/2+sag, a, b);
    return path;
  }

  function cradle(size, side, progress, cast, hand, leftHand, ends) {
    if (side === "right") {
      ctx.translate(size, 0);
      ctx.scale(-1, 1);
    }
    const weight = Math.max(.82, size/184);
    // The hands shoot the two guy lines before the radial threads unfurl.
    if (cast && cast < 1 && hand && leftHand) {
      const reach = clamp(cast*2);
      for (const [p,x,y] of [[hand,.938,0],[leftHand,0,.52]]) {
        stroke(line(p.x*size,p.y*size,(p.x+(x-p.x)*reach)*size,(p.y+(y-p.y)*reach)*size,.03*size*(1-reach)),
          weight*1.26,clamp((1-cast)*3));
      }
    }
    if (progress<=0) return;
    const nodes = [[0,.53],[.064,.65],[.245,.708],[.479,.728],[.738,.705],
      [.942,.65],[.962,.425],[.965,.178],[.938,0]];
    const spokes = new Path2D();
    for (const [x,y] of nodes.slice(1,-1)) {
      spokes.addPath(line(0,0,x*size*progress,y*size*progress));
    }
    stroke(spokes,.83*weight,.57);
    for (const scale of [.17,.33,.52,.72,.90]) {
      const f = scale*size;
      const ring = new Path2D();
      ring.moveTo(0,nodes[0][1]*f);
      for (let i=1; i<nodes.length; i++) {
        const [x,y] = nodes[i], [a,b] = nodes[i-1];
        const bend = .5-Math.hypot(x-a,y-b)*.26;
        ring.quadraticCurveTo((x+a)*f*bend, (y+b)*f*bend, x*f, y*f);
      }
      stroke(ring,.71*weight,.58*clamp((progress-scale)*10));
    }
    if (ends) {
      const [a,b] = ends;
      // Tie directly to the animated 3D hammock, even while it unfurls.
      const web = new Path2D();
      web.moveTo(0,.53*size);
      web.quadraticCurveTo(.014*size,a.y*size,a.x*size,a.y*size);
      web.moveTo(b.x*size,b.y*size);
      web.quadraticCurveTo(.98*size,b.y*size,.938*size,0);
      stroke(web,weight*1.44,.97);
    }
    const support = new Path2D();
    support.moveTo(0,.53*size);
    support.bezierCurveTo(.049*size,.772*size,.688*size,.749*size,.942*size,.65*size);
    if (!ends) support.quadraticCurveTo(.985*size,.362*size,.938*size,0);
    const opacity = clamp((progress-.67)*3.1);
    stroke(support,weight*.94,opacity*(ends ? .52 : 1));
    for (const end of [.83,1]) {
      stroke(line(.942*size,.65*size,end*size,0,.047*size),.85*weight,.92*opacity);
      stroke(line(.064*size,.65*size,0,.63*size*end),.85*weight,.92*opacity);
    }
  }

  return function draw(state, fraction, hand, leftHand, ends) {
    const { flight, corner, phase } = state ?? {};
    const hang = phase === "hanging";
    const shoot = phase === "signature" && state.model === "classic";
    const active = Boolean(flight || corner || hang || shoot);
    const scale = Math.min(devicePixelRatio, 2);
    const size = flight?.size ?? innerHeight;
    const key = active ? [phase, corner, innerWidth, innerHeight, scale,
      hang ? 0 : fraction,flight?.progress].join("/") : "";
    if (lastKey === key) return;
    lastKey = key;
    layer.hidden = !active;
    if (!active) return;
    if (layer.width !== Math.round(innerWidth*scale)) layer.width = Math.round(innerWidth*scale);
    if (layer.height !== Math.round(innerHeight*scale)) layer.height = Math.round(innerHeight*scale);
    ctx.setTransform(scale,0,0,scale,0,0);
    ctx.clearRect(0,0,innerWidth,innerHeight);
    if (corner) {
      const progress = phase === "sleep_enter" ? clamp((fraction-.153)*2.33)
        : phase === "wake" ? clamp((1-fraction)*2.2) : 1;
      const cast = phase === "sleep_enter" ? clamp((fraction-.081)*3.5) : 0;
      cradle(size,corner,1-(1-progress)**2,cast,hand,leftHand,ends);
    } else if (hang) {
      const ties = new Path2D();
      for (const end of [.405,.495,.585]) ties.addPath(line(.5*size,.092*size,end*size,0,.006*size));
      ties.addPath(line(.5*size,.092*size,.5*size,.237*size));
      stroke(ties,.95);
    } else if (hand) {
      const progress = flight ? flight.progress : (fraction-.34)/.31;
      const amount = flight ? clamp(Math.min((progress-.045)*10,(.88-progress)*8))
        : clamp(Math.min(progress*6.5,(1-progress)*7));
      if (!amount) return;
      const x = (flight?.x ?? 0)+(flight?.direction < 0 ? 1-hand.x : hand.x)*size;
      const y = (flight?.y ?? 0)+hand.y*size;
      const end = flight?.anchor ?? size*.906;
      stroke(line(x,y,x+(end-x)*amount, y*(1-amount), size*.084*(1-amount)),1.32);
      if (amount === 1) {
        const tips = new Path2D();
        for (const offset of [-.083,.076]) {
          tips.addPath(line(x+(end-x)*.943,y*.057,end+size*offset,0,.012*size));
        }
        stroke(tips,.88,.85);
      }
    }
  };
}
