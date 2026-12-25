/* Shared base of a small app for several people: names, sign-in and data kept by app_base.py.
   The page loads it after app-base.js and before its own script. */
(() => {
const ko = document.documentElement.lang === 'ko';
const W = ko ? {
  offline: '서버에 연결하지 못했습니다. 잠시 뒤 다시 해 주세요.', lost: '서버와 연결이 끊겼습니다. 다시 연결하고 있습니다.',
  hello: '처음 오셨네요', helloText: '이름을 한 번만 입력하면 이 기기가 기억합니다.', name: '이름', join: '시작하기', haveCode: '다른 기기에서 이미 쓰고 있어요', code: '연결 코드', codeHint: '쓰던 기기의 내 정보나 운영자에게서 받습니다.', enter: '들어가기', waiting: '운영자가 이름을 확인하면 쓸 수 있습니다.', off: '사용이 중지된 이름입니다. 운영자에게 문의해 주세요.',
  organiserHello: '운영자로 시작합니다', me: '내 정보', makeCode: '연결 코드 만들기', codeIs: c => `연결 코드: ${c} (30분 동안 한 번만 쓸 수 있습니다)`, password: '비밀번호', passwordNew: '새 비밀번호', passwordHint: '8자 이상', passwordSet: '비밀번호를 정했습니다.', sign: '비밀번호 확인', leave: '이 기기에서 나가기', leaveAsk: '이 기기에서 나갈까요? 다시 들어오려면 연결 코드가 필요합니다.',
  people: '사람', invite: '이 주소를 받은 사람만 들어올 수 있습니다.', newInvite: '새 주소로 바꾸기', newInviteAsk: '초대 주소를 바꿀까요? 이전 주소로는 더 들어올 수 없고, 이미 들어온 사람은 그대로 씁니다.', newInviteOk: '초대 주소를 바꿨습니다.', inviteCode: '초대 코드', inviteHint: '운영자가 보낸 주소 끝의 8자리입니다.', copy: '주소 복사', copied: '복사했습니다.', confirm: '확인', rename: '이름 바꾸기', turnOff: '사용 중지', turnOn: '다시 사용', offAsk: n => `${n} 님의 사용을 중지할까요? 남긴 기록은 그대로 둡니다.`, organiser: '운영자', makeOrganiser: '운영자로 지정', dropOrganiser: '운영자 해제', reset: '비밀번호 초기화', role: '역할', isNew: '확인 대기', isOff: '중지됨', save: '저장', saved: '저장했습니다.',
  alerts: '알림 켜기', alertsOn: '알림을 켰습니다. 이 창이 열려 있는 동안 알려 드립니다.', alertsNo: '브라우저가 알림을 막고 있습니다. 창 제목의 숫자로 알려 드립니다.',
} : {
  offline: 'The server cannot be reached. Please try again in a moment.', lost: 'The connection to the server was lost. Trying again.',
  hello: 'Welcome', helloText: 'Give your name once and this device remembers it.', name: 'Name', join: 'Start', haveCode: 'I already use this on another device', code: 'Code', codeHint: 'From “My details” on your other device, or from the organiser.', enter: 'Enter', waiting: 'You can start once the organiser has confirmed your name.', off: 'This name is switched off. Ask the organiser.',
  organiserHello: 'You start as the organiser', me: 'My details', makeCode: 'Make a code', codeIs: c => `Code: ${c} (works once, for 30 minutes)`, password: 'Password', passwordNew: 'New password', passwordHint: 'At least 8 characters', passwordSet: 'Password set.', sign: 'Confirm your password', leave: 'Leave on this device', leaveAsk: 'Leave on this device? You need a code to come back.',
  people: 'People', invite: 'Only those you send this address to can join.', newInvite: 'Replace the address', newInviteAsk: 'Replace the address? The old one lets nobody in any more; those who are in stay.', newInviteOk: 'The address was replaced.', inviteCode: 'Invitation code', inviteHint: 'The last 8 characters of the address the organiser sent you.', copy: 'Copy address', copied: 'Copied.', confirm: 'Confirm', rename: 'Change name', turnOff: 'Switch off', turnOn: 'Switch on', offAsk: n => `Switch off ${n}? What they entered stays.`, organiser: 'Organiser', makeOrganiser: 'Make organiser', dropOrganiser: 'Remove as organiser', reset: 'Reset password', role: 'Role', isNew: 'waiting', isOff: 'off', save: 'Save', saved: 'Saved.',
  alerts: 'Turn on alerts', alertsOn: 'Alerts are on while this page is open.', alertsNo: 'The browser blocks alerts. The number in the tab’s title tells you instead.',
};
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
function remote({fields = [], draw: redraw, waits, every = 15}) {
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
      const n = waits ? waits(s.v) : 0;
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
    note: () => lost && el('p', {class: 'note', role: 'alert'}, W.lost),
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
      const me = s.v.me, out = el('p', {role: 'status'});
      return el('section', {class: 'card stack'}, el('h2', {}, W.me), !me.organiser && el('p', {}, me.name), (me.organiser || fields.length > 0) && form({fields: [...(me.organiser ? [{name: 'name', label: W.name, need: true, max: 40}] : []), ...fields], value: me, submit: v => s.send('me', v, W.saved)}),
        password && el('div', {class: 'row'}, button(W.passwordNew, () => s.signed(() => { dialog(W.passwordNew, d => form({fields: [{name: 'password', label: W.passwordNew, type: 'password', need: true, full: true, hint: W.passwordHint, auto: 'new-password'}], submit: async v => { await s.send('password', v, W.passwordSet); d.close(); }})); }))),
        el('div', {class: 'row'}, button(W.makeCode, async () => { out.textContent = W.codeIs((await api('code', {})).code); }), button(W.leave, async () => { if (await ask(W.leaveAsk, W.leave)) await s.send('logout'); }, 'bad')), out);
    },
    // For the organiser: the address to share, and everyone with confirm, role, switch off, code
    people() {
      const v = s.v, roles = Object.entries(v.roles), set = (p, data) => s.send('people/' + p.id, data, W.saved);
      return el('section', {class: 'card stack'}, el('h2', {}, W.people), el('p', {}, W.invite), el('div', {class: 'row'}, el('code', {}, v.share), button(W.copy, async () => { try { await navigator.clipboard.writeText(v.share); toast(W.copied); } catch { toast(v.share); } }),
          v.invite && button(W.newInvite, async () => { if (await ask(W.newInviteAsk, W.newInvite)) await s.send('invite', {}, W.newInviteOk); }, 'plain')),
        el('ul', {class: 'stack'}, v.people.map(p => el('li', {class: 'row sp'}, el('div', {}, el('b', {}, p.name), ' ', p.organiser && el('span', {class: 'tag'}, W.organiser), p.state !== 'ok' && el('span', {class: 'tag warn'}, p.state === 'new' ? W.isNew : W.isOff), el('div', {class: 'mute'}, fields.map(f => p[f.name]).filter(Boolean).join(' · '))),
          el('div', {class: 'row'}, p.state === 'new' && button(W.confirm, () => set(p, {state: 'ok'}), 'main', {'aria-label': `${W.confirm}: ${p.name}`}),
            roles.length > 1 && el('select', {'aria-label': `${W.role}: ${p.name}`, value: p.role, style: 'width:auto', onchange: e => set(p, {role: e.target.value}).catch(x => { toast(said(x)); redraw(); })}, roles.map(([k, t]) => el('option', {value: k}, t))),
            button('⋯', () => dialog(p.name, d => el('div', {class: 'row'},
              button(W.makeCode, async () => { const c = (await api('code', {person: p.id})).code; d.close(); dialog(p.name, () => [el('p', {}, W.codeIs(c)), el('code', {}, `${v.share.split('#')[0]}#code=${c}`)]); }),
              button(W.rename, () => { d.close(); dialog(W.rename, r => form({fields: [{name: 'name', label: W.name, need: true, max: 40, full: true}], value: p, submit: async v => { await set(p, v); r.close(); }})); }),
              button(p.organiser ? W.dropOrganiser : W.makeOrganiser, async () => { await set(p, {organiser: !p.organiser}); d.close(); }),
              p.has_password && button(W.reset, async () => { await set(p, {reset: true}); d.close(); }),
              p.state === 'off' ? button(W.turnOn, async () => { await set(p, {state: 'ok'}); d.close(); }) : button(W.turnOff, async () => { d.close(); if (await ask(W.offAsk(p.name), W.turnOff)) await set(p, {state: 'off'}); }, 'bad'))), 'plain', {'aria-label': p.name}))))));
    }};
  const typing = () => { const a = document.activeElement; return document.querySelector('dialog[open]') || a && a.matches('input:not([type=checkbox]):not([type=radio]),textarea,select') && a.value !== ''; };
  function shut(me) {
    const invited = kept() || (join ? join[1] : ''), asks = s.v.invite && !key && !invited;
    const enter = form({label: W.enter, fields: [{name: 'code', label: W.code, need: true, max: 20, hint: W.codeHint, full: true}], submit: async v => { await api('link', v); await s.load(); }});
    const kids = me ? [el('h2', {}, me.name), el('p', {}, me.state === 'new' ? W.waiting : W.off)]
      : [el('h2', {}, key ? W.organiserHello : W.hello), el('p', {class: 'mute'}, W.helloText), form({label: W.join, fields: [{name: 'name', label: W.name, need: true, max: 40, auto: 'name'}, ...fields, ...(asks ? [{name: 'invite', label: W.inviteCode, need: true, max: 20, hint: W.inviteHint}] : [])],
        submit: async v => { try { await api('join', key ? {...v, key: key[1]} : {invite: invited, ...v}); } catch (e) { if (e.field === 'invite') kept(''); throw e; } await s.load(); }}), el('details', {}, el('summary', {}, W.haveCode), enter)];
    const had = door; document.body.classList.add('shut'); door = el('div', {class: 'wrap door'}, el('section', {class: 'card stack'}, s.v.app.name && el('h1', {}, s.v.app.name), kids));
    if (had) had.replaceWith(door); else document.body.append(door);
  }
  return s;
}
Object.assign(window, {api, remote});
})();
