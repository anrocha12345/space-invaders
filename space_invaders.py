import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="Space Invaders", page_icon="👾", layout="wide")

GAME_HTML = r"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body {
    background: #000;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    height: 100vh;
    overflow: hidden;
    font-family: 'Courier New', monospace;
  }
  canvas { display: block; cursor: default; }
</style>
</head>
<body>
<canvas id="c"></canvas>
<script>
(function () {
  const W = 800, H = 600;
  const canvas = document.getElementById('c');
  canvas.width = W;
  canvas.height = H;
  canvas.tabIndex = 0;
  canvas.focus();
  const ctx = canvas.getContext('2d');

  // ── Constants ──────────────────────────────────────────────────────────────
  const PW = 52, PH = 32;
  const ALIEN_ROWS = 5, ALIEN_COLS = 11;
  const AW = 36, AH = 28;
  const ALIEN_PAD_X = 14, ALIEN_PAD_Y = 16;
  const ALIEN_START_X = 58, ALIEN_START_Y = 78;
  const P_SPEED = 5;
  const P_BULLET_SPD = 9;
  const A_BULLET_SPD = 3;
  const BS = 4; // shield block size

  const C_GREEN   = '#00ff41';
  const C_RED     = '#ff3333';
  const C_YELLOW  = '#ffee00';
  const C_CYAN    = '#00ffff';
  const C_WHITE   = '#ffffff';
  const C_MAGENTA = '#ff44ff';

  // ── Audio ──────────────────────────────────────────────────────────────────
  let audioCtx;
  function ac() {
    if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    return audioCtx;
  }
  function beep(freq, dur, type = 'square', vol = 0.08) {
    try {
      const ctx2 = ac(), o = ctx2.createOscillator(), g = ctx2.createGain();
      o.connect(g); g.connect(ctx2.destination);
      o.type = type; o.frequency.value = freq;
      g.gain.setValueAtTime(vol, ctx2.currentTime);
      g.gain.exponentialRampToValueAtTime(0.001, ctx2.currentTime + dur);
      o.start(ctx2.currentTime); o.stop(ctx2.currentTime + dur);
    } catch (_) {}
  }
  const sndShoot   = () => beep(640, 0.10, 'sawtooth', 0.07);
  const sndExplode = () => beep(110, 0.28, 'sawtooth', 0.13);
  const sndAlienFire = () => beep(180, 0.14, 'square',  0.05);
  const sndUFO     = () => beep(900, 0.04, 'sine',     0.04);
  function sndLevelUp() {
    [0, 120, 240].forEach((d, i) => setTimeout(() => beep(440 + i * 110, 0.12), d));
  }

  // ── State ──────────────────────────────────────────────────────────────────
  let state, score, hiScore = 0, lives, level;
  let player, pBullet;
  let aliens, alienDir, dropNeeded, aMoveTimer, aMoveInterval;
  let aBullets, aShootTimer, aShootInterval;
  let shields;
  let ufo, ufoTimer;
  let explosions, animTick;
  let keys = {};
  let lastTs = 0;

  // ── Sprites ────────────────────────────────────────────────────────────────
  function drawAlienSprite(x, y, row, frame) {
    ctx.save();
    ctx.translate(x, y);
    const w = AW, h = AH, f = frame;
    if (row === 0) {
      ctx.fillStyle = C_CYAN;
      ctx.fillRect(4, 8, w - 8, h - 12);
      ctx.fillRect(8, 4, w - 16, 8);
      ctx.fillRect(0, 12, w, 6);
      if (f === 0) {
        ctx.fillRect(2, 18, 4, 6); ctx.fillRect(w - 6, 18, 4, 6);
        ctx.fillRect(12, 18, 4, 6); ctx.fillRect(w - 16, 18, 4, 6);
      } else {
        ctx.fillRect(0, 18, 4, 6); ctx.fillRect(w - 4, 18, 4, 6);
        ctx.fillRect(10, 18, 4, 6); ctx.fillRect(w - 14, 18, 4, 6);
      }
    } else if (row <= 2) {
      ctx.fillStyle = C_YELLOW;
      ctx.fillRect(6, 0, w - 12, h - 4);
      ctx.fillRect(4, 4, 4, 4); ctx.fillRect(w - 8, 4, 4, 4);
      ctx.fillRect(10, 14, 4, 4); ctx.fillRect(w - 14, 14, 4, 4);
      if (f === 0) {
        ctx.fillRect(0, 6, 6, 10); ctx.fillRect(w - 6, 6, 6, 10);
        ctx.fillRect(2, 16, 4, 8); ctx.fillRect(w - 6, 16, 4, 8);
      } else {
        ctx.fillRect(0, 10, 6, 6); ctx.fillRect(w - 6, 10, 6, 6);
        ctx.fillRect(2, 18, 6, 6); ctx.fillRect(w - 8, 18, 6, 6);
      }
    } else {
      ctx.fillStyle = C_GREEN;
      ctx.fillRect(8, 0, w - 16, 8);
      ctx.fillRect(4, 8, w - 8, 12);
      ctx.fillRect(0, 14, w, 8);
      ctx.fillRect(14, 20, 4, 8); ctx.fillRect(w - 18, 20, 4, 8);
      if (f === 0) {
        ctx.fillRect(4, 22, 4, 6); ctx.fillRect(w - 8, 22, 4, 6);
      } else {
        ctx.fillRect(0, 22, 4, 6); ctx.fillRect(w - 4, 22, 4, 6);
      }
    }
    ctx.restore();
  }

  function drawPlayerSprite(x, y, alpha = 1) {
    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.fillStyle = C_GREEN;
    ctx.fillRect(x + 4, y + 10, PW - 8, PH - 10);
    ctx.fillRect(x + 16, y + 4, 20, 10);
    ctx.fillRect(x + PW / 2 - 2, y, 4, 10);
    ctx.fillRect(x, y + PH - 8, 8, 8);
    ctx.fillRect(x + PW - 8, y + PH - 8, 8, 8);
    ctx.restore();
  }

  function drawUFOSprite(x, y) {
    ctx.fillStyle = C_MAGENTA;
    ctx.fillRect(x + 8, y + 8, 44, 14);
    ctx.fillRect(x + 14, y + 2, 32, 10);
    ctx.fillRect(x + 18, y, 24, 4);
    ctx.fillRect(x, y + 14, 60, 8);
    [4, 14, 26, 36, 46, 54].forEach(ox => ctx.fillRect(x + ox, y + 20, 4, 4));
  }

  // ── Stars (static) ─────────────────────────────────────────────────────────
  const STARS = [];
  for (let i = 0; i < 80; i++) {
    STARS.push([
      Math.floor(Math.sin(i * 137.508) * 10000 % W + W) % W,
      Math.floor(Math.cos(i * 97.37)   * 10000 % (H - 60) + H) % (H - 60)
    ]);
  }
  function drawStars() {
    ctx.fillStyle = 'rgba(255,255,255,0.45)';
    STARS.forEach(([sx, sy]) => ctx.fillRect(sx, sy, 1, 1));
  }

  // ── Shield ─────────────────────────────────────────────────────────────────
  const SHIELD_PAT = [
    [0,0,1,1,1,1,1,1,1,0,0],
    [0,1,1,1,1,1,1,1,1,1,0],
    [1,1,1,1,1,1,1,1,1,1,1],
    [1,1,1,1,1,1,1,1,1,1,1],
    [1,1,1,1,1,1,1,1,1,1,1],
    [1,1,0,0,0,1,0,0,0,1,1],
    [1,0,0,0,0,0,0,0,0,0,1],
  ];
  function makeShield(sx, sy) {
    const blocks = [];
    for (let r = 0; r < SHIELD_PAT.length; r++)
      for (let c = 0; c < SHIELD_PAT[r].length; c++)
        if (SHIELD_PAT[r][c])
          blocks.push({ x: sx + c * BS, y: sy + r * BS, hp: 3 });
    return { blocks };
  }

  // ── Init ───────────────────────────────────────────────────────────────────
  function initGame() {
    state = 'playing';
    score = 0; lives = 3; level = 1;
    animTick = 0; explosions = [];
    pBullet = null; aBullets = [];
    ufo = null; ufoTimer = 0;
    initPlayer();
    spawnAliens();
    initShields();
    calcSpeed();
  }

  function initPlayer() {
    player = { x: W / 2 - PW / 2, y: H - 68, alive: true, deathTimer: 0 };
  }

  function spawnAliens() {
    aliens = [];
    alienDir = 1; dropNeeded = false;
    for (let r = 0; r < ALIEN_ROWS; r++)
      for (let c = 0; c < ALIEN_COLS; c++)
        aliens.push({
          x: ALIEN_START_X + c * (AW + ALIEN_PAD_X),
          y: ALIEN_START_Y + r * (AH + ALIEN_PAD_Y) + Math.min((level - 1) * 10, 80),
          row: r, col: c, alive: true, dying: false, dyingTimer: 0, frame: 0
        });
  }

  function initShields() {
    shields = [140, 305, 470, 635].map(px => makeShield(px, H - 128));
  }

  function calcSpeed() {
    const n = aliens.filter(a => a.alive).length;
    const total = ALIEN_ROWS * ALIEN_COLS;
    aMoveInterval = Math.max(55, (900 - (level - 1) * 80) * (n / total));
    aMoveTimer = 0;
    aShootInterval = Math.max(380, 1600 - (level - 1) * 120);
    aShootTimer = 0;
  }

  // ── Collision ──────────────────────────────────────────────────────────────
  function overlap(ax, ay, aw, ah, bx, by, bw, bh) {
    return ax < bx + bw && ax + aw > bx && ay < by + bh && ay + ah > by;
  }

  function hitShields(bx, by, bw, bh) {
    for (const s of shields)
      for (const b of s.blocks)
        if (b.hp > 0 && overlap(bx, by, bw, bh, b.x, b.y, BS, BS)) {
          b.hp--; return true;
        }
    return false;
  }

  // ── Update ─────────────────────────────────────────────────────────────────
  function updatePlayer() {
    if (!player.alive) {
      if (--player.deathTimer <= 0) {
        if (--lives <= 0) { state = 'gameover'; if (score > hiScore) hiScore = score; }
        else { initPlayer(); pBullet = null; aBullets = []; }
      }
      return;
    }
    if (keys['ArrowLeft']  || keys['a']) player.x = Math.max(0, player.x - P_SPEED);
    if (keys['ArrowRight'] || keys['d']) player.x = Math.min(W - PW, player.x + P_SPEED);
    if ((keys[' '] || keys['ArrowUp']) && !pBullet) {
      pBullet = { x: player.x + PW / 2, y: player.y - 8 };
      sndShoot();
      keys[' '] = false;
    }
  }

  function updatePBullet() {
    if (!pBullet) return;
    pBullet.y -= P_BULLET_SPD;
    if (pBullet.y < 0) { pBullet = null; return; }

    // Hit alien
    for (const a of aliens) {
      if (!a.alive || a.dying) continue;
      if (overlap(pBullet.x - 1, pBullet.y, 3, 10, a.x, a.y, AW, AH)) {
        a.dying = true; a.dyingTimer = 22;
        pBullet = null;
        score += [30, 20, 20, 10, 10][a.row];
        if (score > hiScore) hiScore = score;
        addExplosion(a.x + AW / 2, a.y + AH / 2, 20, C_WHITE);
        sndExplode(); calcSpeed();
        if (!aliens.some(al => al.alive)) setTimeout(nextLevel, 900);
        return;
      }
    }
    // Hit UFO
    if (ufo && overlap(pBullet.x - 1, pBullet.y, 3, 10, ufo.x, ufo.y, 60, 24)) {
      const pts = [50, 100, 150, 300][Math.random() * 4 | 0];
      score += pts; if (score > hiScore) hiScore = score;
      addExplosion(ufo.x + 30, ufo.y + 12, 30, C_MAGENTA);
      sndExplode(); ufo = null; pBullet = null; return;
    }
    // Hit shield
    if (hitShields(pBullet.x - 1, pBullet.y, 3, 10)) { pBullet = null; }
  }

  function updateAliens(dt) {
    aMoveTimer += dt;
    if (aMoveTimer < aMoveInterval) return;
    aMoveTimer = 0;
    animTick ^= 1;

    if (dropNeeded) {
      aliens.forEach(a => { if (a.alive) a.y += 22; });
      alienDir = -alienDir; dropNeeded = false;
      // Check if reached player line
      if (aliens.some(a => a.alive && a.y + AH > H - 50)) {
        state = 'gameover'; if (score > hiScore) hiScore = score; return;
      }
    } else {
      let hitEdge = false;
      aliens.forEach(a => {
        if (!a.alive) return;
        a.x += alienDir * 12;
        if (a.x < 8 || a.x + AW > W - 8) hitEdge = true;
      });
      if (hitEdge) dropNeeded = true;
    }
    aliens.forEach(a => { if (a.alive) a.frame = animTick; });
  }

  function updateAlienDying() {
    aliens.forEach(a => {
      if (a.dying && --a.dyingTimer <= 0) { a.alive = false; a.dying = false; }
    });
  }

  function updateAlienFire(dt) {
    aShootTimer += dt;
    if (aShootTimer < aShootInterval) return;
    aShootTimer = 0;
    // Bottommost alien per column shoots
    const colMap = {};
    aliens.forEach(a => {
      if (!a.alive || a.dying) return;
      if (!(a.col in colMap) || a.row > colMap[a.col].row) colMap[a.col] = a;
    });
    const shooters = Object.values(colMap);
    if (!shooters.length) return;
    const s = shooters[Math.random() * shooters.length | 0];
    aBullets.push({ x: s.x + AW / 2, y: s.y + AH });
    sndAlienFire();
  }

  function updateABullets() {
    for (let i = aBullets.length - 1; i >= 0; i--) {
      const b = aBullets[i];
      b.y += A_BULLET_SPD;
      if (b.y > H) { aBullets.splice(i, 1); continue; }
      if (player.alive && overlap(b.x - 2, b.y, 4, 8, player.x, player.y, PW, PH)) {
        aBullets.splice(i, 1);
        player.alive = false; player.deathTimer = 90;
        addExplosion(player.x + PW / 2, player.y + PH / 2, 40, C_GREEN);
        sndExplode(); continue;
      }
      if (hitShields(b.x - 2, b.y, 4, 8)) { aBullets.splice(i, 1); }
    }
  }

  function updateUFO(dt) {
    ufoTimer += dt;
    if (!ufo && ufoTimer > 14000) {
      ufoTimer = 0;
      const dir = Math.random() > 0.5 ? 1 : -1;
      ufo = { x: dir > 0 ? -62 : W + 2, y: 52, dir, speed: 1.6 };
    }
    if (ufo) {
      ufo.x += ufo.speed * ufo.dir;
      if (ufo.dir > 0 && ufo.x > W + 10) ufo = null;
      if (ufo.dir < 0 && ufo.x < -70) ufo = null;
      if (ufo && (Date.now() % 120 < 60)) sndUFO();
    }
  }

  function addExplosion(x, y, size, color) {
    explosions.push({ x, y, size, color, life: 28, maxLife: 28, angle: Math.random() * Math.PI });
  }

  function updateExplosions() {
    explosions = explosions.filter(e => --e.life > 0);
  }

  function nextLevel() {
    level++; sndLevelUp();
    pBullet = null; aBullets = [];
    spawnAliens(); initShields(); calcSpeed();
  }

  // ── Draw ───────────────────────────────────────────────────────────────────
  function drawHUD() {
    ctx.fillStyle = C_GREEN;
    ctx.fillRect(0, H - 44, W, 2);

    drawText('SCORE', 20, 22, 13, '#777', 'left');
    drawText(String(score).padStart(4, '0'), 20, 42, 20, C_WHITE, 'left');
    drawText('HI-SCORE', W / 2, 22, 13, '#777', 'center');
    drawText(String(hiScore).padStart(4, '0'), W / 2, 42, 20, C_WHITE, 'center');
    drawText(`LVL ${level}`, W - 16, 42, 17, C_YELLOW, 'right');

    // Mini lives
    drawText('LIVES', W - 150, 22, 13, '#777', 'left');
    for (let i = 0; i < lives; i++) drawPlayerSprite(W - 148 + i * 30, 28, 1);
  }

  function drawAliens() {
    for (const a of aliens) {
      if (!a.alive) continue;
      if (a.dying) {
        ctx.save();
        ctx.globalAlpha = a.dyingTimer / 22;
        ctx.fillStyle = C_WHITE;
        const cx = a.x + AW / 2, cy = a.y + AH / 2;
        for (let angle = 0; angle < Math.PI * 2; angle += Math.PI / 4) {
          ctx.fillRect(cx + Math.cos(angle) * 10 - 2, cy + Math.sin(angle) * 10 - 2, 5, 5);
        }
        ctx.fillRect(cx - 8, cy - 2, 16, 4);
        ctx.fillRect(cx - 2, cy - 8, 4, 16);
        ctx.restore();
      } else {
        drawAlienSprite(a.x, a.y, a.row, a.frame);
      }
    }
  }

  function drawBullets() {
    if (pBullet) {
      ctx.fillStyle = C_WHITE;
      ctx.fillRect(pBullet.x - 1, pBullet.y, 3, 12);
    }
    ctx.fillStyle = C_RED;
    for (const b of aBullets) {
      const zz = (b.y / 4 | 0) % 2;
      ctx.fillRect(b.x - 1 + (zz ? 2 : -2), b.y, 2, 7);
      ctx.fillRect(b.x - 1 + (zz ? -2 : 2), b.y + 5, 2, 7);
    }
  }

  function drawShields() {
    for (const s of shields)
      for (const b of s.blocks) {
        if (b.hp <= 0) continue;
        ctx.fillStyle = `rgba(0,255,65,${b.hp / 3})`;
        ctx.fillRect(b.x, b.y, BS, BS);
      }
  }

  function drawExplosions() {
    for (const e of explosions) {
      ctx.save();
      ctx.globalAlpha = e.life / e.maxLife;
      ctx.fillStyle = e.color;
      const s = e.size * (0.5 + 0.5 * e.life / e.maxLife);
      for (let i = 0; i < 8; i++) {
        const a = (i / 8) * Math.PI * 2 + e.angle;
        ctx.fillRect(e.x + Math.cos(a) * s * 0.7 - 2, e.y + Math.sin(a) * s * 0.7 - 2, 5, 5);
      }
      ctx.fillRect(e.x - s / 3, e.y - s / 3, s * 0.66, s * 0.66);
      ctx.restore();
    }
  }

  function drawPlayer() {
    if (!player.alive) {
      if (player.deathTimer > 0 && Math.floor(player.deathTimer / 5) % 2 === 0)
        drawPlayerSprite(player.x, player.y, 0.6);
      return;
    }
    drawPlayerSprite(player.x, player.y);
  }

  function drawText(text, x, y, size, color, align = 'left') {
    ctx.fillStyle = color;
    ctx.font = `bold ${size}px 'Courier New', monospace`;
    ctx.textAlign = align;
    ctx.fillText(text, x, y);
  }

  // ── Screens ────────────────────────────────────────────────────────────────
  function drawStart() {
    ctx.fillStyle = '#000'; ctx.fillRect(0, 0, W, H);
    drawStars();
    drawText('SPACE',    W / 2, 140, 74, C_GREEN,   'center');
    drawText('INVADERS', W / 2, 222, 74, C_GREEN,   'center');

    const demos = [
      { row: 0, label: '= 30 PTS', color: C_CYAN },
      { row: 2, label: '= 20 PTS', color: C_YELLOW },
      { row: 4, label: '= 10 PTS', color: C_GREEN },
    ];
    demos.forEach((d, i) => {
      drawAlienSprite(W / 2 - 140, 278 + i * 52, d.row, 0);
      drawText(d.label, W / 2 - 88, 300 + i * 52, 16, C_WHITE, 'left');
    });
    drawUFOSprite(W / 2 - 170, 438);
    drawText('= ??? PTS', W / 2 - 88, 456, 16, C_MAGENTA, 'left');

    if (Date.now() / 530 & 1)
      drawText('PRESS SPACE OR CLICK TO START', W / 2, 520, 19, C_WHITE, 'center');
    drawText(`HI-SCORE: ${String(hiScore).padStart(4,'0')}`, W / 2, 560, 15, C_YELLOW, 'center');
    drawText('← → MOVE   SPACE FIRE   P PAUSE', W / 2, 590, 13, '#555', 'center');
  }

  function drawGameOver() {
    ctx.fillStyle = 'rgba(0,0,0,0.72)'; ctx.fillRect(0, 0, W, H);
    drawText('GAME OVER', W / 2, H / 2 - 60, 58, C_RED,    'center');
    drawText(`SCORE: ${score}`,       W / 2, H / 2 - 4,  28, C_WHITE,  'center');
    drawText(`HI-SCORE: ${hiScore}`,  W / 2, H / 2 + 40, 20, C_YELLOW, 'center');
    if (Date.now() / 600 & 1)
      drawText('PRESS SPACE TO PLAY AGAIN', W / 2, H / 2 + 90, 18, C_WHITE, 'center');
  }

  function drawPaused() {
    ctx.fillStyle = 'rgba(0,0,0,0.55)'; ctx.fillRect(0, 0, W, H);
    drawText('PAUSED', W / 2, H / 2 - 20, 52, C_WHITE, 'center');
    drawText('PRESS P TO RESUME', W / 2, H / 2 + 40, 18, C_WHITE, 'center');
  }

  // ── Main loop ──────────────────────────────────────────────────────────────
  function render() {
    ctx.fillStyle = '#000'; ctx.fillRect(0, 0, W, H);
    drawStars();

    if (state === 'start') { drawStart(); return; }

    drawHUD();
    drawShields();
    drawAliens();
    if (ufo) drawUFOSprite(ufo.x, ufo.y);
    drawBullets();
    drawPlayer();
    drawExplosions();

    if (state === 'gameover') drawGameOver();
    if (state === 'paused')   drawPaused();
    if (state === 'playing') {
      ctx.fillStyle = 'rgba(255,255,255,0.2)';
      ctx.font = '11px Courier New'; ctx.textAlign = 'center';
      ctx.fillText('← → MOVE   SPACE FIRE   P PAUSE', W / 2, H - 10);
    }
  }

  function loop(ts) {
    const dt = Math.min(ts - lastTs, 100);
    lastTs = ts;

    if (state === 'playing') {
      updatePlayer();
      updatePBullet();
      updateAliens(dt);
      updateAlienDying();
      updateAlienFire(dt);
      updateABullets();
      updateUFO(dt);
      updateExplosions();
    }
    render();
    requestAnimationFrame(loop);
  }

  // ── Input ──────────────────────────────────────────────────────────────────
  function onKey(e, down) {
    keys[e.key] = down;
    if ([' ', 'ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(e.key))
      e.preventDefault();
    if (!down) return;
    if (e.key === ' ') {
      if (state === 'start' || state === 'gameover') initGame();
    }
    if (e.key === 'p' || e.key === 'P') {
      if (state === 'playing') state = 'paused';
      else if (state === 'paused') state = 'playing';
    }
  }

  window.addEventListener('keydown', e => onKey(e, true));
  window.addEventListener('keyup',   e => onKey(e, false));
  canvas.addEventListener('click', () => {
    canvas.focus();
    if (state === 'start' || state === 'gameover') initGame();
  });

  // ── Boot ───────────────────────────────────────────────────────────────────
  state = 'start';
  explosions = [];
  requestAnimationFrame(loop);
})();
</script>
</body>
</html>"""

components.html(GAME_HTML, height=636, scrolling=False)
