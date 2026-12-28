// What the shared browser test (BBCGameKit/Web/test.mjs) needs to know about this game.
export default {
  // How far Willy must walk across the cavern, which is 256 wide. It has no mouse, and F8 is the speed.
  stepRight: 8, stickRight: 8, mouse: false,
  stickAlone: true,                          // the trigger jumps
  hiRes: ['hiresMode', 'b:1'],               // the setting that keeps the Hi-Res picture
  home: ['Escape', 'Escape'],                // F11 is the demo
  titlePages: false, rumbles: false, padKey: false, numberKeys: [],
  pauseKey: ['KeyA', 'a'],
  steady: 'webGame.game.test_set(2, 0)',     // the cavern from its start
  keysSteady: true,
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
  },
  // Every frame of the forty minutes: every cavern, played, finished and died in.
  keepGoing: `if (g.test_state(4) === 1) {
    if (i % 700 === 350) g.test_set(3, Math.floor(i / 700));
    if (i % 2900 === 1500) g.test_set(0, 0);
    if (i % 5000 === 2500) press(103);
    if (i % 30000 === 15000) press(100);
  }`,
};
