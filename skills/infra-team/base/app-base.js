/* Shared base of a small app: elements, forms, dialogs, messages, search, calendar, bars, a guest screen, and storage with undo and backup.
   The page loads this file before its own script and uses what the last lines hand out. */
(() => {
const ko = document.documentElement.lang === 'ko';
const W = ko ? {
  need: '입력해 주세요.', pick: '골라 주세요.', number: '숫자를 입력해 주세요.', whole: '정수를 입력해 주세요.', range: (a, b) => b == null ? `${a} 이상이어야 합니다.` : a == null ? `${b} 이하여야 합니다.` : `${a}부터 ${b}까지입니다.`,
  date: '날짜를 끝까지 입력해 주세요.', like: x => `${x}처럼 입력해 주세요.`, save: '저장', cancel: '취소', close: '닫기', undo: '실행 취소', redo: '다시 실행', undone: '되돌렸습니다.', redone: '다시 실행했습니다.', other: '새로 추가…', otherName: '새 이름',
  full: '저장하지 못했습니다. 이 브라우저의 저장 공간이 가득 찼습니다. 백업을 받은 뒤 오래된 항목을 지워 주세요. 사진이 있으면 사진부터 지우세요.', memory: '이 브라우저가 저장을 막고 있어, 창을 닫으면 내용이 사라집니다. 닫기 전에 백업을 받아 주세요.',
  broken: '저장된 내용을 읽을 수 없어 따로 보관하고 새로 시작했습니다.', brokenGet: '보관한 내용 내려받기', backup: '백업과 복원', backupText: '내용은 이 브라우저에만 저장됩니다. 브라우저 데이터를 지우면 함께 사라집니다.', last: d => `마지막 백업: ${d}`, never: '아직 백업이 없습니다.', due: n => `백업하지 않은 변경이 ${n}건 있습니다.`, later: '나중에',
  get: '백업 받기', put: '백업 복원', putAsk: '지금 내용을 백업 파일의 내용으로 바꿀까요? 실행 취소로 되돌릴 수 있습니다.', notBackup: '이 앱의 백업 파일이 아닙니다. 바뀐 것은 없습니다.', restored: '백업을 복원했습니다.', clear: '모두 지우기', clearAsk: '모든 내용을 지울까요? 창을 닫기 전에는 되돌릴 수 있습니다.', cleared: '모두 지웠습니다.',
  wrong: '문제가 생겼습니다. 화면을 새로 고쳐 주세요.', picture: '사진을 읽지 못했습니다. JPG나 PNG 파일을 골라 주세요.', drop: '사진 빼기', leaveAsk: '입력한 내용을 버릴까요?', leave: '버리기', fileBad: '5MB 이하의 사진, PDF, 텍스트, CSV, 문서 파일을 골라 주세요.', photo: '사진',
  search: '검색', filters: '필터', all: '전체', sort: '정렬', reset: '필터 해제', lostPictures: '사진을 불러오지 못했습니다. 화면을 새로 고쳐 주세요. 그때까지는 저장하지 않습니다.',
  prev: '이전 달', next: '다음 달', now: '오늘', plus: n => `외 ${n}건`, none: '이 날은 비어 있습니다.', moved: '이 파일이나 폴더를 다른 곳으로 옮겼거나 다른 브라우저로 열면 내용이 비어 보입니다. 원래 자리에서 백업을 받아 여기서 복원하세요.',
  dayFrom: d => `${d}부터 고를 수 있습니다.`, dayTo: d => `${d}까지 고를 수 있습니다.`, cents: '소수점 아래 두 자리까지 입력해 주세요.',
  staff: '직원 화면', pin: '직원 번호', pinBad: '번호가 다릅니다.', pinWait: '여러 번 틀렸습니다. 30초 뒤에 다시 해 주세요.', pinNew: '새 직원 번호', pinHint: '숫자 4~12자리', pinLike: '숫자 4~12자리로 입력해 주세요.', pinSet: '직원 번호를 정했습니다.', pinOff: '번호 없애기', pinGone: '직원 번호를 없앴습니다.', open: '손님도 직원 화면을 열 수 있습니다. 직원 번호를 정하면 막습니다.',
  lockText: '번호를 정하면 손님 화면에서 직원 화면으로 넘어갈 때 번호를 묻고, 3분 동안 쓰지 않으면 손님 화면으로 돌아갑니다. 손님이 실수로 여는 것을 막는 용도이며, 컴퓨터를 잘 아는 사람까지 막지는 못합니다. 번호를 잊으면 주소 끝에 #new-number 를 붙여 여세요.',
  copy: '복사', copied: '복사했습니다.', copyBy: '아래 글을 길게 누르거나 선택해 복사하세요.',
  just: '방금', min: n => `${n}분 전`, hour: n => `${n}시간 전`, day: n => `${n}일 전`,
} : {
  need: 'Please fill this in.', pick: 'Please choose one.', number: 'Please enter a number.', whole: 'Please enter a whole number.', range: (a, b) => b == null ? `At least ${a}.` : a == null ? `At most ${b}.` : `From ${a} to ${b}.`,
  date: 'Please enter a full date.', like: x => `Please write it like ${x}.`, save: 'Save', cancel: 'Cancel', close: 'Close', undo: 'Undo', redo: 'Redo', undone: 'Change undone.', redone: 'Change redone.', other: 'Add new…', otherName: 'New name',
  full: 'Not saved: this browser’s storage is full. Save a backup, then remove old entries, and pictures first if there are any.', memory: 'This browser does not allow saving, so everything is lost when the page closes. Save a backup before you close it.',
  broken: 'The saved data could not be read. It was set aside and a new start was made.', brokenGet: 'Download what was set aside', backup: 'Backup', backupText: 'Everything is kept only in this browser. Clearing the browser’s data erases it.', last: d => `Last backup: ${d}`, never: 'There is no backup yet.', due: n => `${n} changes are not in a backup yet.`, later: 'Later',
  get: 'Save a backup', put: 'Restore a backup', putAsk: 'Replace what is here with the backup file? You can undo it.', notBackup: 'This file is not a backup of this app. Nothing was changed.', restored: 'Backup restored.', clear: 'Clear everything', clearAsk: 'Remove everything? You can undo it until the page closes.', cleared: 'Everything was cleared.',
  wrong: 'Something went wrong. Please reload the page.', picture: 'This picture could not be read. Please choose a JPG or PNG file.', drop: 'Remove picture', leaveAsk: 'Discard what you typed?', leave: 'Discard', fileBad: 'Please choose a picture, PDF, text, CSV or office file up to 5 MB.', photo: 'Picture',
  search: 'Search', filters: 'Filters', all: 'All', sort: 'Sort', reset: 'Clear filters', lostPictures: 'The pictures could not be loaded. Please reload the page; nothing is saved until then.',
  prev: 'Previous month', next: 'Next month', now: 'Today', plus: n => `+${n} more`, none: 'Nothing on this day.', moved: 'After this file or its folder was moved, or in another browser, it opens empty. Save a backup in the old place and restore it here.',
  dayFrom: d => `Please choose ${d} or later.`, dayTo: d => `Please choose ${d} or earlier.`, cents: 'Please enter at most two decimals.',
  staff: 'Staff', pin: 'Staff number', pinBad: 'That is not the number.', pinWait: 'Too many tries. Please wait 30 seconds.', pinNew: 'New staff number', pinHint: '4 to 12 digits', pinLike: 'Please enter 4 to 12 digits.', pinSet: 'Staff number set.', pinOff: 'Remove the number', pinGone: 'Staff number removed.', open: 'Guests can open the staff screens too. A staff number stops that.',
  lockText: 'With a number, going from the guest screen to the staff screens asks for it, and after 3 minutes without use the guest screen comes back. It keeps guests from opening them by accident, not someone who knows computers. If the number is forgotten, open the page with #new-number at the end of its address.',
  copy: 'Copy', copied: 'Copied.', copyBy: 'Select the text below and copy it.',
  just: 'just now', min: n => `${n} min ago`, hour: n => `${n} h ago`, day: n => `${n} d ago`,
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
    const had = document.activeElement === b;
    b.disabled = true;
    try { await work(); } catch (e) { toast(said(e)); }
    finally { b.disabled = false; if (had && b.isConnected && document.activeElement === document.body) b.focus({preventScroll: true}); }  // a button at work loses the keyboard
  });
  return b;
};
const said = e => { if (e instanceof Error || !e || !e.message) { console.error(e); return W.wrong; } return e.message; };

const land = to => { if (/^H\d/.test(to.tagName)) to.tabIndex = -1; to.focus({preventScroll: true}); };  // a heading takes the keyboard only so

// The control like this one: the one of the same entry, which may have moved, or the one now in its place.
const alike = (k, name, nth, inside = document) => { const all = [...inside.querySelectorAll(`[data-k="${CSS.escape(k)}"]`)]; return name && all.find(b => b.getAttribute('aria-label') === name) || all[Math.min(nth, all.length - 1)]; };
const nthOf = (at, k, inside = document) => [...inside.querySelectorAll(`[data-k="${CSS.escape(k)}"]`)].indexOf(at);

// Put new content in a place and keep the keyboard where it was.
function draw(place, ...kids) {
  const at = document.activeElement, inside = place.contains(at) && at !== place, id = inside && at.id, k = inside && at.dataset.k;
  const nth = k ? nthOf(at, k, place) : 0, name = k && at.getAttribute('aria-label');
  const from = inside && 'selectionStart' in at && at.type !== 'number' ? at.selectionStart : null;
  place.replaceChildren(...kids.flat(9).filter(x => x != null && x !== false && x !== ''));
  const to = id && document.getElementById(id) || k && alike(k, name, nth, place)
    || inside && !at.isConnected && place.querySelector('h1, h2, h3');  // the last entry is gone: its place, not the top of the page
  if (to) { land(to); if (from != null) try { to.setSelectionRange(from, from); } catch {} }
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
  const id = 'd' + ++count, body = el('div', {class: 'stack'}), from = document.activeElement, k = from && from.dataset.k, nth = k ? nthOf(from, k) : 0, name = k && from.getAttribute('aria-label');
  const node = el('dialog', {'aria-labelledby': id}, el('header', {}, el('h2', {id}, title), el('button', {type: 'button', class: 'plain', onclick: () => leave()}, W.close)), body);
  const leave = async e => { if (![...body.querySelectorAll('form')].some(f => f.unsaved)) { if (!e) node.close(); return; } if (e) e.preventDefault(); if (await ask(W.leaveAsk, W.leave)) node.close(); };
  node.addEventListener('cancel', e => { if (e.target === node) leave(e); });
  const d = {node, close: () => node.close(), redraw: () => draw(body, content(d))};
  node.addEventListener('close', () => { if (node.contains(place)) document.body.append(place); node.remove(); if (k && !from.isConnected) { const to = alike(k, name, nth) || document.querySelector('main h2, main h3, h1'); if (to) land(to); } if (closed) closed(); });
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
// A browser without a picker for one of these gives a plain text field: what is typed there is put in order or refused with an example.
const WRITTEN = {
  month: ['2026-09', x => /^(19|20|21)\d\d-(0[1-9]|1[0-2])$/.test(x)],
  date: ['2026-09-05', x => /^(19|20|21)\d\d-\d\d-\d\d$/.test(x) && !Number.isNaN(Date.parse(x)) && new Date(x).toISOString().startsWith(x)],
  moment: ['2026-09-05T09:30', x => WRITTEN.date[1](x.slice(0, 10)) && x[10] === 'T' && WRITTEN.time[1](x.slice(11))],
  time: ['09:30', x => /^([01]\d|2[0-3]):[0-5]\d(:\d\d)?$/.test(x)]};
const tidyDay = (type, raw) => {
  if (type === 'moment') { const [d, ...t] = raw.trim().split(/[T ]+/); return d ? tidyDay('date', d) + 'T' + tidyDay('time', t.join(' ')) : ''; }
  const x = raw.trim(), two = n => n.padStart(2, '0');
  if (!x || WRITTEN[type][1](x) || type === 'time' && /[^\d\s:.]/.test(x)) return x;
  let p = x.match(/\d+/g) || [];
  if (p.length === 1 && type !== 'time') p = (p[0].match(type === 'month' ? /^(\d{4})(\d\d)$/ : /^(\d{4})(\d\d)(\d\d)$/) || []).slice(1);
  if (type === 'month' && p.length === 2 && p[1].length === 4) p.reverse();
  if (type === 'time') return p.length === 2 ? p.map(two).join(':') : x;
  return p.length === (type === 'month' ? 2 : 3) && p[0].length === 4 ? [p[0], ...p.slice(1).map(two)].join('-') : x;
};
/* form({fields:[{name,label,type,...}], value, submit, label, more, draft}) -> <form>
   types: text area number money date time moment month email tel password select radio check picture file color; also need, hint, max, min, options, add, full, on. */
function form({fields, value = {}, submit, label = W.save, more = [], draft, clear = !Object.keys(value).length}) {
  let kept = null;
  if (draft) try { kept = JSON.parse(sessionStorage.getItem('draft-' + draft)); } catch {}
  const start = {...value, ...(kept && typeof kept === 'object' ? kept : {})}, get = {}, set = {}, inputs = {}, errors = {};
  const reading = new Set(); // pictures and files not read yet: saving waits for them, and stops when one cannot be read
  const load = work => { const one = work().then(ok => { reading.delete(one); return ok; }); reading.add(one); };
  const boxes = fields.map(f => {
    const id = 'f' + ++count, type = f.type || 'text', now = type === 'moment' && typeof start[f.name] === 'number' ? momentOf(start[f.name]) : start[f.name];
    const about = {id, name: f.name, 'aria-describedby': (f.hint ? id + 'h ' : '') + id + 'e', ...(f.need ? {'aria-required': 'true'} : {}), ...(f.attrs || {})};
    const pairs = o => (typeof o === 'function' ? o() : o || []).map(x => Array.isArray(x) ? x : [x, x]);
    let input, show;
    if (type === 'select') {
      input = el('select', about, !pairs(f.options).some(([v]) => v === '' || (f.need && v === now)) ? el('option', {value: ''}, '–') : null, pairs(f.options).map(([v, t]) => el('option', {value: v}, t)), f.add && el('option', {value: '\u0001'}, W.other));
      if (now != null && now !== '' && !pairs(f.options).some(([v]) => String(v) === String(now))) input.append(el('option', {value: now}, now));
      input.value = now ?? '';
      const extra = f.add && el('input', {hidden: true, maxlength: f.max || 60, placeholder: W.otherName, 'aria-label': f.label + ', ' + W.otherName});
      if (extra) input.addEventListener('change', () => { extra.hidden = input.value !== '\u0001'; if (!extra.hidden) extra.focus(); });
      get[f.name] = () => extra && input.value === '\u0001' ? extra.value.trim() : input.value;
      set[f.name] = x => { input.value = x ?? ''; if (extra) { extra.value = ''; extra.hidden = true; } };
      show = [input, extra];
    } else if (type === 'radio') {
      input = el('div', {id, role: 'radiogroup', 'aria-labelledby': id + 'l', class: 'row', tabindex: '-1'}, pairs(f.options).map(([v, t]) => el('label', {class: 'check'}, el('input', {type: 'radio', name: f.name + id, value: v, ...(String(v) === String(now) ? {checked: true} : {})}), t)));
      get[f.name] = () => (input.querySelector(':checked') || {}).value || '';
      set[f.name] = x => { for (const r of input.querySelectorAll('input')) r.checked = r.value === String(x); };
      show = [input];
    } else if (type === 'check') {
      input = el('input', {...about, type: 'checkbox', ...(now ? {checked: true} : {})});
      get[f.name] = () => input.checked; set[f.name] = x => { input.checked = !!x; };
      return box(f, id, el('label', {class: 'check'}, input, f.label), false, input);
    } else if (type === 'picture') {
      let data = now || '', turn = 0; // only the last one chosen counts, however long an earlier one takes
      const img = el('img', {class: 'pic', alt: f.label}), drop = el('button', {type: 'button', onclick: () => put('')}, W.drop);
      const put = d => { turn++; data = d; img.hidden = drop.hidden = !d; if (d) img.src = d; input.value = ''; };
      input = el('input', {...about, type: 'file', accept: 'image/*', class: 'grow'});
      input.addEventListener('change', () => load(async () => {
        const file = input.files[0]; if (!file) return true;
        const mine = ++turn;
        try { const d = await shrink(file, f.size || form.size); if (shelf) await shelf.put(d); if (mine === turn) { put(d); mark(f.name, ''); } return true; }
        catch { if (mine !== turn) return true; mark(f.name, W.picture); return false; }
      }));
      put(data); get[f.name] = () => data; set[f.name] = x => put(x || ''); show = [el('div', {class: 'row'}, img, input, drop)];
    } else if (type === 'file') {
      let data = null, turn = 0;
      input = el('input', {...about, type: 'file', accept: 'image/*,.pdf,.txt,.log,.csv,.docx,.xlsx,.pptx,.hwp,.hwpx,.odt,.ods'});
      input.addEventListener('change', () => load(async () => {
        const file = input.files[0], mine = ++turn; let got; data = null; mark(f.name, ''); if (!file) return true;
        try {
          if (file.type.startsWith('image/')) got = {name: file.name.replace(/\.\w+$/, '') + '.jpg', data: await shrink(file, f.size || form.size)};
          else if (file.size > 5 * 1024 * 1024) throw 0;
          else got = {name: file.name, data: await new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = no; r.readAsDataURL(file); })};
          if (mine === turn) data = got; return true;
        } catch { if (mine !== turn) return true; input.value = ''; mark(f.name, W.fileBad); return false; }
      }));
      get[f.name] = () => data; set[f.name] = () => { turn++; data = null; input.value = ''; }; show = [input];
    } else {
      const kinds = {number: 'text', money: 'text', moment: 'datetime-local', area: null};
      input = type === 'area' ? el('textarea', {...about, maxlength: f.max || 2000, rows: Math.min(10, Math.max(3, String(now ?? '').split('\n').length + 1))}, now ?? '')
        : el('input', {...about, type: type in kinds ? kinds[type] : type, value: now ?? '', autocomplete: f.auto || (type === 'password' ? 'current-password' : 'off'),
          ...(type === 'number' || type === 'money' ? {inputmode: f.step || type === 'money' ? 'decimal' : 'numeric'} : type === 'date' || type === 'moment' ? {min: f.min, max: f.max} : {maxlength: f.max || 200}),
          ...(f.list ? {list: id + 'o'} : {}), ...(f.place ? {placeholder: f.place} : {})});
      if (WRITTEN[type] && input.type !== (kinds[type] || type)) { input.placeholder = WRITTEN[type][0]; input.maxLength = 20; }  // no picker here, as for a month in Safari and Firefox
      get[f.name] = () => type === 'number' || type === 'money' ? toNumber(input.value) : type === 'password' ? input.value : WRITTEN[type] ? tidyDay(type, input.value) : input.value.trim();
      set[f.name] = x => { input.value = x ?? ''; };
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
      else if (WRITTEN[t] && x && !WRITTEN[t][1](x)) wrong[f.name] = W.like(WRITTEN[t][0]);
      else if (f.need && (x == null || x === '' || x === false)) wrong[f.name] = t === 'select' || t === 'radio' ? W.pick : W.need;
      else if ((t === 'date' || t === 'moment') && x && x !== start[f.name] && (f.min && x < f.min || f.max && x > f.max)) wrong[f.name] = f.min && x < f.min ? W.dayFrom(showDay(f.min.slice(0, 10))) : W.dayTo(showDay(f.max.slice(0, 10)));  // an old entry keeps its day
      else if ((t === 'number' || t === 'money') && x != null) {
        if (Number.isNaN(x)) wrong[f.name] = W.number;
        else if (t === 'money' && !f.step && x !== start[f.name] && Math.round(x * 100) / 100 !== x) wrong[f.name] = W.cents;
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
  const keep = () => { if (draft) try { sessionStorage.setItem('draft-' + draft, JSON.stringify(Object.fromEntries(fields.filter(f => !['picture', 'file', 'password'].includes(f.type)).map(f => [f.name, ['select', 'radio', 'check'].includes(f.type) ? get[f.name]() : inputs[f.name].value])))); } catch {} };
  node.addEventListener('input', () => { node.unsaved = !draft; keep(); });
  node.addEventListener('submit', async e => {
    e.preventDefault();
    if (go.disabled) return;
    if (reading.size) { go.disabled = true; const sound = !(await Promise.all(reading)).includes(false); go.disabled = false; if (!sound) return; }
    const v = read(), wrong = check(v), names = Object.keys(wrong);
    all.hidden = true;
    for (const f of fields) mark(f.name, wrong[f.name] || '');
    if (names.length) { inputs[names[0]].focus(); return; }
    go.disabled = true;
    forget(); // before the work, which may draw this form again
    try { await submit(v, node); node.unsaved = false; if (clear) for (const f of fields) if (!f.keep) set[f.name](value[f.name]); }
    catch (err) {
      const words = said(err); keep();
      if (err && err.field && inputs[err.field]) { mark(err.field, words); inputs[err.field].focus(); } else { all.textContent = words; all.hidden = false; }
    } finally { go.disabled = false; }
  });
  node.values = read;
  return node;
}
form.size = 1000; // the longest side of a picture, in pixels
const toNumber = s => { s = String(s).trim(); if (/^-?\d+,\d{1,2}$/.test(s)) s = s.replace(',', '.'); return s === '' ? null : /^-?(\d+|\d{1,3}(,\d{3})+)(\.\d+)?$/.test(s) ? Number(s.replace(/,/g, '')) : NaN; };
async function shrink(file, size) {
  const b = await createImageBitmap(file), k = Math.min(1, size / Math.max(b.width, b.height)), c = el('canvas', {width: Math.max(1, Math.round(b.width * k)), height: Math.max(1, Math.round(b.height * k))});
  const x = c.getContext('2d'); x.fillStyle = '#fff'; x.fillRect(0, 0, c.width, c.height); x.drawImage(b, 0, 0, c.width, c.height);
  return c.toDataURL('image/jpeg', .72);
}

// ----- days, numbers, files -----
const pad = n => String(n).padStart(2, '0');
const dayOf = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const momentOf = at => { const d = new Date(at * 1000); return `${dayOf(d)}T${pad(d.getHours())}:${pad(d.getMinutes())}`; };
const today = (add = 0) => { const d = new Date(); d.setDate(d.getDate() + add); return dayOf(d); };
const addDays = (day, n) => { const [y, m, d] = day.split('-').map(Number); return dayOf(new Date(y, m - 1, d + n)); };
const daysTo = (day, from = today()) => Math.round((Date.parse(day + 'T00:00Z') - Date.parse(from + 'T00:00Z')) / 864e5);
const lang = document.documentElement.lang || 'en';
const showDay = (day, o = {month: 'short', day: 'numeric', weekday: 'short'}) => { if (!day) return ''; if (o === true) o = {year: 'numeric', month: 'short', day: 'numeric'}; const [y, m, d] = day.split('-').map(Number); return new Date(y, m - 1, d).toLocaleDateString(lang, Math.abs(daysTo(day)) < 100 ? o : {year: 'numeric', ...o}); };
const showTime = at => new Date(at * 1000).toLocaleString(lang, {...(Math.abs(Date.now() / 1000 - at) < 100 * 86400 ? {} : {year: 'numeric'}), month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'});
const ago = (at, now = Date.now() / 1000) => { const m = Math.floor((now - at) / 60); return m < 1 ? W.just : m < 60 ? W.min(m) : m < 1440 ? W.hour(Math.floor(m / 60)) : W.day(Math.floor(m / 1440)); };
const num = (n, digits = 2) => n == null ? '' : new Intl.NumberFormat(lang, {maximumFractionDigits: digits}).format(n);
const money = (n, currency = ko ? 'KRW' : 'USD', digits) => n == null ? '' : new Intl.NumberFormat(lang, {style: 'currency', currency, ...(Number.isInteger(n) ? {maximumFractionDigits: 0} : digits ? {maximumFractionDigits: digits} : {})}).format(n);
// josa('사과', '을/를') -> '사과를'
const josa = (word, pair) => {
  const [a, b] = pair.split('/'), c = String(word).trim().slice(-1), code = c.charCodeAt(0) - 0xAC00;
  const end = code >= 0 && code < 11172 ? code % 28 : /[0-9]/.test(c) ? [21, 8, 0, 16, 0, 0, 1, 8, 8, 0][+c] : /[lmnr]/i.test(c) ? 8 : 0;
  return word + (end && !(a.startsWith('으로') && end === 8) ? a : b);
};
// A button that copies a text, also at an http address, where browsers offer pages no clipboard.
const copy = (text, label = W.copy) => button(label, async () => {
  const words = typeof text === 'function' ? text() : text;
  try { await navigator.clipboard.writeText(words); return toast(W.copied); } catch {}
  const t = el('textarea', {class: 'sr', 'aria-hidden': 'true', readonly: true}); t.value = words;
  ([...document.querySelectorAll('dialog[open]')].pop() || document.body).append(t); t.select();
  let ok = false; try { ok = document.execCommand('copy'); } catch {}
  t.remove();
  if (ok) toast(W.copied); else dialog(label, () => { const box = el('textarea', {readonly: true, rows: 6, 'aria-label': label}); box.value = words; return [el('p', {}, W.copyBy), box]; });
});
function download(name, body, type = 'text/plain') {
  const url = URL.createObjectURL(body instanceof Blob ? body : new Blob([body], {type}));
  el('a', {href: url, download: name}).click(); setTimeout(() => URL.revokeObjectURL(url), 5000);
}
const csv = rows => '\ufeff' + rows.map(r => r.map(v => { v = String(typeof v === 'number' ? +v.toFixed(6) : v ?? ''); if (/^[=+@\t\r]|^-(?![\d.])/.test(v)) v = "'" + v; return /[",\n\r]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; }).join(',')).join('\r\n');

// ----- finding, pictures, files -----
// match('red box', item.name, item.note): every word typed is somewhere in the texts
// Rows and cells of what someone pasted from a spreadsheet or a CSV file, quoted cells and empty lines seen to; titles are the words a first line of headings has.
function table(text, titles = []) {
  text = String(text).replace(/^\ufeff/, '').replace(/\r\n?/g, '\n');
  const first = text.split('\n').find(l => l.trim()) || '', cut = ['\t', ';', ','].find(c => first.includes(c)) || '\t', rows = [[]];
  let cell = '', quoted = false;
  const put = () => { rows[rows.length - 1].push(cell.trim()); cell = ''; };
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) { if (c !== '"') cell += c; else if (text[i + 1] === '"') { cell += c; i++; } else quoted = false; }
    else if (c === '"' && !cell.trim()) { quoted = true; cell = ''; }
    else if (c === cut) put();
    else if (c === '\n') { put(); rows.push([]); }
    else cell += c;
  }
  put();
  const full = rows.filter(r => r.some(Boolean)), plain = w => w.toLowerCase().replace(/\s/g, '');
  return full.length && titles.some(t => full[0].some(c => plain(c) === plain(t))) ? full.slice(1) : full;
}
const match = (typed, ...texts) => { const all = texts.flat().join(' ').toLowerCase(); return typed.toLowerCase().split(/\s+/).every(w => all.includes(w)); };
/* search({place, filters:[{name,label,options}], sorts:[[value,label]], show: v => nodes, key}): a search box with filters that fold away on a phone.
   v is {text, sort, <filter names>}, kept while the page is open; typing draws only what show returns. */
const finds = {}; let tabNow = 'find';
function search({key = tabNow, place: hint, filters = [], sorts, show}) {
  const v = finds[key] || (finds[key] = {text: '', sort: sorts ? sorts[0][0] : ''}), out = el('div', {class: 'stack'}), id = 's-' + key;
  const picks = [...filters.map(f => ({...f, options: [['', W.all], ...(typeof f.options === 'function' ? f.options() : f.options).map(x => Array.isArray(x) ? x : [x, x])]})), ...(sorts ? [{name: 'sort', label: W.sort, options: sorts}] : [])];
  const used = () => v.text !== '' || filters.some(f => v[f.name]);
  const again = () => { draw(out, show(v)); wipe.hidden = !used(); };
  const text = el('input', {id, type: 'search', 'aria-label': W.search, placeholder: hint || W.search, value: v.text, oninput: () => { v.text = text.value; again(); }});
  const boxes = picks.map(f => {
    if (!f.options.some(([x]) => String(x) === String(v[f.name] ?? ''))) v[f.name] = f.name === 'sort' ? f.options[0][0] : '';
    const box = el('select', {id: id + f.name, value: v[f.name] ?? '', onchange: () => { v[f.name] = box.value; again(); }}, f.options.map(([x, t]) => el('option', {value: x}, t)));
    return el('label', {}, el('span', {}, f.label), box);
  });
  const more = el('div', {class: 'picks' + (v.open ? ' open' : '')}, boxes);
  const fold = boxes.length ? el('button', {type: 'button', class: 'fold', 'aria-expanded': String(!!v.open), onclick: () => { v.open = more.classList.toggle('open'); fold.setAttribute('aria-expanded', String(v.open)); }}, W.filters) : null;
  const wipe = button(W.reset, () => { v.text = text.value = ''; for (const f of filters) { v[f.name] = ''; document.getElementById(id + f.name).value = ''; } again(); text.focus(); }, 'plain');
  again();
  return el('div', {class: 'stack'}, el('div', {class: 'find', role: 'search'}, text, fold, more, wipe), out);
}
/* calendar({items, day, label, show, add, addLabel}): a month, and under it the entries of the chosen day.
   day(x) is 'YYYY-MM-DD' or [first, last]; label(x) a few words in the month; show(x) its nodes in the list; add(day) a new entry on that day. */
const months = {};
function calendar({items, day, label, show, add, addLabel = W.save, key = tabNow, start = /^(ko|en|ja)/.test(lang) ? 0 : 1}) {
  const v = months[key] || (months[key] = {day: today()}), out = el('section', {class: 'stack'});
  const spans = items.map(x => [day(x), x].flat()).map(x => x.length > 2 ? x : [x[0], x[0], x[1]]);
  const on = d => spans.filter(([a, b]) => a && a <= d && d <= (b || a)).map(x => x[2]);
  const go = (d, focus) => { v.day = d; again(); if (focus) out.querySelector(`[data-k="${d}"]`).focus(); };
  const month = n => { const [y, m] = v.day.split('-').map(Number), d = dayOf(new Date(y, m - 1 + n, 1)); go(d.slice(0, 7) === today().slice(0, 7) ? today() : d); };
  const again = () => {
    const [y, m] = v.day.split('-').map(Number), first = dayOf(new Date(y, m - 1, 1)), lead = (new Date(y, m - 1, 1).getDay() - start + 7) % 7, length = new Date(y, m, 0).getDate();
    const cells = Array.from({length: Math.ceil((lead + length) / 7) * 7}, (_, i) => i < lead || i >= lead + length ? el('td') : (d => {
      const all = on(d), n = +d.slice(8);
      return el('td', {}, el('button', {type: 'button', 'data-k': d, tabindex: d === v.day ? 0 : -1, 'aria-pressed': String(d === v.day), 'aria-label': `${showDay(d)}, ${num(all.length)}`, class: d === today() ? 'now' : null, onclick: () => go(d)},
        el('b', {}, String(n)), all.slice(0, all.length > 3 ? 2 : 3).map(x => el('span', {class: 'what'}, label(x))), all.length > 3 && el('span', {class: 'what'}, W.plus(all.length - 2)), all.length > 0 && el('span', {class: 'dot', 'aria-hidden': 'true'}, num(all.length))));
    })(addDays(first, i - lead)));
    const names = Array.from({length: 7}, (_, i) => new Date(2023, 0, 1 + start + i).toLocaleDateString(lang, {weekday: 'short'})), here = on(v.day);
    draw(out, el('div', {class: 'row sp'}, el('h2', {'aria-live': 'polite'}, new Date(y, m - 1, 1).toLocaleDateString(lang, {year: 'numeric', month: 'long'})),
      el('div', {class: 'row noprint'}, button('‹', () => month(-1), '', {'aria-label': W.prev}), button(W.now, () => go(today())), button('›', () => month(1), '', {'aria-label': W.next}))),
    el('table', {class: 'month', onkeydown: e => { const n = {ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7}[e.key]; if (n) { e.preventDefault(); go(addDays(v.day, n), true); } }},
      el('tr', {}, names.map(n => el('th', {scope: 'col'}, n))), Array.from({length: cells.length / 7}, (_, i) => el('tr', {}, cells.slice(7 * i, 7 * i + 7)))),
    el('div', {class: 'row sp'}, el('h3', {}, showDay(v.day)), add && button(addLabel, () => add(v.day), 'main')),
    here.length ? el('ul', {class: 'list'}, here.map(x => el('li', {}, show(x)))) : el('p', {class: 'mute'}, W.none));
  };
  again();
  return out;
}
// bars([[label, value, words]]): one line each, as long as its value is against the largest
const bars = rows => { const most = Math.max(...rows.map(r => r[1]), 0) || 1; return el('ul', {class: 'bars'}, rows.map(([name, value, words = num(value)]) => el('li', {}, el('span', {}, name), el('i', {'aria-hidden': 'true', style: `--w:${Math.max(0, 100 * value / most)}%`}), el('b', {}, words)))); };
// photo(src, 'words') is a small picture that opens large; attached(src, name) is that for a picture and a download for any other file
const photo = (src, words) => el('button', {type: 'button', class: 'thumb', 'aria-label': words || W.photo, onclick: () => dialog(words || W.photo, () => el('img', {class: 'large', src, alt: words || W.photo}))}, el('img', {class: 'pic', src, alt: '', loading: 'lazy'}));
const attached = (src, name) => /\.(jpe?g|png|webp)$/i.test(name) ? photo(src, name) : el('a', {href: src, download: name}, name);

// ----- the frame: title, tabs, actions, notes -----
/* frame({title, tabs:[{id,label,draw,when}], actions:[nodes]|fn, notes:fn, first: () => id}) -> {draw, go(id), tab} */
let waiting = 0; // pictures still being read: nothing is drawn until the data is whole
let guests = false; // the guest screen is up: nothing on it undoes, shows or downloads what staff keep
const typing = () => !!document.querySelector('dialog[open]') || [...document.querySelectorAll('main form')].some(f => f.unsaved);
/* frame({title, tabs, actions, notes, first, guest: ['id of a tab', s]}): the guest tab opens first and stands alone; the staff number of s.lock() guards the way out of it. */
function frame({title, tabs, actions = [], notes, first, guest: [door, store] = []}) {
  const h1 = el('h1'), nav = el('nav', {class: 'row'}), acts = el('div', {class: 'row'}), main = el('main', {class: 'wrap'}), of = x => typeof x === 'function' ? x() : x;
  document.body.prepend(el('header', {id: 'top'}, el('div', {class: 'wrap'}, h1, nav, acts)), main);
  let day = today(), used = Date.now(), wrong = 0, shut = 0;
  const staff = () => {
    const on = () => f.go((tabs.find(t => t.id !== door && (!t.when || t.when())) || tabs[0]).id);
    if (!store || !store.pin()) { on(); return; }
    dialog(W.staff, d => form({fields: [{name: 'pin', label: W.pin, type: 'password', need: true, auto: 'off', attrs: {inputmode: 'numeric'}}], label: W.staff, submit(v) {
      if (Date.now() < shut) throw {message: W.pinWait, field: 'pin'};
      if (v.pin !== store.pin()) { if (++wrong % 5 === 0) shut = Date.now() + 30000; throw {message: W.pinBad, field: 'pin'}; }
      wrong = 0; used = Date.now(); d.close(); on();
    }}));
  };
  const f = {tab: null, title: '', mark: 0, late: false, go(id) { f.tab = id; if (id === door) { place.hidden = true; for (const d of document.querySelectorAll('dialog[open]')) d.close(); } f.draw(); scrollTo(0, 0); }, draw() {
    if (waiting) return;
    f.late = false; day = today();
    const shown = tabs.filter(t => !t.when || t.when());
    if (!f.tab && (door || first)) f.tab = door || first();
    if (!shown.some(t => t.id === f.tab)) f.tab = shown[0].id;
    h1.textContent = f.title = of(title); document.title = (f.mark ? `(${f.mark}) ` : '') + f.title;
    guests = f.tab === door; document.body.classList.toggle('guests', guests);
    draw(nav, guests ? button(W.staff, staff, 'plain') : shown.length > 1 && shown.map(t => el('button', {type: 'button', 'data-k': t.id, ...(t.id === f.tab ? {'aria-current': 'page'} : {}), onclick: () => f.go(t.id)}, of(t.label))));
    tabNow = f.tab; draw(acts, !guests && of(actions)); draw(main, !guests && notes && notes(), !guests && store && !store.pin() && el('p', {class: 'note noprint'}, W.open), shown.find(t => t.id === f.tab).draw());
  }};
  // A page left open goes on to the new day, and a screen staff left goes back to the guests.
  const look = () => {
    if (guests && typing() && Date.now() - used > 120000) { used = Date.now(); f.go(door); return; }  // what a guest typed and left is not for the next one
    if (store && !guests && store.pin() && Date.now() - used > 180000) { f.go(door); return; }
    if ((f.late || today() !== day) && f.tab && !typing()) f.draw();
  };
  for (const e of ['pointerdown', 'keydown']) addEventListener(e, () => { used = Date.now(); }, true);
  setInterval(look, 5000); document.addEventListener('visibilitychange', look);
  frame.now = f;
  return f;
}

// ----- data in this browser, with undo and backup -----
/* localStorage holds about 5 MB, a few dozen pictures. A picture goes to IndexedDB, which holds far more, before the entry
   that shows it is saved, and the saved text names it. Where IndexedDB is refused the picture stays in the text. */
let shelf = null;
function pictures(key) {
  const ids = new Map(); let open;
  const db = () => open || (open = new Promise((ok, no) => { const r = indexedDB.open(key + '-pictures', 1); r.onupgradeneeded = () => r.result.createObjectStore('p'); r.onsuccess = () => ok(r.result); r.onerror = r.onblocked = () => no(r.error); }));
  const run = async (mode, work) => { const t = (await db()).transaction('p', mode), got = work(t.objectStore('p')); return new Promise((ok, no) => { t.oncomplete = () => ok(got && got.result); t.onerror = t.onabort = () => no(t.error); }); };
  const isPicture = x => typeof x === 'string' && x.startsWith('data:image/');
  return {
    async put(data) { if (!ids.has(data)) try { const id = 'idb:' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 10); await run('readwrite', p => p.put(data, id)); ids.set(data, id); } catch {} },
    async putAll(v) { const all = []; JSON.stringify(v, (k, x) => { if (isPicture(x)) all.push(x); return x; }); for (const x of all) await this.put(x); },
    text: v => JSON.stringify(v, (k, x) => isPicture(x) && ids.get(x) || x),
    async fill(raw, tidy) {
      const names = await run('readonly', p => p.getAllKeys()), all = new Map((await run('readonly', p => p.getAll())).map((x, i) => [names[i], x]));
      for (const [id, x] of all) ids.set(x, id);
      const old = names.filter(id => tidy && !raw.includes(id) && Date.now() - parseInt(id.slice(4), 36) > 7 * 864e5); // what an undo in another tab may still need stays a week
      if (old.length) run('readwrite', p => { for (const id of old) { ids.delete(all.get(id)); p.delete(id); } }).catch(() => {});
      return JSON.parse(raw, (k, x) => typeof x === 'string' && x.startsWith('idb:') ? all.get(x) || '' : x);
    },
  };
}
/* const s = local({key, fresh, clean, draw}); s.v is the data; s.change(v => newV, 'message') returns false and changes nothing when it cannot be saved. */
function local({key, fresh, clean, draw: redraw}) {
  let memory = false, notice = null, past = [], next = [], last = '', stuck = false, seen = null;
  const pics = shelf = pictures(key);
  const write = v => { if (memory) return true; if (stuck) return false; try { const t = pics.text(v); localStorage.setItem(key, t); seen = t; return true; } catch { return false; } };
  // Another window of this page may have saved a moment ago: its entry is taken in before this one is added.
  const catchUp = () => { if (memory || stuck) return; let t = null; try { t = localStorage.getItem(key); } catch {} if (t && t !== seen && !t.includes('"idb:')) { const v = parse(t); if (v) { s.v = v; seen = t; past = []; next = []; } } };
  const later = () => { if (frame.now && typing()) frame.now.late = true; else redraw(); };
  const shape = v => { try { return v && typeof v === 'object' ? clean(v) : null; } catch { return null; } };
  const parse = t => { try { return shape(JSON.parse(t)); } catch { return null; } };
  // The state a saved text stands for: at once, or after its pictures are read.
  const take = (raw, tidy, then) => {
    if (!raw.includes('"idb:')) return then(parse(raw));
    waiting++;
    pics.fill(raw, tidy).then(v => then(shape(v)), () => { stuck = true; notice = W.lostPictures; then(shape(JSON.parse(raw.replace(/"idb:[^"]*"/g, '""')))); }).finally(() => { waiting--; redraw(); });
  };
  const s = {v: fresh(), saved: true,
    change(work, words, same = '') {
      catchUp();
      const v = work(structuredClone(s.v));
      if (!v) return false;
      if (!write(v)) { notice = stuck ? W.lostPictures : W.full; redraw(); toast(notice); return false; }
      if (!same || same !== last) past.push(s.v);
      if (past.length > 100) past.shift();
      last = same; next = []; s.v = v; notice = memory ? W.memory : null; since(since() + 1); redraw();
      if (words) toast(words, guests ? null : s.undo);
      return true;
    },
    step(from, to, words) { if (!from.length) return; const v = from[from.length - 1]; if (!write(v)) { toast(stuck ? W.lostPictures : W.full); return; } from.pop(); to.push(s.v); s.v = v; last = ''; redraw(); toast(words); },
    undo: () => s.step(past, next, W.undone), redo: () => s.step(next, past, W.redone),
    buttons: () => [button(W.undo, s.undo, '', {disabled: !past.length}), button(W.redo, s.redo, '', {disabled: !next.length})],
    note: () => [notice && el('p', {class: 'note', role: 'alert'}, notice), aside() && el('div', {class: 'note row sp'}, W.broken, el('div', {class: 'row'}, button(W.brokenGet, () => download(key + '-unreadable.txt', aside())), button(W.close, () => { localStorage.removeItem(key + '-unreadable'); redraw(); }))),
      due() && el('div', {class: 'mute row sp noprint'}, W.due(since()), el('div', {class: 'row'}, button(W.get, s.backup), button(W.later, () => { since(0); redraw(); }, 'plain')))],
    backup() { download(`${key}-${today()}.json`, JSON.stringify(s.v), 'application/json'); try { localStorage.setItem(key + '-backup', today()); } catch {} since(0); redraw(); },
    pin() { try { return localStorage.getItem(key + '-pin') || ''; } catch { return ''; } },
    lock: () => el('section', {class: 'card stack'}, el('h2', {}, W.pin), el('p', {class: 'mute'}, W.lockText),
      form({fields: [{name: 'pin', label: W.pinNew, type: 'password', need: true, auto: 'new-password', hint: W.pinHint, attrs: {inputmode: 'numeric'}, check: x => /^\d{4,12}$/.test(x) ? '' : W.pinLike}], submit(v) { localStorage.setItem(key + '-pin', v.pin); redraw(); toast(W.pinSet); },
        more: s.pin() ? [button(W.pinOff, () => { localStorage.removeItem(key + '-pin'); redraw(); toast(W.pinGone); })] : []})),
    panel() {
      const at = saved();
      const file = el('input', {type: 'file', accept: '.json,application/json', class: 'sr', tabindex: '-1', 'aria-label': W.put});
      file.addEventListener('change', async () => {
        const v = file.files[0] && parse(await file.files[0].text()); file.value = '';
        if (!v) { toast(W.notBackup); return; }
        if (await ask(W.putAsk, W.put)) { await pics.putAll(v); s.change(() => v, W.restored); }
      });
      return el('section', {class: 'card stack'}, el('h2', {}, W.backup), el('p', {class: 'mute'}, W.backupText + ' ' + (at ? W.last(showDay(at)) : W.never) + ' ' + W.moved),
        el('div', {class: 'row'}, button(W.get, s.backup, 'main'), button(W.put, () => file.click()), file, button(W.clear, async () => { if (await ask(W.clearAsk, W.clear)) s.change(() => fresh(), W.cleared); }, 'bad')));
    }};
  // After twenty changes and a month without a backup, a line on every tab offers one.
  const saved = () => { try { return localStorage.getItem(key + '-backup') || ''; } catch { return ''; } };
  const since = n => { try { if (n === undefined) return Number(localStorage.getItem(key + '-since')) || 0; localStorage.setItem(key + '-since', n); } catch { return 0; } };
  const due = () => !memory && since() >= 20 && (!saved() || saved() < today(-30));
  const aside = () => { try { return localStorage.getItem(key + '-unreadable'); } catch { return null; } };
  // Three cases: storage works, storage is refused altogether (keep in memory and say so), storage is full (each change says so).
  let raw = null;
  try { if (location.hash === '#new-number') localStorage.removeItem(key + '-pin'); raw = seen = localStorage.getItem(key); if (raw == null) { localStorage.setItem(key + '-try', '1'); localStorage.removeItem(key + '-try'); } }
  catch { memory = true; notice = W.memory; }
  if (raw != null) take(raw, !aside(), v => { if (v) s.v = v; else try { localStorage.removeItem(key); localStorage.setItem(key + '-unreadable', raw); } catch {} });
  addEventListener('storage', e => { if (e.key !== key) return; seen = e.newValue; take(e.newValue || 'null', false, v => { s.v = v || fresh(); past = []; next = []; later(); }); });
  addEventListener('keydown', e => {
    if (guests || !(e.ctrlKey || e.metaKey) || e.altKey || document.querySelector('dialog[open]') || e.target.matches('input,textarea,select')) return;
    const k = e.key.toLowerCase(); if (k !== 'z' && k !== 'y') return;
    e.preventDefault(); if (k === 'y' || e.shiftKey) s.redo(); else s.undo();
  });
  return s;
}

Object.assign(window, {$, el, button, draw, toast, dialog, ask, form, frame, local, search, match, calendar, bars, photo, attached, copy, table, today, addDays, daysTo, showDay, showTime, ago, num, money, josa, download, csv, toNumber, shrink, said});
})();
