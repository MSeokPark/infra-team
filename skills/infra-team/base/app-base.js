/* Shared base of a small app: elements, forms, dialogs, messages, storage with undo, and the link to app_base.py.
   The page loads this file before its own script and uses what the last lines hand out. */
(() => {
const ko = document.documentElement.lang === 'ko';
const W = ko ? {
  need: '입력해 주세요.', pick: '골라 주세요.', number: '숫자를 입력해 주세요.', whole: '정수를 입력해 주세요.', range: (a, b) => b == null ? `${a} 이상이어야 합니다.` : a == null ? `${b} 이하여야 합니다.` : `${a}부터 ${b}까지입니다.`,
  date: '날짜를 끝까지 입력해 주세요.', save: '저장', cancel: '취소', close: '닫기', undo: '실행 취소', redo: '다시 실행', undone: '되돌렸습니다.', redone: '다시 실행했습니다.', other: '새로 추가…', otherName: '새 이름',
  full: '저장하지 못했습니다. 이 브라우저의 저장 공간이 가득 찼습니다. 백업을 받은 뒤 사진이나 오래된 항목을 지워 주세요.', memory: '이 브라우저가 저장을 막고 있어, 창을 닫으면 내용이 사라집니다. 닫기 전에 백업을 받아 주세요.',
  broken: '저장된 내용을 읽을 수 없어 따로 보관하고 새로 시작했습니다.', brokenGet: '보관한 내용 내려받기', backup: '백업과 복원', backupText: '내용은 이 브라우저에만 저장됩니다. 브라우저 데이터를 지우면 함께 사라집니다.', last: d => `마지막 백업: ${d}`, never: '아직 백업이 없습니다.',
  get: '백업 받기', put: '백업 복원', putAsk: '지금 내용을 백업 파일의 내용으로 바꿀까요? 실행 취소로 되돌릴 수 있습니다.', notBackup: '이 앱의 백업 파일이 아닙니다. 바뀐 것은 없습니다.', restored: '백업을 복원했습니다.', clear: '모두 지우기', clearAsk: '모든 내용을 지울까요? 창을 닫기 전에는 되돌릴 수 있습니다.', cleared: '모두 지웠습니다.',
  offline: '서버에 연결하지 못했습니다. 잠시 뒤 다시 해 주세요.', lost: '서버와 연결이 끊겼습니다. 다시 연결하고 있습니다.', wrong: '문제가 생겼습니다. 화면을 새로 고쳐 주세요.', picture: '사진을 읽지 못했습니다. JPG나 PNG 파일을 골라 주세요.', drop: '사진 빼기',
  hello: '처음 오셨네요', helloText: '이름을 한 번만 입력하면 이 기기가 기억합니다.', name: '이름', join: '시작하기', haveCode: '다른 기기에서 이미 쓰고 있어요', code: '연결 코드', codeHint: '쓰던 기기의 내 정보나 운영자에게서 받습니다.', enter: '들어가기', waiting: '운영자가 이름을 확인하면 쓸 수 있습니다.', off: '사용이 중지된 이름입니다. 운영자에게 문의해 주세요.',
  organiserHello: '운영자로 시작합니다', me: '내 정보', other2: '다른 기기 연결', makeCode: '연결 코드 만들기', codeIs: c => `연결 코드: ${c} (30분 동안 한 번만 쓸 수 있습니다)`, password: '비밀번호', passwordNew: '새 비밀번호', passwordHint: '8자 이상', passwordSet: '비밀번호를 정했습니다.', sign: '비밀번호 확인', leave: '이 기기에서 나가기', leaveAsk: '이 기기에서 나갈까요? 다시 들어오려면 연결 코드가 필요합니다.',
  people: '사람', invite: '이 주소를 보내면 함께 쓸 수 있습니다.', copy: '주소 복사', copied: '복사했습니다.', confirm: '확인', turnOff: '사용 중지', turnOn: '다시 사용', offAsk: n => `${n} 님의 사용을 중지할까요? 남긴 기록은 그대로 둡니다.`, organiser: '운영자', makeOrganiser: '운영자로 지정', dropOrganiser: '운영자 해제', reset: '비밀번호 초기화', role: '역할', isNew: '확인 대기', isOff: '중지됨', saved: '저장했습니다.',
  just: '방금', min: n => `${n}분 전`, hour: n => `${n}시간 전`, day: n => `${n}일 전`, alerts: '알림 켜기', alertsOn: '알림을 켰습니다. 이 창이 열려 있는 동안 알려 드립니다.', alertsNo: '브라우저가 알림을 막고 있습니다. 창 제목의 숫자로 알려 드립니다.',
} : {
  need: 'Please fill this in.', pick: 'Please choose one.', number: 'Please enter a number.', whole: 'Please enter a whole number.', range: (a, b) => b == null ? `At least ${a}.` : a == null ? `At most ${b}.` : `From ${a} to ${b}.`,
  date: 'Please enter a full date.', save: 'Save', cancel: 'Cancel', close: 'Close', undo: 'Undo', redo: 'Redo', undone: 'Change undone.', redone: 'Change redone.', other: 'Add new…', otherName: 'New name',
  full: 'Not saved: this browser’s storage is full. Save a backup, then remove some pictures or old entries.', memory: 'This browser does not allow saving, so everything is lost when the page closes. Save a backup before you close it.',
  broken: 'The saved data could not be read. It was set aside and a new start was made.', brokenGet: 'Download what was set aside', backup: 'Backup', backupText: 'Everything is kept only in this browser. Clearing the browser’s data erases it.', last: d => `Last backup: ${d}`, never: 'There is no backup yet.',
  get: 'Save a backup', put: 'Restore a backup', putAsk: 'Replace what is here with the backup file? You can undo it.', notBackup: 'This file is not a backup of this app. Nothing was changed.', restored: 'Backup restored.', clear: 'Clear everything', clearAsk: 'Remove everything? You can undo it until the page closes.', cleared: 'Everything was cleared.',
  offline: 'The server cannot be reached. Please try again in a moment.', lost: 'The connection to the server was lost. Trying again.', wrong: 'Something went wrong. Please reload the page.', picture: 'This picture could not be read. Please choose a JPG or PNG file.', drop: 'Remove picture',
  hello: 'Welcome', helloText: 'Give your name once and this device remembers it.', name: 'Name', join: 'Start', haveCode: 'I already use this on another device', code: 'Code', codeHint: 'From “My details” on your other device, or from the organiser.', enter: 'Enter', waiting: 'You can start once the organiser has confirmed your name.', off: 'This name is switched off. Ask the organiser.',
  organiserHello: 'You start as the organiser', me: 'My details', other2: 'Use another device', makeCode: 'Make a code', codeIs: c => `Code: ${c} (works once, for 30 minutes)`, password: 'Password', passwordNew: 'New password', passwordHint: 'At least 8 characters', passwordSet: 'Password set.', sign: 'Confirm your password', leave: 'Leave on this device', leaveAsk: 'Leave on this device? You need a code to come back.',
  people: 'People', invite: 'Send this address to those who should take part.', copy: 'Copy address', copied: 'Copied.', confirm: 'Confirm', turnOff: 'Switch off', turnOn: 'Switch on', offAsk: n => `Switch off ${n}? What they entered stays.`, organiser: 'Organiser', makeOrganiser: 'Make organiser', dropOrganiser: 'Remove as organiser', reset: 'Reset password', role: 'Role', isNew: 'waiting', isOff: 'off', saved: 'Saved.',
  just: 'just now', min: n => `${n} min ago`, hour: n => `${n} h ago`, day: n => `${n} d ago`, alerts: 'Turn on alerts', alertsOn: 'Alerts are on while this page is open.', alertsNo: 'The browser blocks alerts. The number in the tab’s title tells you instead.',
};
const $ = q => document.querySelector(q);
let count = 0;

function el(tag, props, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith('on')) n.addEventListener(k.slice(2), v);
    else if (k === 'class') n.className = v;
    else if (k === 'value') n.value = v;
    else n.setAttribute(k, v === true ? '' : v);
  }
  n.append(...kids.flat(9).filter(x => x != null && x !== false && x !== ''));
  if (tag === 'select' && props && props.value != null) n.value = props.value;
  return n;
}
// A button that waits for its work and shows why it failed.
const button = (label, work, kind, more) => {
  const b = el('button', {type: 'button', class: kind, 'data-k': label, ...more}, label);
  b.addEventListener('click', async () => {
    if (!work) return;
    b.disabled = true;
    try { await work(); } catch (e) { toast(said(e)); } finally { b.disabled = false; }
  });
  return b;
};
const said = e => { if (e instanceof Error || !e || !e.message) { console.error(e); return W.wrong; } return e.message; };

// Put new content in a place and keep the keyboard where it was.
function draw(place, ...kids) {
  const at = document.activeElement, inside = place.contains(at) && at !== place, id = inside && at.id, k = inside && at.dataset.k;
  const nth = k ? [...place.querySelectorAll(`[data-k="${CSS.escape(k)}"]`)].indexOf(at) : 0;
  const from = inside && 'selectionStart' in at && at.type !== 'number' ? at.selectionStart : null;
  place.replaceChildren(...kids.flat(9).filter(x => x != null && x !== false && x !== ''));
  const to = id && document.getElementById(id) || k && (all => all[Math.min(nth, all.length - 1)])([...place.querySelectorAll(`[data-k="${CSS.escape(k)}"]`)]);
  if (to) { to.focus({preventScroll: true}); if (from != null) try { to.setSelectionRange(from, from); } catch {} }
}

// ----- messages and dialogs: the message place belongs to the base and is never redrawn by the product -----
const place = el('div', {class: 'say', hidden: true}, el('span', {role: 'status'}), el('button', {type: 'button'}, W.undo));
let timer;
function toast(words, undo) {
  const open = [...document.querySelectorAll('dialog[open]')].pop();
  (open || document.body).append(place);
  const [text, back] = place.children;
  text.textContent = words; back.hidden = !undo; back.onclick = () => { place.hidden = true; undo(); };
  place.hidden = false;
  clearTimeout(timer); timer = setTimeout(() => { place.hidden = true; }, undo ? 9000 : 5000);
}
// dialog('Title', d => [nodes]) -> {close, redraw, node}; the content is drawn again by d.redraw().
function dialog(title, content, {closed} = {}) {
  const id = 'd' + ++count, body = el('div', {class: 'stack'});
  const node = el('dialog', {'aria-labelledby': id}, el('header', {}, el('h2', {id}, title), el('button', {type: 'button', class: 'plain', onclick: () => node.close()}, W.close)), body);
  const d = {node, close: () => node.close(), redraw: () => draw(body, content(d))};
  node.addEventListener('close', () => { if (node.contains(place)) document.body.append(place); node.remove(); if (closed) closed(); });
  document.body.append(node); d.redraw(); node.showModal();
  const first = body.querySelector('input:not([type=hidden]),select,textarea,button');
  if (first) first.focus();
  return d;
}
// await ask('Delete it?', 'Delete') -> true or false
const ask = (words, yes, bad = true) => new Promise(done => {
  let answer = false;
  dialog(words, d => el('div', {class: 'row'}, button(yes, () => { answer = true; d.close(); }, bad ? 'bad' : 'main'), button(W.cancel, d.close)), {closed: () => done(answer)});
});

// ----- forms -----
/* form({fields:[{name,label,type,...}], value, submit, label, more, draft}) -> <form>
   types: text area number money date time month email tel password select radio check picture color; also need, hint, max, min, options, add, full, on. */
function form({fields, value = {}, submit, label = W.save, more = [], draft, clear}) {
  let kept = null;
  if (draft) try { kept = JSON.parse(sessionStorage.getItem('draft-' + draft)); } catch {}
  const start = {...value, ...(kept && typeof kept === 'object' ? kept : {})}, get = {}, inputs = {}, errors = {};
  const boxes = fields.map(f => {
    const id = 'f' + ++count, now = start[f.name], type = f.type || 'text';
    const about = {id, name: f.name, 'aria-describedby': (f.hint ? id + 'h ' : '') + id + 'e', ...(f.need ? {'aria-required': 'true'} : {}), ...(f.attrs || {})};
    const pairs = o => (typeof o === 'function' ? o() : o || []).map(x => Array.isArray(x) ? x : [x, x]);
    let input, show;
    if (type === 'select') {
      input = el('select', about, !f.need || !pairs(f.options).some(([v]) => v === now) ? el('option', {value: ''}, '–') : null, pairs(f.options).map(([v, t]) => el('option', {value: v}, t)), f.add && el('option', {value: '\u0001'}, W.other));
      if (now != null && now !== '' && !pairs(f.options).some(([v]) => String(v) === String(now))) input.append(el('option', {value: now}, now));
      input.value = now ?? '';
      const extra = f.add && el('input', {hidden: true, maxlength: f.max || 60, placeholder: W.otherName, 'aria-label': f.label + ', ' + W.otherName});
      if (extra) input.addEventListener('change', () => { extra.hidden = input.value !== '\u0001'; if (!extra.hidden) extra.focus(); });
      get[f.name] = () => extra && input.value === '\u0001' ? extra.value.trim() : input.value;
      show = [input, extra];
    } else if (type === 'radio') {
      input = el('div', {id, role: 'radiogroup', 'aria-labelledby': id + 'l', class: 'row', tabindex: '-1'}, pairs(f.options).map(([v, t]) => el('label', {class: 'check'}, el('input', {type: 'radio', name: f.name + id, value: v, ...(String(v) === String(now) ? {checked: true} : {})}), t)));
      get[f.name] = () => (input.querySelector(':checked') || {}).value || '';
      show = [input];
    } else if (type === 'check') {
      input = el('input', {...about, type: 'checkbox', ...(now ? {checked: true} : {})});
      get[f.name] = () => input.checked;
      return box(f, id, el('label', {class: 'check'}, input, f.label), false, input);
    } else if (type === 'picture') {
      let data = now || '';
      const img = el('img', {class: 'pic', alt: f.label}), drop = el('button', {type: 'button', onclick: () => put('')}, W.drop);
      const put = d => { data = d; img.hidden = drop.hidden = !d; if (d) img.src = d; input.value = ''; };
      input = el('input', {...about, type: 'file', accept: 'image/*', class: 'grow'});
      input.addEventListener('change', async () => {
        const file = input.files[0]; if (!file) return;
        try { put(await shrink(file, f.size || 1280)); mark(f.name, ''); } catch { mark(f.name, W.picture); }
      });
      put(data); get[f.name] = () => data; show = [el('div', {class: 'row'}, img, input, drop)];
    } else {
      const kinds = {number: 'text', money: 'text', area: null};
      input = type === 'area' ? el('textarea', {...about, maxlength: f.max || 2000, rows: Math.min(10, Math.max(3, String(now ?? '').split('\n').length + 1))}, now ?? '')
        : el('input', {...about, type: type in kinds ? kinds[type] : type, value: now ?? '', autocomplete: f.auto || (type === 'password' ? 'current-password' : 'off'),
          ...(type === 'number' || type === 'money' ? {inputmode: f.step || type === 'money' ? 'decimal' : 'numeric'} : type === 'date' ? {min: f.min, max: f.max} : {maxlength: f.max || 200}),
          ...(f.list ? {list: id + 'o'} : {}), ...(f.place ? {placeholder: f.place} : {})});
      get[f.name] = () => type === 'number' || type === 'money' ? toNumber(input.value) : type === 'password' ? input.value : input.value.trim();
      show = [input, f.list && el('datalist', {id: id + 'o'}, pairs(f.list).map(([v]) => el('option', {value: v})))];
    }
    return box(f, id, show, true, input);
  });
  function box(f, id, show, named, input) {
    inputs[f.name] = input; errors[f.name] = el('p', {class: 'err', id: id + 'e', hidden: true});
    if (f.on) input.addEventListener(f.type === 'text' || !f.type ? 'input' : 'change', () => f.on(read(), node));
    return el('div', {class: f.full || f.type === 'area' ? 'full' : ''}, named && el(f.type === 'radio' ? 'span' : 'label', f.type === 'radio' ? {id: id + 'l'} : {for: id}, f.label + (f.need ? ' *' : '')), f.hint && el('p', {class: 'hint', id: id + 'h'}, f.hint), show, errors[f.name]);
  }
  const read = () => Object.fromEntries(fields.map(f => [f.name, get[f.name]()]));
  const mark = (name, words) => {
    errors[name].textContent = words; errors[name].hidden = !words;
    if (words) inputs[name].setAttribute('aria-invalid', 'true'); else inputs[name].removeAttribute('aria-invalid');
  };
  const all = el('p', {class: 'err full', role: 'alert', hidden: true}), go = el('button', {type: 'submit', class: 'main', 'data-k': label}, label);
  function check(v) {
    const wrong = {};
    for (const f of fields) {
      const x = v[f.name], t = f.type, input = inputs[f.name];
      if (input.validity && input.validity.badInput) wrong[f.name] = W.date;
      else if (f.need && (x == null || x === '' || x === false)) wrong[f.name] = t === 'select' || t === 'radio' ? W.pick : W.need;
      else if ((t === 'number' || t === 'money') && x != null) {
        if (Number.isNaN(x)) wrong[f.name] = W.number;
        else if (t === 'number' && !f.step && !Number.isInteger(x)) wrong[f.name] = W.whole;
        else if (x < (f.min ?? 0) || f.max != null && x > f.max) wrong[f.name] = W.range(f.min ?? 0, f.max);
      }
      const own = !wrong[f.name] && f.check && f.check(x, v);
      if (own) wrong[f.name] = own;
    }
    return wrong;
  }
  const node = el('form', {novalidate: true, class: 'stack'}, el('div', {class: 'fields'}, boxes), all, el('div', {class: 'row'}, go, more));
  const forget = () => { if (draft) try { sessionStorage.removeItem('draft-' + draft); } catch {} };
  if (draft) node.addEventListener('input', () => { try { sessionStorage.setItem('draft-' + draft, JSON.stringify(Object.fromEntries(fields.filter(f => !['picture', 'password'].includes(f.type)).map(f => [f.name, inputs[f.name].value ?? get[f.name]()])))); } catch {} });
  node.addEventListener('submit', async e => {
    e.preventDefault();
    const v = read(), wrong = check(v), names = Object.keys(wrong);
    all.hidden = true;
    for (const f of fields) mark(f.name, wrong[f.name] || '');
    if (names.length) { inputs[names[0]].focus(); return; }
    go.disabled = true;
    try { await submit(v, node); forget(); if (clear) for (const f of fields) if (!f.keep && 'value' in inputs[f.name]) inputs[f.name].value = value[f.name] ?? ''; }
    catch (err) {
      const words = said(err);
      if (err && err.field && inputs[err.field]) { mark(err.field, words); inputs[err.field].focus(); } else { all.textContent = words; all.hidden = false; }
    } finally { go.disabled = false; }
  });
  node.values = read;
  return node;
}
const toNumber = s => { s = String(s).trim(); return s === '' ? null : /^-?(\d+|\d{1,3}(,\d{3})+)(\.\d+)?$/.test(s) ? Number(s.replace(/,/g, '')) : NaN; };
async function shrink(file, size) {
  const b = await createImageBitmap(file), k = Math.min(1, size / Math.max(b.width, b.height)), c = el('canvas', {width: Math.max(1, Math.round(b.width * k)), height: Math.max(1, Math.round(b.height * k))});
  const x = c.getContext('2d'); x.fillStyle = '#fff'; x.fillRect(0, 0, c.width, c.height); x.drawImage(b, 0, 0, c.width, c.height);
  return c.toDataURL('image/jpeg', .75);
}

// ----- days, numbers, files -----
const pad = n => String(n).padStart(2, '0');
const dayOf = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const today = (add = 0) => { const d = new Date(); d.setDate(d.getDate() + add); return dayOf(d); };
const addDays = (day, n) => { const [y, m, d] = day.split('-').map(Number); return dayOf(new Date(y, m - 1, d + n)); };
const daysTo = (day, from = today()) => Math.round((Date.parse(day + 'T00:00Z') - Date.parse(from + 'T00:00Z')) / 864e5);
const lang = document.documentElement.lang || 'en';
const showDay = (day, o = {month: 'short', day: 'numeric', weekday: 'short'}) => { if (!day) return ''; const [y, m, d] = day.split('-').map(Number); return new Date(y, m - 1, d).toLocaleDateString(lang, y === new Date().getFullYear() ? o : {year: 'numeric', ...o}); };
const showTime = at => new Date(at * 1000).toLocaleString(lang, {month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'});
const ago = (at, now = Date.now() / 1000) => { const m = Math.floor((now - at) / 60); return m < 1 ? W.just : m < 60 ? W.min(m) : m < 1440 ? W.hour(Math.floor(m / 60)) : W.day(Math.floor(m / 1440)); };
const num = (n, digits = 2) => n == null ? '' : new Intl.NumberFormat(lang, {maximumFractionDigits: digits}).format(n);
const money = (n, currency = ko ? 'KRW' : 'USD') => n == null ? '' : new Intl.NumberFormat(lang, {style: 'currency', currency, ...(Number.isInteger(n) ? {maximumFractionDigits: 0} : {})}).format(n);
// josa('사과', '을/를') -> '사과를'
const josa = (word, pair) => {
  const [a, b] = pair.split('/'), c = String(word).trim().slice(-1), code = c.charCodeAt(0) - 0xAC00;
  const end = code >= 0 && code < 11172 ? code % 28 : /[0-9]/.test(c) ? [21, 8, 0, 16, 0, 0, 1, 8, 8, 0][+c] : /[lmnr]/i.test(c) ? 8 : 0;
  return word + (end && !(a.startsWith('으로') && end === 8) ? a : b);
};
function download(name, body, type = 'text/plain') {
  const url = URL.createObjectURL(body instanceof Blob ? body : new Blob([body], {type}));
  el('a', {href: url, download: name}).click(); setTimeout(() => URL.revokeObjectURL(url), 5000);
}
const csv = rows => '\ufeff' + rows.map(r => r.map(v => { v = String(v ?? ''); if (/^[=+@\t\r]|^-(?![\d.])/.test(v)) v = "'" + v; return /[",\n\r]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; }).join(',')).join('\r\n');

// ----- the frame: title, tabs, actions, notes -----
/* frame({title, tabs:[{id,label,draw,when}], actions:[nodes]|fn, notes:fn}) -> {draw, go(id), tab} */
function frame({title, tabs, actions = [], notes}) {
  const h1 = el('h1'), nav = el('nav', {class: 'row'}), acts = el('div', {class: 'row'}), main = el('main', {class: 'wrap'}), of = x => typeof x === 'function' ? x() : x;
  document.body.prepend(el('header', {id: 'top'}, el('div', {class: 'wrap'}, h1, nav, acts)), main);
  const f = {tab: tabs[0].id, title: '', mark: 0, go(id) { f.tab = id; f.draw(); scrollTo(0, 0); }, draw() {
    const shown = tabs.filter(t => !t.when || t.when());
    if (!shown.some(t => t.id === f.tab)) f.tab = shown[0].id;
    h1.textContent = f.title = of(title); document.title = (f.mark ? `(${f.mark}) ` : '') + f.title;
    draw(nav, shown.length > 1 && shown.map(t => el('button', {type: 'button', 'data-k': t.id, ...(t.id === f.tab ? {'aria-current': 'page'} : {}), onclick: () => f.go(t.id)}, of(t.label))));
    draw(acts, of(actions)); draw(main, notes && notes(), shown.find(t => t.id === f.tab).draw());
  }};
  return f;
}

// ----- data in this browser, with undo and backup -----
/* const s = local({key, fresh, clean, draw}); s.v is the data; s.change(v => newV, 'message') returns false and changes nothing when it cannot be saved. */
function local({key, fresh, clean, draw: redraw}) {
  let memory = false, notice = null, past = [], next = [], last = '';
  const write = v => { if (memory) return true; try { localStorage.setItem(key, JSON.stringify(v)); return true; } catch { return false; } };
  const parse = t => { try { const v = JSON.parse(t); return v && typeof v === 'object' ? clean(v) : null; } catch { return null; } };
  const s = {v: fresh(), saved: true,
    change(work, words, same = '') {
      const v = work(structuredClone(s.v));
      if (!v) return false;
      if (!write(v)) { notice = W.full; redraw(); toast(W.full); return false; }
      if (!same || same !== last) past.push(s.v);
      if (past.length > 100) past.shift();
      last = same; next = []; s.v = v; notice = memory ? W.memory : null; redraw();
      if (words) toast(words, s.undo);
      return true;
    },
    step(from, to, words) { if (!from.length) return; const v = from[from.length - 1]; if (!write(v)) { toast(W.full); return; } from.pop(); to.push(s.v); s.v = v; last = ''; redraw(); toast(words); },
    undo: () => s.step(past, next, W.undone), redo: () => s.step(next, past, W.redone),
    buttons: () => [button(W.undo, s.undo, '', {disabled: !past.length}), button(W.redo, s.redo, '', {disabled: !next.length})],
    note: () => [notice && el('p', {class: 'note', role: 'alert'}, notice), aside() && el('div', {class: 'note row sp'}, W.broken, button(W.brokenGet, () => download(key + '-unreadable.txt', aside())))],
    backup() { download(`${key}-${today()}.json`, JSON.stringify(s.v), 'application/json'); try { localStorage.setItem(key + '-backup', today()); } catch {} redraw(); },
    panel() {
      let at = ''; try { at = localStorage.getItem(key + '-backup') || ''; } catch {}
      const file = el('input', {type: 'file', accept: '.json,application/json', class: 'sr', tabindex: '-1', 'aria-label': W.put});
      file.addEventListener('change', async () => {
        const v = file.files[0] && parse(await file.files[0].text()); file.value = '';
        if (!v) { toast(W.notBackup); return; }
        if (await ask(W.putAsk, W.put)) s.change(() => v, W.restored);
      });
      return el('section', {class: 'card stack'}, el('h2', {}, W.backup), el('p', {class: 'mute'}, W.backupText + ' ' + (at ? W.last(showDay(at)) : W.never)),
        el('div', {class: 'row'}, button(W.get, s.backup, 'main'), button(W.put, () => file.click()), file, button(W.clear, async () => { if (await ask(W.clearAsk, W.clear)) s.change(() => fresh(), W.cleared); }, 'bad')));
    }};
  const aside = () => { try { return localStorage.getItem(key + '-unreadable'); } catch { return null; } };
  // Three cases: storage works, storage is refused altogether (keep in memory and say so), storage is full (each change says so).
  let raw = null;
  try { raw = localStorage.getItem(key); if (raw == null) { localStorage.setItem(key + '-try', '1'); localStorage.removeItem(key + '-try'); } }
  catch { memory = true; notice = W.memory; }
  if (raw != null) {
    const v = parse(raw);
    if (v) s.v = v; else try { localStorage.removeItem(key); localStorage.setItem(key + '-unreadable', raw); } catch {}
  }
  addEventListener('storage', e => { if (e.key !== key) return; s.v = e.newValue && parse(e.newValue) || fresh(); past = []; next = []; redraw(); });
  addEventListener('keydown', e => {
    if (!(e.ctrlKey || e.metaKey) || e.altKey || document.querySelector('dialog[open]') || e.target.matches('input,textarea,select')) return;
    const k = e.key.toLowerCase(); if (k !== 'z' && k !== 'y') return;
    e.preventDefault(); if (k === 'y' || e.shiftKey) s.redo(); else s.undo();
  });
  return s;
}

// ----- data on the server of app_base.py -----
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
  if (key || code) history.replaceState(null, '', location.pathname);
  let door = null, lost = false, before = null;
  const s = {v: null, frame: null,
    async load() {
      s.v = await api('state'); lost = false;
      if (!/^(127\.|localhost$|\[)/.test(location.hostname)) s.v.share = location.origin + '/';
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
        if (key && s.v.me) { await api('claim', {key: key[1]}); toast(W.organiserHello); }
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
      return el('section', {class: 'card stack'}, el('h2', {}, W.me), form({fields: [{name: 'name', label: W.name, need: true, max: 40}, ...fields], value: me, submit: v => s.send('me', v, W.saved)}),
        password && el('div', {class: 'row'}, button(W.passwordNew, () => s.signed(() => { dialog(W.passwordNew, d => form({fields: [{name: 'password', label: W.passwordNew, type: 'password', need: true, full: true, hint: W.passwordHint, auto: 'new-password'}], submit: async v => { await s.send('password', v, W.passwordSet); d.close(); }})); }))),
        el('div', {class: 'row'}, button(W.makeCode, async () => { out.textContent = W.codeIs((await api('code', {})).code); }), button(W.leave, async () => { if (await ask(W.leaveAsk, W.leave)) await s.send('logout'); }, 'bad')), out);
    },
    // For the organiser: the address to share, and everyone with confirm, role, switch off, code
    people() {
      const v = s.v, roles = Object.entries(v.roles), set = (p, data) => s.send('people/' + p.id, data, W.saved);
      return el('section', {class: 'card stack'}, el('h2', {}, W.people), el('p', {}, W.invite), el('div', {class: 'row'}, el('code', {}, v.share), button(W.copy, async () => { try { await navigator.clipboard.writeText(v.share); toast(W.copied); } catch { toast(v.share); } })),
        el('ul', {class: 'stack'}, v.people.map(p => el('li', {class: 'row sp'}, el('div', {}, el('b', {}, p.name), ' ', p.organiser && el('span', {class: 'tag'}, W.organiser), p.state !== 'ok' && el('span', {class: 'tag warn'}, p.state === 'new' ? W.isNew : W.isOff), el('div', {class: 'mute'}, fields.map(f => p[f.name]).filter(Boolean).join(' · '))),
          el('div', {class: 'row'}, p.state === 'new' && button(W.confirm, () => set(p, {state: 'ok'}), 'main', {'aria-label': `${W.confirm}: ${p.name}`}),
            roles.length > 1 && el('select', {'aria-label': `${W.role}: ${p.name}`, value: p.role, style: 'width:auto', onchange: e => set(p, {role: e.target.value}).catch(x => { toast(said(x)); redraw(); })}, roles.map(([k, t]) => el('option', {value: k}, t))),
            button('⋯', () => dialog(p.name, d => el('div', {class: 'row'},
              button(W.makeCode, async () => { const c = (await api('code', {person: p.id})).code; d.close(); dialog(p.name, () => [el('p', {}, W.codeIs(c)), el('code', {}, `${v.share}#code=${c}`)]); }),
              button(p.organiser ? W.dropOrganiser : W.makeOrganiser, async () => { await set(p, {organiser: !p.organiser}); d.close(); }),
              p.has_password && button(W.reset, async () => { await set(p, {reset: true}); d.close(); }),
              p.state === 'off' ? button(W.turnOn, async () => { await set(p, {state: 'ok'}); d.close(); }) : button(W.turnOff, async () => { d.close(); if (await ask(W.offAsk(p.name), W.turnOff)) await set(p, {state: 'off'}); }, 'bad'))), 'plain', {'aria-label': p.name}))))));
    }};
  const typing = () => { const a = document.activeElement; return document.querySelector('dialog[open]') || a && a.matches('input:not([type=checkbox]):not([type=radio]),textarea,select') && a.value !== ''; };
  function shut(me) {
    const enter = form({label: W.enter, fields: [{name: 'code', label: W.code, need: true, max: 20, hint: W.codeHint, full: true}], submit: async v => { await api('link', v); await s.load(); }});
    const kids = me ? [el('h2', {}, me.name), el('p', {}, me.state === 'new' ? W.waiting : W.off)]
      : [el('h2', {}, key ? W.organiserHello : W.hello), el('p', {class: 'mute'}, W.helloText), form({label: W.join, fields: [{name: 'name', label: W.name, need: true, max: 40, auto: 'name'}, ...fields], submit: async v => { await api('join', key ? {...v, key: key[1]} : v); await s.load(); }}), el('details', {}, el('summary', {}, W.haveCode), enter)];
    const had = door; document.body.classList.add('shut'); door = el('div', {class: 'wrap door'}, el('section', {class: 'card stack'}, s.v.app.name && el('h1', {}, s.v.app.name), kids));
    if (had) had.replaceWith(door); else document.body.append(door);
  }
  return s;
}
Object.assign(window, {$, el, button, draw, toast, dialog, ask, form, frame, local, remote, api, today, addDays, daysTo, showDay, showTime, ago, num, money, josa, download, csv, toNumber, shrink});
})();
