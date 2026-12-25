/* Shared base of a small app for several people: names, sign-in and data kept by app_base.py.
   The page loads it after app-base.js and before its own script. */
(() => {
const ko = document.documentElement.lang === 'ko';
const W = ko ? {
  offline: '서버에 연결하지 못했습니다. 잠시 뒤 다시 해 주세요.', lost: '서버와 연결이 끊겼습니다. 다시 연결하고 있습니다.',
  hello: '처음 오셨네요', helloText: '이름을 한 번만 입력하면 이 기기가 기억합니다.', name: '이름', join: '시작하기', haveCode: '다른 기기에서 이미 쓰고 있어요', code: '연결 코드', codeHint: '쓰던 기기의 내 정보에서 만듭니다.', enter: '들어가기', askIn: '운영자에게 허용 요청', askInText: '쓰던 이름을 그대로 입력하면 운영자가 확인하고 들여보냅니다.', orCode: '쓰던 기기가 옆에 있으면 연결 코드로 바로 들어옵니다.', asked: (n, x) => `${n} 이름으로 들어가려고 요청했습니다. 운영자에게 번호 ${x}번을 알려 주세요. 허용하면 이 화면이 저절로 바뀝니다.`, askStop: '요청 취소', asks: (n, x) => `${josa(n, '이/가')} 다른 기기에서 들어오려고 합니다. 번호가 ${x}번인지 본인에게 확인해 주세요.`, allow: '허용', refuse: '거절', allowed: '허용했습니다.', refused: '거절했습니다.', waiting: '운영자가 이름을 확인하면 쓸 수 있습니다.', off: '사용이 중지된 이름입니다. 운영자에게 문의해 주세요.',
  organiserHello: '운영자로 시작합니다', me: '내 정보', makeCode: '연결 코드 만들기', otherPhone: '다른 기기 연결', scan: '연결할 휴대전화의 카메라로 찍거나, 그 기기에서 연결 코드를 입력하세요.', codeIs: c => `연결 코드: ${c} (30분 동안 한 번만 쓸 수 있습니다)`, qr: '이 주소의 QR 코드', password: '비밀번호', passwordNew: '새 비밀번호', passwordHint: '8자 이상', passwordSet: '비밀번호를 정했습니다.', sign: '비밀번호 확인', leave: '이 기기에서 나가기', leaveAsk: '이 기기에서 나갈까요? 다시 들어오려면 연결 코드가 필요합니다.',
  people: '사람', invite: '이 주소를 받은 사람만 들어올 수 있습니다.', newInvite: '새 주소로 바꾸기', newInviteAsk: '초대 주소를 바꿀까요? 이전 주소로는 더 들어올 수 없고, 이미 들어온 사람은 그대로 씁니다.', newInviteOk: '초대 주소를 바꿨습니다.', inviteCode: '초대 코드', inviteHint: '운영자가 보낸 주소 끝의 8자리입니다.', copy: '주소 복사', copied: '복사했습니다.', confirm: '확인', rename: '이름 바꾸기', turnOff: '사용 중지', turnOn: '다시 사용', offAsk: n => `${n} 님의 사용을 중지할까요? 남긴 기록은 그대로 둡니다.`, organiser: '운영자', makeOrganiser: '운영자로 지정', dropOrganiser: '운영자 해제', reset: '비밀번호 초기화', role: '역할', isNew: '확인 대기', isOff: '중지됨', save: '저장', saved: '저장했습니다.',
  data: '백업', dataText: '매일 한 번 이 컴퓨터에 자동으로 백업해 14일 동안 둡니다. 컴퓨터가 고장 나면 함께 잃으니 가끔 내려받아 다른 곳에 두세요.', lastCopy: t => `마지막 백업: ${t}`, noCopy: '아직 백업이 없습니다.', getCopy: '지금 내용 내려받기', older: '이전으로 되돌리기', beforeChange: '바꾸기 직전', bring: '되돌리기', bringAsk: t => `${t}의 내용으로 되돌릴까요? 그 뒤에 입력한 내용은 화면에서 사라지지만, 지금 내용도 백업해 두므로 다시 되돌릴 수 있습니다.`, brought: '되돌렸습니다.',
  chat: '채팅방 알림', chatText: '새 소식을 팀의 채팅방에 보냅니다.', chatAddress: '채팅방 주소(웹훅)', chatHint: '슬랙, 잔디, 디스코드, 팀즈의 ‘수신 웹훅’ 설정에서 만들어 붙여 넣습니다.', chatOn: '연결', chatOk: '연결했습니다. 채팅방에서 확인해 주세요.', chatIs: h => `${h}에 연결되어 있습니다.`, chatOff: '연결 해제', chatGone: '연결을 해제했습니다.',
  alerts: '알림 켜기', alertsOn: '알림을 켰습니다. 이 창이 열려 있는 동안 알려 드립니다.', alertsNo: '브라우저가 알림을 막고 있습니다. 창 제목의 숫자로 알려 드립니다.',
} : {
  offline: 'The server cannot be reached. Please try again in a moment.', lost: 'The connection to the server was lost. Trying again.',
  hello: 'Welcome', helloText: 'Give your name once and this device remembers it.', name: 'Name', join: 'Start', haveCode: 'I already use this on another device', code: 'Code', codeHint: 'Made under “My details” on your other device.', enter: 'Enter', askIn: 'Ask the organiser', askInText: 'Give the name you use, and the organiser lets you in.', orCode: 'With your other device at hand, its code lets you in at once.', asked: (n, x) => `You asked to come in as ${n}. Tell the organiser the number ${x}. This page opens by itself once you are let in.`, askStop: 'Cancel', asks: (n, x) => `${n} wants to come in on another device. Make sure with them that their number is ${x}.`, allow: 'Let in', refuse: 'Refuse', allowed: 'Let in.', refused: 'Refused.', waiting: 'You can start once the organiser has confirmed your name.', off: 'This name is switched off. Ask the organiser.',
  organiserHello: 'You start as the organiser', me: 'My details', makeCode: 'Make a code', otherPhone: 'Add another device', scan: 'Scan this with the camera of the other phone, or type the code on that device.', codeIs: c => `Code: ${c} (works once, for 30 minutes)`, qr: 'QR code of this address', password: 'Password', passwordNew: 'New password', passwordHint: 'At least 8 characters', passwordSet: 'Password set.', sign: 'Confirm your password', leave: 'Leave on this device', leaveAsk: 'Leave on this device? You need a code to come back.',
  people: 'People', invite: 'Only those you send this address to can join.', newInvite: 'Replace the address', newInviteAsk: 'Replace the address? The old one lets nobody in any more; those who are in stay.', newInviteOk: 'The address was replaced.', inviteCode: 'Invitation code', inviteHint: 'The last 8 characters of the address the organiser sent you.', copy: 'Copy address', copied: 'Copied.', confirm: 'Confirm', rename: 'Change name', turnOff: 'Switch off', turnOn: 'Switch on', offAsk: n => `Switch off ${n}? What they entered stays.`, organiser: 'Organiser', makeOrganiser: 'Make organiser', dropOrganiser: 'Remove as organiser', reset: 'Reset password', role: 'Role', isNew: 'waiting', isOff: 'off', save: 'Save', saved: 'Saved.',
  data: 'Backup', dataText: 'A copy is made on this computer every day and kept for 14 days. It is lost with the computer, so download one now and then and keep it elsewhere.', lastCopy: t => `Last copy: ${t}`, noCopy: 'There is no copy yet.', getCopy: 'Download what is here now', older: 'Go back to an earlier day', beforeChange: 'just before a change', bring: 'Go back', bringAsk: t => `Go back to ${t}? What was entered since then leaves the screen, but it is copied first, so you can return to it.`, brought: 'Went back.',
  chat: 'Messages to a chat room', chatText: 'News goes to your team’s chat room.', chatAddress: 'Address of the chat room (webhook)', chatHint: 'Made under “incoming webhook” in Slack, Discord, Teams or Google Chat.', chatOn: 'Connect', chatOk: 'Connected. Look for the message in the chat room.', chatIs: h => `Connected to ${h}.`, chatOff: 'Disconnect', chatGone: 'Disconnected.',
  alerts: 'Turn on alerts', alertsOn: 'Alerts are on while this page is open.', alertsNo: 'The browser blocks alerts. The number in the tab’s title tells you instead.',
};
/* qr('https://…') is the QR code as rows of 0 and 1: byte mode, level L, up to 271 bytes; qrImage(text) is its picture. */
function qr(text) {
  const bytes = [...new TextEncoder().encode(text)], ecc = [0, 7, 10, 15, 20, 26, 18, 20, 24, 30, 18], blocks = [0, 1, 1, 1, 1, 1, 2, 2, 2, 2, 4];
  const raw = v => { const a = v < 2 ? 0 : (v / 7 | 0) + 2; return ((16 * v + 128) * v + 64 - (a ? (25 * a - 10) * a - 55 : 0) - (v > 6 ? 36 : 0)) >> 3; };
  let v = 1; while (v < 11 && 4 + (v > 9 ? 16 : 8) + 8 * bytes.length > 8 * (raw(v) - ecc[v] * blocks[v])) v++;
  if (v > 10) return null;
  const room = raw(v) - ecc[v] * blocks[v], bits = [], put = (x, n) => { while (n--) bits.push(x >> n & 1); };
  put(4, 4); put(bytes.length, v > 9 ? 16 : 8); bytes.forEach(b => put(b, 8)); put(0, Math.min(4, 8 * room - bits.length)); while (bits.length % 8) bits.push(0);
  for (let i = 0; bits.length < 8 * room; i++) put(i % 2 ? 17 : 236, 8);
  const words = Array.from({length: room}, (_, i) => parseInt(bits.slice(8 * i, 8 * i + 8).join(''), 2));
  const times = (a, b) => { let r = 0; for (let i = 7; i >= 0; i--) r = r << 1 ^ (r >> 7) * 285 ^ (b >> i & 1) * a; return r; };
  const divisor = Array(ecc[v]).fill(0); divisor[ecc[v] - 1] = 1;
  for (let i = 0, root = 1; i < ecc[v]; i++, root = times(root, 2)) for (let j = 0; j < ecc[v]; j++) divisor[j] = times(divisor[j], root) ^ (divisor[j + 1] || 0);
  const parts = []; let from = 0;
  for (let i = 0; i < blocks[v]; i++) {
    const long = i >= blocks[v] - raw(v) % blocks[v] ? 1 : 0, data = words.slice(from, from += (raw(v) / blocks[v] | 0) - ecc[v] + long), rest = Array(ecc[v]).fill(0);
    for (const b of data) { const k = b ^ rest.shift(); rest.push(0); divisor.forEach((d, j) => { rest[j] ^= times(d, k); }); }
    parts.push({data, rest});
  }
  const all = [], most = Math.max(...parts.map(p => p.data.length));
  for (let i = 0; i < most; i++) for (const p of parts) if (i < p.data.length) all.push(p.data[i]);
  for (let i = 0; i < ecc[v]; i++) for (const p of parts) all.push(p.rest[i]);
  const size = 17 + 4 * v, m = Array.from({length: size}, () => Array(size).fill(0)), fixed = m.map(r => r.slice());
  const set = (x, y, on) => { if (x >= 0 && y >= 0 && x < size && y < size) { m[y][x] = on ? 1 : 0; fixed[y][x] = 1; } };
  for (let i = 0; i < size; i++) { set(6, i, i % 2 === 0); set(i, 6, i % 2 === 0); }
  for (const [cx, cy] of [[3, 3], [size - 4, 3], [3, size - 4]]) for (let dy = -4; dy < 5; dy++) for (let dx = -4; dx < 5; dx++) { const d = Math.max(Math.abs(dx), Math.abs(dy)); set(cx + dx, cy + dy, d !== 2 && d !== 4); }
  const count = v < 2 ? 0 : (v / 7 | 0) + 2, step = Math.ceil((4 * v + 4) / (2 * count - 2)) * 2, at = count ? [6, ...Array.from({length: count - 1}, (_, i) => size - 7 - (count - 2 - i) * step)] : [];
  at.forEach((x, i) => at.forEach((y, j) => { if (!(i === 0 && j === 0 || i === 0 && j === count - 1 || i === count - 1 && j === 0)) for (let dy = -2; dy < 3; dy++) for (let dx = -2; dx < 3; dx++) set(x + dx, y + dy, Math.max(Math.abs(dx), Math.abs(dy)) !== 1); }));
  const format = mask => { let r = 8 | mask; for (let i = 0; i < 10; i++) r = r << 1 ^ (r >> 9) * 0x537; const f = ((8 | mask) << 10 | r) ^ 0x5412, b = i => f >> i & 1;
    for (let i = 0; i < 6; i++) set(8, i, b(i)); set(8, 7, b(6)); set(8, 8, b(7)); set(7, 8, b(8)); for (let i = 9; i < 15; i++) set(14 - i, 8, b(i));
    for (let i = 0; i < 8; i++) set(size - 1 - i, 8, b(i)); for (let i = 8; i < 15; i++) set(8, size - 15 + i, b(i)); set(8, size - 8, 1); };
  format(0);
  if (v > 6) { let r = v; for (let i = 0; i < 12; i++) r = r << 1 ^ (r >> 11) * 0x1F25; const f = v << 12 | r; for (let i = 0; i < 18; i++) { const a = size - 11 + i % 3, b = i / 3 | 0; set(a, b, f >> i & 1); set(b, a, f >> i & 1); } }
  let n = 0;
  for (let right = size - 1; right > 0; right -= 2) { if (right === 6) right = 5; for (let k = 0; k < size; k++) for (let j = 0; j < 2; j++) { const x = right - j, y = (right + 1 & 2) === 0 ? size - 1 - k : k; if (!fixed[y][x] && n < 8 * all.length) { m[y][x] = all[n >> 3] >> 7 - (n & 7) & 1; n++; } } }
  const masks = [(x, y) => (x + y) % 2, (x, y) => y % 2, x => x % 3, (x, y) => (x + y) % 3, (x, y) => ((x / 3 | 0) + (y / 2 | 0)) % 2, (x, y) => x * y % 2 + x * y % 3, (x, y) => (x * y % 2 + x * y % 3) % 2, (x, y) => ((x + y) % 2 + x * y % 3) % 2];
  let best = null, least = Infinity;
  for (let k = 0; k < 8; k++) {
    format(k); const t = m.map((r, y) => r.map((c, x) => fixed[y][x] ? c : c ^ (masks[k](x, y) === 0 ? 1 : 0))); let bad = 0;
    for (const lines of [t, t[0].map((_, x) => t.map(r => r[x]))]) for (const l of lines) { const w = l.join(''); for (const run of w.match(/0{5,}|1{5,}/g) || []) bad += run.length - 2; bad += 40 * (w.match(/(?=00001011101|10111010000)/g) || []).length; }
    for (let y = 1; y < size; y++) for (let x = 1; x < size; x++) if (t[y][x] === t[y - 1][x] && t[y][x] === t[y][x - 1] && t[y][x] === t[y - 1][x - 1]) bad += 3;
    bad += 10 * Math.floor(Math.abs(20 * t.flat().reduce((a, b) => a + b, 0) - 10 * size * size) / (size * size));
    if (bad < least) { least = bad; best = t; }
  }
  return best;
}
const qrImage = text => { const m = qr(text), n = m && m.length + 8; return m && el('img', {class: 'qr', alt: W.qr, src: 'data:image/svg+xml,' + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${n} ${n}" shape-rendering="crispEdges"><path fill="#fff" d="M0 0h${n}v${n}H0z"/><path d="${m.flatMap((r, y) => r.map((c, x) => c ? `M${x + 4} ${y + 4}h1v1h-1z` : '')).join('')}"/></svg>`)}); };
async function api(path, data) {
  let r, out;
  try {
    r = await fetch('/api/' + path, data ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data)} : {});
    out = await r.json();
  } catch { throw {message: W.offline, offline: true}; }
  if (!r.ok) throw {message: out.error, field: out.field, status: r.status};
  return out;
}
/* const s = remote({fields, draw, count}); await s.start(); s.v is GET /api/state; await s.send(path, data, 'message') writes, loads and draws again. */
function remote({fields = [], draw: redraw, waits, look, every = 15}) {
  const key = location.hash.match(/#key=([\w-]+)/), code = location.hash.match(/#code=([\w-]+)/);
  const join = location.hash.match(/#join=(\w+)/), kept = v => { try { return v === undefined ? sessionStorage.getItem('join') || '' : sessionStorage.setItem('join', v); } catch { return ''; } };
  if (join) kept(join[1]);
  if (key || code || join) history.replaceState(null, '', location.pathname);
  let door = null, lost = false, before = null;
  form.size = 1280;
  const s = {v: null, frame: null,
    async load() {
      s.v = await api('state'); lost = false;
      if (!/^(127\.|localhost$|\[)/.test(location.hostname)) s.v.share = location.origin + '/';
      if (typeof s.v.invite === 'string') s.v.share += '#join=' + s.v.invite;
      const me = s.v.me, inside = me && me.state === 'ok';
      if (!inside) { shut(me); return; }
      if (door) { door.remove(); door = null; document.body.classList.remove('shut'); }
      const n = (waits ? waits(s.v) : 0) + (s.v.asks || []).length;
      if (s.frame) s.frame.mark = n;
      if (before != null && n > before && document.hidden && self.Notification && Notification.permission === 'granted') try { new Notification(s.frame ? s.frame.title : document.title, {body: String(n)}); } catch {}
      before = n; redraw();
    },
    async send(path, data = {}, words) { const out = await api(path, data); await s.load(); if (words) toast(words); return out; },
    async start() {
      try {
        s.v = await api('state');
        if (key && s.v.me && !s.v.me.organiser) { await api('claim', {key: key[1]}); toast(W.organiserHello); }
        if (code) await api('link', {code: code[1]});
        await s.load();
      } catch (e) { toast(said(e)); if (s.v) await s.load().catch(() => {}); }
      let busy = false;
      setInterval(async () => {
        if (busy) return; busy = true;
        try { const {version} = await api('version'); if (lost || !s.v || version !== s.v.version && !typing()) await s.load(); }
        catch (e) { if (e.offline && !lost) { lost = true; if (s.v && !door) redraw(); } } finally { busy = false; }
      }, every * 1000);
    },
    note: () => [lost && el('p', {class: 'note', role: 'alert'}, W.lost), s.v && (s.v.asks || []).map(a => el('div', {class: 'note row sp'}, W.asks(a.name, a.number), el('div', {class: 'row'},
      button(W.allow, () => s.send('asks/' + a.id, {ok: true}, W.allowed), 'main', {'aria-label': `${W.allow}: ${a.name}`}), button(W.refuse, () => s.send('asks/' + a.id, {ok: false}, W.refused), '', {'aria-label': `${W.refuse}: ${a.name}`}))))],
    alerts: () => self.Notification && Notification.permission === 'default' && button(W.alerts, async () => { const ok = await Notification.requestPermission() === 'granted'; redraw(); toast(ok ? W.alertsOn : W.alertsNo); }),
    // Asks for the password when the route needs one: await s.signed(() => s.send(...))
    async signed(work) {
      const me = s.v.me;
      if (!me.signed) {
        const fresh = !me.has_password;
        const ok = await new Promise(done => { let yes = false; dialog(fresh ? W.passwordNew : W.sign, d => form({label: fresh ? W.save : W.enter, fields: [{name: 'password', label: W.password, type: 'password', need: true, full: true, hint: fresh ? W.passwordHint : '', auto: fresh ? 'new-password' : 'current-password'}],
          submit: async v => { await api(fresh ? 'password' : 'login', v); yes = true; d.close(); }}), {closed: () => done(yes)}); });
        if (!ok) return; s.v.me.signed = true;
      }
      return work();
    },
    // My name, another device, password, leave
    mine({password = false} = {}) {
      const me = s.v.me;
      return el('section', {class: 'card stack'}, el('h2', {}, W.me), !me.organiser && el('p', {}, me.name), (me.organiser || fields.length > 0) && form({fields: [...(me.organiser ? [{name: 'name', label: W.name, need: true, max: 40}] : []), ...fields], value: me, submit: v => s.send('me', v, W.saved)}),
        password && el('div', {class: 'row'}, button(W.passwordNew, () => s.signed(() => { dialog(W.passwordNew, d => form({fields: [{name: 'password', label: W.passwordNew, type: 'password', need: true, full: true, hint: W.passwordHint, auto: 'new-password'}], submit: async v => { await s.send('password', v, W.passwordSet); d.close(); }})); }))),
        el('div', {class: 'row'}, button(W.otherPhone, async () => s.codeFor(W.otherPhone, (await api('code', {})).code)), button(W.leave, async () => { if (await ask(W.leaveAsk, W.leave)) await s.send('logout'); }, 'bad')));
    },
    codeFor(title, code) { const to = `${s.v.share.split('#')[0]}#code=${code}`, near = /^https?:\/\/(127\.|localhost)/.test(to); dialog(title, () => [!near && el('p', {}, W.scan), !near && qrImage(to), el('p', {}, W.codeIs(code)), !near && el('code', {}, to)]); },
    // For the organiser: the address to share, and everyone with confirm, role, switch off, code
    people() {
      const v = s.v, roles = Object.entries(v.roles), set = (p, data) => s.send('people/' + p.id, data, W.saved);
      return el('section', {class: 'card stack'}, el('h2', {}, W.people), el('p', {}, W.invite), !/^https?:\/\/(127\.|localhost)/.test(v.share) && qrImage(v.share), el('div', {class: 'row'}, el('code', {}, v.share), button(W.copy, async () => { try { await navigator.clipboard.writeText(v.share); toast(W.copied); } catch { toast(v.share); } }),
          v.invite && button(W.newInvite, async () => { if (await ask(W.newInviteAsk, W.newInvite)) await s.send('invite', {}, W.newInviteOk); }, 'plain')),
        el('ul', {class: 'stack'}, v.people.map(p => el('li', {class: 'row sp'}, el('div', {}, el('b', {}, p.name), ' ', p.organiser && el('span', {class: 'tag'}, W.organiser), p.state !== 'ok' && el('span', {class: 'tag warn'}, p.state === 'new' ? W.isNew : W.isOff), el('div', {class: 'mute'}, fields.map(f => p[f.name]).filter(Boolean).join(' · '))),
          el('div', {class: 'row'}, p.state === 'new' && button(W.confirm, () => set(p, {state: 'ok'}), 'main', {'aria-label': `${W.confirm}: ${p.name}`}),
            roles.length > 1 && el('select', {'aria-label': `${W.role}: ${p.name}`, value: p.role, style: 'width:auto', onchange: e => set(p, {role: e.target.value}).catch(x => { toast(said(x)); redraw(); })}, roles.map(([k, t]) => el('option', {value: k}, t))),
            button('⋯', () => dialog(p.name, d => el('div', {class: 'row'},
              button(W.makeCode, async () => { const c = (await api('code', {person: p.id})).code; d.close(); s.codeFor(p.name, c); }),
              button(W.rename, () => { d.close(); dialog(W.rename, r => form({fields: [{name: 'name', label: W.name, need: true, max: 40, full: true}], value: p, submit: async v => { await set(p, v); r.close(); }})); }),
              button(p.organiser ? W.dropOrganiser : W.makeOrganiser, async () => { await set(p, {organiser: !p.organiser}); d.close(); }),
              p.has_password && button(W.reset, async () => { await set(p, {reset: true}); d.close(); }),
              p.state === 'off' ? button(W.turnOn, async () => { await set(p, {state: 'ok'}); d.close(); }) : button(W.turnOff, async () => { d.close(); if (await ask(W.offAsk(p.name), W.turnOff)) await set(p, {state: 'off'}); }, 'bad'))), 'plain', {'aria-label': p.name}))))));
    },
    // For the organiser: the copy of each day and, with chat: true, the chat room that hears what the server tells
    care({chat = false} = {}) {
      const v = s.v, safe = work => v.me.has_password ? s.signed(work) : work(), all = v.backups || [];
      return el('section', {class: 'card stack'}, el('h2', {}, W.data), el('p', {class: 'mute'}, W.dataText), v.backup_trouble && el('p', {class: 'note', role: 'alert'}, v.backup_trouble), el('p', {}, all.length ? W.lastCopy(showTime(all[0].at)) : W.noCopy),
        el('div', {class: 'row'}, button(W.getCopy, () => safe(() => el('a', {href: '/api/backup', download: ''}).click())),
          all.length > 0 && button(W.older, () => dialog(W.older, d => el('ul', {class: 'list'}, all.map(b => { const t = showTime(b.at); return el('li', {}, el('div', {class: 'grow'}, t, ' ', b.name.includes('-before-') && el('span', {class: 'tag'}, W.beforeChange)),
            button(W.bring, async () => { d.close(); if (await ask(W.bringAsk(t), W.bring)) await safe(() => s.send('bring-back', {name: b.name}, W.brought)); }, '', {'aria-label': `${W.bring}: ${t}`})); }))))),
        chat && [el('h2', {}, W.chat), v.chat ? el('div', {class: 'row sp'}, W.chatIs(v.chat), button(W.chatOff, () => s.send('chat', {address: ''}, W.chatGone)))
          : [el('p', {class: 'mute'}, W.chatText), form({label: W.chatOn, fields: [{name: 'address', label: W.chatAddress, need: true, max: 500, hint: W.chatHint, full: true}], submit: x => s.send('chat', x, W.chatOk)})]]);
    }};
  const typing = () => { const a = document.activeElement; return document.querySelector('dialog[open]') || a && a.matches('input:not([type=checkbox]):not([type=radio]),textarea,select') && a.value !== ''; };
  function shut(me) {
    const invited = kept() || (join ? join[1] : ''), asks = s.v.invite && !key && !invited;
    const code = asks ? [{name: 'invite', label: W.inviteCode, need: true, max: 20, hint: W.inviteHint, full: true}] : [], invite = async (path, v) => { try { await api(path, key && path === 'join' ? {...v, key: key[1]} : {invite: invited, ...v}); } catch (e) { if (e.field === 'invite') kept(''); throw e; } await s.load(); };
    const again = form({label: W.askIn, fields: [{name: 'name', label: W.name, need: true, max: 40, full: true}, ...code], submit: v => invite('ask', v)});
    const enter = form({label: W.enter, fields: [{name: 'code', label: W.code, need: true, max: 20, hint: W.codeHint, full: true}], submit: async v => { await api('link', v); await s.load(); }});
    const other = el('details', {}, el('summary', {}, W.haveCode), el('div', {class: 'stack', style: 'margin-top:12px'}, el('p', {class: 'mute'}, W.askInText), again, el('p', {class: 'mute'}, W.orCode), enter));
    const kids = me ? [el('h2', {}, me.name), el('p', {}, me.state === 'new' ? W.waiting : W.off)]
      : s.v.asked ? [el('p', {class: 'note', role: 'status'}, W.asked(s.v.asked.name, s.v.asked.number)), el('div', {class: 'row'}, button(W.askStop, () => s.send('logout')))]
      : [el('h2', {}, key ? W.organiserHello : W.hello), el('p', {class: 'mute'}, W.helloText), form({label: W.join, fields: [{name: 'name', label: W.name, need: true, max: 40, auto: 'name'}, ...fields, ...code],
        submit: async v => { try { await invite('join', v); } catch (e) { if (e.status === 409 && e.field === 'name') { other.open = true; again.querySelector('[name=name]').value = v.name; } throw e; } }}), other];
    const had = door; document.body.classList.add('shut'); door = el('div', {class: 'wrap door'}, el('section', {class: 'card stack'}, s.v.app.name && el('h1', {}, s.v.app.name), !me && look && look(s.v), kids));
    if (had) had.replaceWith(door); else document.body.append(door);
  }
  return s;
}
Object.assign(window, {api, remote, qr, qrImage});
})();
