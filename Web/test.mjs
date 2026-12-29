// What the shared browser test (BBCGameKit/Web/test.mjs) needs to know about this game.
export default {
  // How far Willy must walk across the cavern, which is 256 wide. It has no mouse, and F8 is the speed.
  stepRight: 8, stickRight: 8, mouse: false,
  stickAlone: true,                          // the trigger jumps
  hiRes: ['hiresMode', 'b:1'],               // the setting that keeps the Hi-Res picture
  home: ['Escape', 'Escape'],                // F11 is the demo
  titlePages: false, padKey: false, numberKeys: [],
  steady: 'webGame.game.test_set(2, 0)',     // the cavern from its start
  keysSteady: true,
  rumble: 'webGame.game.test_set(1, 5 * 256)', // he drops from the top of the cavern
  async play({ js, key, tap, state, check, sleep }) {
    const is = n => js('webGame.game.test_state(' + n + ')');
    await js(this.steady);
    const y0 = await is(8);
    await key('Space', ' ', true); await sleep(280);
    check('Space jumps', (await is(8)) < y0, y0 + ' to ' + (await is(8)));
    await key('Space', ' ', false); await sleep(1200);
    await js('webGame.game.test_set(1, 9 * 256)'); await sleep(200);
    check('collecting an item scores 100', (await state()).score >= 100, JSON.stringify(await state()));
    for (const c of '6031769') await tap('Digit' + c, c);
    check('6031769 turns the cheat on', (await is(10)) === 1);
    await tap('F6', 'F6');
    check('F6 goes on a cavern', (await is(3)) === 1);
    await js('webGame.game.test_set(0, 0)'); await js('for (let i = 0; i < 3600 && webGame.game.test_state(3) === 1; i++) webGame.step(1/60)');
    check('finishing a cavern leads to the next', (await is(3)) === 2, JSON.stringify(await state()));
    // What is felt, by how many milliseconds it lasts, while the controller is the one in use
    await js(`window.testHold = true; window.felt = []; window.pad = { index: 0, connected: true, mapping: 'standard', id: 'Test', axes: [0,0,0,0], buttons: Array.from({ length: 17 }, () => ({ value: 0 })),
      vibrationActuator: { playEffect: async (kind, e) => { felt.push(Math.round(e.duration)); } } }; navigator.getGamepads = () => [window.pad]`);
    const feel = code => js('(() => { const g = webGame.game, go = n => { for (let i = 0; i < n; i++) webGame.step(1/60); }; go(2); felt.length = 0; ' + code + ' return [...new Set(felt)]; })()');
    const stick = 'pad.axes[0] = 1; go(3); pad.axes[0] = 0; go(3); ', die = 'g.test_set(3, 0); for (let p = 0; p < 320 && g.test_state(11) !== 4; p += 7) { g.test_set(2, 0); g.test_set(1, p * 256 + (p >> 5) * 16); for (let i = 0; i < 200 && g.test_state(11) !== 4; i++) go(1); } if (g.test_state(11) !== 4) felt.push(-1);';
    let f = await feel(stick + die); check('losing a life is felt', f.includes(490) && !f.includes(-1), f.join());
    f = await feel(stick + 'g.test_set(3, 7); for (let i = 0; i < 120; i++) { g.test_set(1, 18 * 256); go(1); }'); check('and the Kong Beast falling, and landing', f.join() === '1340,390', f.join());
    f = await feel('g.game_key(124, 1, 0); go(3); g.game_key(124, 0, 0); ' + die); check('but not when he is moved by a key', f.length === 0, f.join());
    await js('navigator.getGamepads = () => []; webGame.step(1/60); webGame.step(1/60); window.testHold = false');
    await tap('Escape', 'Escape'); await sleep(300); await tap('Space', ' ');       // those were his last lives
    await js(this.steady);
    check('and a new game starts', (await state()).phase === 1 && (await state()).paused === 0, JSON.stringify(await state()));
  },
  // Every frame of the forty minutes: every cavern, played, finished and died in.
  keepGoing: `if (g.test_state(4) === 1) {
    if (i % 700 === 350) g.test_set(3, Math.floor(i / 700));
    if (i % 2900 === 1500) g.test_set(0, 0);
    if (i % 5000 === 2500) press(103);
    if (i % 30000 === 15000) press(100);
  }`,
};
