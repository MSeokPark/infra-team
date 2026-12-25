# The base for pages

`app-base.js` and `app-base.css` are tested files that the check copies next to the page: the page loads them and holds only what is its own.

This text says all that is needed to use them, so never open or search them; never write again what they do, never change them, and never copy their code into the page; what they give is a global, so use its name and do not define one like it.

They already see to colours in light and dark, phone width, contrast, focus, screen readers, errors at their field, a message after the second action as after the first, drafts, undo and redo, a full or refused storage, room for hundreds of pictures, unreadable data set aside, backup and restore, and texts in the page's `lang`, `ko` or `en`.

## What there is

- `el(tag, {class, onclick, ...}, ...kids)` builds an element, with text always as text, leaving out what is `null`, `false` or empty but showing a `0`, so a number from a table that decides needs `!!` before its `&&`; `button(label, work, kind, {'aria-label': ...})` waits for its work and shows a failure, `kind` is `main`, `bad`, `plain` or empty, and one that stands on every entry names its entry in `aria-label`.
- `form({fields, value, submit, label, more, draft, clear})` is a checked form; a field is `{name, label, type, need, hint, max, min, options, add, full, list, step, place, check, on}`, its `type` one of `text area number money date time moment month email tel password select radio check picture color`, where `moment` is a date and time, `YYYY-MM-DDTHH:MM`; `options` is a list or `[value, text]` pairs, or a function; `add: true` lets the user add a choice there; `check: (x, all) => 'message' or ''`; `picture` gives a small JPEG as a data URL; an empty number is `null`; `money` takes at most two decimals, or more with a `step`, as for a unit price, and a day outside `min` and `max` is refused; `need` is only for what an entry is useless without, and a needed choice starts on its likely value through `value`; `submit(values)` may throw `{message, field}`, which keeps the form open; `draft: 'name'` keeps what is typed; a form without a `value`, or with `clear: true`, is empty again after saving, except fields with `keep: true`; `more` takes further buttons.
- `dialog(title, d => [nodes])` with `d.close()` and `d.redraw()`; `await ask('Delete it?', 'Delete')`; `toast(words, undo)`.
- `search({place, filters: [{name, label, options}], sorts: [[value, label]], show: v => [nodes]})` is a search box with filters that fold away on a phone, where `v` has `text`, `sort` and the chosen filters, and `match(v.text, item.name, item.note)` finds every word typed.
- `calendar({items, day: x => '2027-02-10' or [first, last], label: x => 'words in the month', show: x => [nodes in the list], add: day => ..., addLabel})` is a month to page through, on a phone too, with the entries of the chosen day under it, for bookings, leave, meals or a schedule; `bars([['This week', 40, '40 h']])` compares a few numbers.
- `photo(src, words)` is a small picture that opens large.
- `frame({title, tabs: [{id, label, draw, when}], actions, notes, first: () => id, guest: ['id', s]})` draws the header, the tabs and the main part from what each `draw()` returns, opening on `first`; `.draw()` draws again and keeps the focus, `.go(id)` changes the tab; a page left open draws itself again on the new day.
- `guest` is for a page that others stand before, such as a waiting list at a door, a visitors' book or a survey: it names the one tab they use, with the storage from `local`; that tab opens first and alone, with large controls and without undo, notices or backup, a button leads to the staff tabs, and `s.lock()`, a card for the settings, sets the number it asks for; so never build a lock or such a screen yourself, and give that tab a form without a `draft`, only what the guest must know of others, such as numbers, never names or phones, and one large choice for each usual case.
- `local({key, fresh, clean, draw})` keeps the data in this browser: `.v`, `.change(v => { ...; return v; }, 'message')`, which gives `false` and changes nothing when it cannot be saved, `.buttons()` for undo and redo, `.note()` for its notices, such as a backup that is due, `.panel()` for the settings card that backs up, restores and clears everything; `clean(v)` returns stored or imported data in the right shape, or `null` when it is something else.
- `today(add)`, `addDays(day, n)`, `daysTo(day)`, `showDay(day)`, `showTime(seconds)`, `ago(seconds)`, `num(n)`, `money(n, 'EUR')`, `josa('사과', '을/를')`, `download(name, text, type)`, `csv(rows)`, and `copy(text, 'Copy the notice')`, a button that copies a text or what a function returns; `table(text, ['Name', 'Phone'])` gives the rows of cells of a list pasted from a spreadsheet, without the first line when it holds one of those headings, so many entries come in through one `area` field; `num(n, 6)` and `money(n, 'EUR', 6)` keep the decimals of a quantity or a unit price as typed, on the screen and in print, so that each line multiplies out, and a total adds the amounts as shown; a day is `YYYY-MM-DD`, and `showDay(day, true)` always shows its year, for a printed list.
- Classes: `card stack row sp grow list cols tiles tile mute empty note tag ok warn bad fields full num scroll sr noprint`; `list` holds many entries, a line each with one button, under an `h2` for each room, day or state where they have one; `cols` is a grid of `card` for the few that show a large picture or several actions, its column width `--col`; `tiles` is a row of `tile`, each a `span` label, its number in a `b` and a `mute` line; `note` is a highlighted warning; in print every button goes but those with `aria-pressed`, so a box to tick is a `button` with `aria-pressed` and a mark as its text, never a colour alone; a table stands in a `scroll`; colours are `--acc --on --soft --ink --mute --line --card --bg --ok --warn --bad`.

## A whole page

```html
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Lending list</title>
<link rel="icon" href="data:,">
<link rel="stylesheet" href="app-base.css">
<style>
:root{--acc:#0b6655}
@media(prefers-color-scheme:dark){:root{--acc:#6fd6bf;--on:#08231d}}
</style>
</head>
<body>
<script id="logic">
const fresh = () => ({v: 1, places: ['Shelf'], items: []});
const clean = s => s.v === 1 && Array.isArray(s.items) && s.items.every(i => typeof i.name === 'string') ? s : null;
const late = (i, day) => !!i.back && i.back < day;
</script>
<script src="app-base.js" onerror="document.body.textContent = 'Keep app-base.js and app-base.css in the same folder as this page.'"></script>
<script>
const s = local({key: 'lending', fresh, clean, draw: () => page.draw()});
const edit = item => dialog(item ? 'Edit' : 'Add', d => form({
  draft: item ? '' : 'item', value: item || {place: s.v.places[0]},
  more: item && button('Delete', () => { if (s.change(v => ({...v, items: v.items.filter(x => x.id !== item.id)}), `${item.name} deleted.`)) d.close(); }, 'bad'),
  fields: [{name: 'name', label: 'Thing', need: true, max: 80, full: true}, {name: 'place', label: 'Place', type: 'select', options: s.v.places, add: true, need: true},
    {name: 'back', label: 'Back on', type: 'date'}],
  submit(x) {
    const ok = s.change(v => {
      if (!v.places.includes(x.place)) v.places.push(x.place);
      if (!item) v.items.push({id: Date.now(), ...x});
      else { const i = v.items.find(i => i.id === item.id); if (!i) throw {message: 'This was deleted meanwhile.'}; Object.assign(i, x); }
      return v;
    }, `${x.name} saved.`);
    if (ok) d.close();
  },
}));
const page = frame({
  title: 'Lending list', notes: s.note, actions: () => [s.buttons(), button('Add', () => edit(), 'main')],
  tabs: [{id: 'list', label: 'Things', draw: () => s.v.items.length
    ? search({place: 'Name', filters: [{name: 'place', label: 'Place', options: s.v.places}], show: v => el('ul', {class: 'list'},
      s.v.items.filter(i => match(v.text, i.name) && (!v.place || i.place === v.place)).map(i => el('li', {},
        el('div', {class: 'grow'}, el('h2', {}, i.name), el('p', {class: 'mute'}, i.place)), late(i, today()) && el('span', {class: 'tag bad'}, 'Late since ' + showDay(i.back)),
        button('Edit', () => edit(i), '', {'aria-label': `Edit ${i.name}`}))))})
    : el('section', {class: 'card empty'}, el('h2', {}, 'What did you lend, and to whom?'), el('div', {class: 'row'}, button('Add the first thing', () => edit(), 'main')))},
  {id: 'settings', label: 'Settings', draw: () => s.panel()}],
});
page.draw();
</script>
</body>
</html>
```

The rules of the product stand in the block with `id="logic"` before the base, touch no page element and use nothing of the base, so that its test can read them.

A site, a game or a page whose look is its own may use the parts it needs, such as `el` and `local`, and its own layout.
