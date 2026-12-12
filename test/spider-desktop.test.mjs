import { test } from "node:test";
import assert from "node:assert/strict";
import { desktopLimits, overlaySize } from "../app/companion-motion.mjs";
import { sampleFlight, seatOnBar, seatOnWindow, webCorner, webFlight } from "../app/spider-desktop.mjs";

const bounds = { x: -1536, y: 90, width: 1536, height: 960 };
const area = { ...bounds, height: 912 };
const large = overlaySize(100);
const limits = desktopLimits(area, large);

test("sleep picks the nearest upper corner on the companion's monitor", () => {
  assert.deepEqual(webCorner(limits,-1320),{ x: -1536, y: 90, side: "left" });
  assert.deepEqual(webCorner(limits,-396),{ x: -172, y: 90, side: "right" });
});

test("the seat uses the actual bar edge and keeps the toes on screen", () => {
  for (const percent of [60,80,100]) {
    const size = overlaySize(percent);
    const floor = desktopLimits(area, size);
    for (const height of [0,15,48]) {
      const seat = seatOnBar(floor, { ...bounds, height: area.height+height }, size, -657);
      assert.equal(seat.y+seat.edge, floor.groundY);
      assert.ok(seat.y+size.height <= floor.groundY+height);
      assert.equal(size.height-seat.edge,Math.min(height, Math.round(size.height*.171)));
    }
  }
});

test("window seating tracks the top edge and rejects obstructed or missing ledges", () => {
  const frame = { x: -1248, y: 397, width: 510, height: 289 };
  const seat = seatOnWindow(limits,frame,large);
  assert.equal(seat.y+seat.edge,frame.y);
  assert.ok(seat.x>=frame.x && seat.x+large.width<frame.x+frame.width);
  assert.deepEqual(seatOnWindow(limits, { ...frame,x:frame.x+60,y:frame.y-23 },large),
    { ...seat, x:seat.x+60, y:seat.y-23 });
  for (const invalid of [null,area,{ ...frame,width:100 },{ ...frame,y:152 },{ ...frame,x:27 }]) {
    assert.equal(seatOnWindow(limits,invalid,large),null);
  }
});

test("web travel starts with a cast, stays in its overlay and lands exactly in both directions", () => {
  const left = { x:-1441, y:limits.maxY }, right = { x:-370, y:450 };
  for (const [from,to] of [[left,right],[right,left],[left,webCorner(limits,left.x)]]) {
    const trip = webFlight(from,to,limits,large,1000);
    const at = t=>sampleFlight(trip,1000+t*trip.duration);
    assert.equal(at(.09).x,from.x);
    assert.ok(at(.5).y<(from.y+to.y)*.5);
    for (let i=0; i<=100; i++) {
      const {view,done} = at(i/100);
      assert.equal(done,i===100);
      assert.ok(view.x>=0 && view.y>=0);
      assert.ok(view.x+view.size<=trip.bounds.width && view.y+view.size<=trip.bounds.height);
    }
    assert.equal(at(1).x,to.x);
    assert.equal(at(1).y,to.y);
  }
});

test("a long swing dips beneath the anchor before release and has no late reversal", () => {
  const from = { x:-1500, y:limits.maxY }, to = { x:-195, y:limits.maxY };
  const flight = webFlight(from, to, limits, large, 0);
  const at = t => sampleFlight(flight, t*flight.duration);
  assert.ok(at(.54).y > Math.max(at(.31).y,at(.78).y)+15);
  let x = from.x;
  for (let i=0; i<=100; i++) {
    const p = at(i/100);
    assert.ok(p.x >= x && p.y <= limits.maxY && p.y >= limits.minY);
    x = p.x;
  }
});
