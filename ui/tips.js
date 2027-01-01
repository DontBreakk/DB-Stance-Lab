// DB Stance Lab: HOVER HELP. Rest the pointer on anything with data-tip="key" (or data-tip-text) to read what it does.
const TIPS = {
  rimSize: ['Rim size', 'How much of the tire the rim fills. A higher number means a bigger rim and a thinner sidewall. The tire’s outer size stays the same.'],
  offset: ['Rim offset', 'Slides the spokes sideways inside the rim. + brings them out, − tucks them in. The barrel and the tire stay where they are.'],
  width: ['Tire width', 'How wide the tire and rim are. It grows both ways, so about half of it shows on the outside.'],
  profile: ['Tire profile', 'How tall the tire is. More makes the whole wheel bigger, and the rim grows with it.'],
  group: ['Wheel group', 'Which wheels your changes go to: all four, the front pair or the rear pair. Press X to switch.'],
  wheels: ['Wheels', 'Pick a style here, then a wheel from the row under the car. OEM shows wheels that come stock on a car.'],
  tyres: ['Tires', 'The tire’s shape. Each one brings its own tread and sidewall. The buttons above narrow the list by use.'],
  tread: ['Tread', 'The groove pattern on the part that meets the road.'],
  wall: ['Sidewall', 'The brand lettering and ribs on the side of the tire.'],
  wheelPaint: ['Wheel paint', 'Colour and finish of the rims. A wheel has up to three paint areas. All four wheels share them.'],
  susp: ['Suspension', 'Static sits at one height. Air Lift parks low and rises to drive. Air cups stay static but can lift the front or the rear on its own.'],
  ride: ['Ride height', 'How high the body sits above the wheels. − is lower, + is higher.'],
  lift: ['Lift range', 'How far the air raises the car from its parked height when you drive.'],
  camber: ['Camber', 'How far the wheels lean. − tips the top of the wheel in, + tips it out.'],
  track: ['Track width', 'How far apart the left and right wheels sit. + pushes each wheel out toward the fender, − pulls it in.'],
  link: ['Front and rear', 'Linked: one slider moves both axles. Click to set the front and rear on their own.'],
  airUp: ['Air up', 'Shows the car at its driving height. This only changes the view, not the save.'],
  paint: ['Colours and materials', 'Every part of this car that can be painted, with its colour, finish or material.'],
  details: ['Details', 'Small painted parts: trim, engine bay, chassis, cabin and fabrics. Factory leaves a part as it came.'],
  panels: ['Panels', 'Colour single panels apart from the body.'],
  more: ['More', 'Parts of this car that fit none of the groups above.'],
  steer: ['Steering angle', 'How far the front wheels can turn. The game has two kits, 54° and 75°. They replace the car’s own angle.'],
  turned: ['Turn wheels', 'Shows the front wheels at full lock to the left, at the angle picked above. This only changes the view, not the save.'],
  see: ['See-through', 'Turns the paint to glass so you can see the shocks, control arms and driveshafts move. This only changes the view.'],
  resetStance: ['Reset stance', 'Drops the unconfirmed suspension, camber, track, steering angle, tire width, tire profile and rim offset changes.'],
  resetCar: ['Reset car', 'Drops every part change on this car that is not in the save yet.'],
  engineStage: ['Engine', 'Each stage adds torque and top speed. Only some cars have engine upgrades.'],
  transStage: ['Transmission', 'Higher levels change gear faster. Levels 2 and 3 also add a little top speed.'],
  induction: ['Induction', 'A turbo, a supercharger or a better intake: more torque.'],
  nitrous: ['Nitrous', 'Nitrous or KERS: a short push you fire yourself.'],
  driveType: ['Drive type', 'Which wheels get the power. The game has no split of its own to set: a car takes the whole handling of the most similar car, so weight, torque and top speed change too. Poor match: that car is very different.'],
  plateRear: ['Rear only', 'The game’s only plates without a front one are the smaller motorcycle ones.'],
  plateNone: ['No plate', 'Takes the plate and its frame off. Click the empty box on the car to put one back.'],
  plateMust: ['No plate', 'The game never ships this car without a plate, so it can’t be taken off here.'],
  confirm: ['Confirm', 'Adds your changes to the work order. Nothing is written until you apply the work order.'],
};
const box = document.createElement('div');
box.className = 'tip'; box.id = 'tip'; box.hidden = true; box.setAttribute('role', 'tooltip');
document.body.append(box);
let at = null, timer = 0;
export const tip = (k, extra) => ` data-tip="${k}"${extra ? ` data-tip-extra="${extra.replace(/"/g, '&quot;')}"` : ''}`;
function hide() { clearTimeout(timer); at = null; box.hidden = true; }
function show(el) {
  const t = TIPS[el.dataset.tip]; if (!t || !el.isConnected) return hide();
  box.replaceChildren(...[['b', t[0]], ['span', t[1]], ['em', el.dataset.tipExtra]].filter(x => x[1]).map(([n, s]) => Object.assign(document.createElement(n), {textContent: s})));
  box.hidden = false;
  const r = el.getBoundingClientRect(), w = box.offsetWidth, h = box.offsetHeight, gap = 8;
  const x = Math.max(gap, Math.min(innerWidth - w - gap, r.left)), y = r.top - h - gap >= gap ? r.top - h - gap : Math.min(r.bottom + gap, innerHeight - h - gap);
  box.style.left = x + 'px'; box.style.top = y + 'px';
}
document.addEventListener('mouseover', e => {
  const el = e.target.closest?.('[data-tip]');
  if (el === at) return;
  hide(); if (!el) return;
  at = el; timer = setTimeout(() => show(el), 300);
});
document.addEventListener('focusin', e => { const el = e.target.closest?.('[data-tip]'); if (el && e.target.matches(':focus-visible')) { hide(); at = el; show(el); } });
document.addEventListener('focusout', hide);
document.documentElement.addEventListener('mouseleave', hide);
for (const n of ['pointerdown', 'scroll', 'keydown', 'wheel']) document.addEventListener(n, hide, {capture: true, passive: true});
