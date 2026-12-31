// The login, the settings, the buttons and keys, and the start. The last one, because it needs functions of all the others

// ---------------------------------------------- the login

async function login(wrong, skip = null) {       // the same window for logging in, and for what is there after that. skip: goes on without it
  const share = await account(), inside = name && !wrong;
  $('loginTitle').textContent = inside ? name : 'Log in to Soulseek';
  $('wrong').textContent = wrong; $('wrong').hidden = !wrong;
  document.querySelectorAll('#login .fresh').forEach(e => e.hidden = inside);
  $('skip').hidden = !skip; $('skip').onclick = () => { $('login').close(); skip(); };
  $('user').value = name; $('password').value = '';
  shared(share); $('later').hidden = !looking() && !working(); $('logout').hidden = !inside;
  if (!$('login').open) $('login').showModal();
  if (!inside) $(name ? 'password' : 'user').focus();
}
async function account() {
  const a = await pywebview.api.account();
  name = a.name;
  return a.share;
}
function shared(share) { $('share').textContent = share || 'Nothing is shared'; $('unshare').hidden = !share; }
$('loginForm').onsubmit = async e => {
  e.preventDefault();
  const typed = $('password').value; $('password').value = '';
  const wrong = await pywebview.api.log_in($('user').value, typed);
  if (wrong) { $('wrong').textContent = wrong; $('wrong').hidden = false; return; }
  refused = ''; $('login').close(); await account(); again?.();
};
$('login').onclose = () => $('password').value = '';
$('cancel').onclick = () => $('login').close();
$('logout').onclick = async () => {
  $('logout').disabled = true;
  await pywebview.api.log_out();
  $('logout').disabled = false; $('login').close(); await account(); follow();
};
const sharing = async change => { await change(); shared(await account()); };      // what is typed stays
$('pickShare').onclick = () => sharing(pywebview.api.choose_share);
$('unshare').onclick = () => sharing(pywebview.api.share_nothing);

// ---------------------------------------------- settings

function settings(on) {
  $('panel').hidden = !on; $('settings').setAttribute('aria-expanded', on);
  if (!on) return;
  const mine = folder === LIBRARY, act = (id, text, act) => { const b = button('pl', id, '', () => { settings(false); act(); }); b.append(el('span', 'cut', text)); b.title = text; return b; };
  const about = el('p', 'sm cut', `${mine ? 'rekordbox library' : whole.full}. ${scan ? 'Checking' : checked}`);
  about.title = mine ? library.path : folder;
  $('panel').replaceChildren(about, ...scan ? [] : [act('again', 'Look again', lookAgain)], ...!mine && library.path ? [act('lib', 'My rekordbox library', openLibrary)] : [],
    act('lib', library.path ? 'Another library' : 'Find my rekordbox library', chooseLibrary), act('folder', mine ? 'Check a folder' : 'Check another folder', chooseFolder),
    act('user', name ? `Soulseek: ${name}` : 'Soulseek', () => { again = null; login(''); }));
  $('panel').querySelector('button').focus();
}
async function openLibrary() { await pywebview.api.library(); begin(); }
async function lookAgain() { const stay = at.id ?? at.playlist; if (folder === LIBRARY) await pywebview.api.library(); else await pywebview.api.scan(folder); begin(stay); }
async function chooseFolder() { if (await pywebview.api.choose()) begin(); }
async function chooseLibrary() {
  const why = await pywebview.api.choose_library();
  if (why) { $('note').textContent = why; if (!$('window').hidden) say(why); }
  else if (why === '') { await showLibrary(); openLibrary(); }
}
async function showLibrary() {                   // without rekordbox on this PC, folders are the main way in
  library = await pywebview.api.which_library();
  const { path, chosen } = library;
  $('open').hidden = !path; $('open').replaceChildren(icon('lib'), 'My rekordbox library');
  $('pick').classList.toggle('go', !path); $('pick').replaceChildren(icon('folder'), 'Check a folder');
  $('other').textContent = chosen ? `Another library than ${path}` : path ? 'Another library' : 'Find my rekordbox library';
}

// ---------------------------------------------- buttons and keys

$('open').onclick = openLibrary; $('pick').onclick = chooseFolder; $('other').onclick = chooseLibrary;
$('settings').onclick = () => settings($('panel').hidden);
$('halt').onclick = () => pywebview.api.cancel();
$('toNew').onclick = () => toNew('');
$('done').onclick = back;
$('more').onclick = () => toNew($('search').value.trim());
$('ask').onsubmit = e => { e.preventDefault(); $('new').select(); if ($('new').value.trim()) seek($('new').value.trim()); };
$('search').oninput = () => { render(); $('list').scrollTop = 0; };
$('find').oninput = narrow;
$('save').onclick = async () => { const text = await pywebview.api.export(`${at.full} fake`, rows.map(r => r.path)); if (text) say(text); };
addEventListener('pointerdown', e => { if (!$('panel').hidden && !$('panel').contains(e.target) && !$('settings').contains(e.target)) settings(false); });
for (const id of ['rows', 'versions', 'doings']) $(id).addEventListener('focusin', e => { const r = e.target.closest('.item')?.r; if (r && r !== cur) { cur = r; tab(r); info(); } });

addEventListener('keydown', e => {
  if ($('window').hidden || document.querySelector('dialog[open]')) return;      // that one closes by itself
  const t = e.target, typing = t.matches('input'), by = { ArrowDown: 1, ArrowUp: -1 }[e.key], row = t.matches('.item') && cur, first = $('find').value.trim() && lookup()[0];
  const shown = [...$('lists').querySelectorAll('.pl:not([hidden])')], menu = [...$('panel').querySelectorAll('button')];
  const act = e.key === 'Escape' ? (!$('panel').hidden ? () => { settings(false); $('settings').focus(); } : opened ? shut : typing && t.value ? null : adding ? back : null)
    : e.ctrlKey ? (e.code === 'KeyF' ? () => $(adding ? 'new' : 'search').select() : null)
    : t === $('find') ? (e.key === 'Enter' && first ? () => { go(first); first.button.focus(); } : by > 0 ? () => (shown.includes(at.button) ? at.button : shown[0])?.focus() : null)
    : by && $('panel').contains(t) ? () => menu[menu.indexOf(t) + by]?.focus()
    : by && $('lists').contains(t) ? () => shown[shown.indexOf(t) + by]?.focus()
    : by && !$('draw').contains(t) && (!typing || by > 0) ? () => step(by)
    : !row ? null
    : e.key === ' ' ? () => { const r = onRight(), path = adding ? heard(row) : at === acts && row.new || r && r.verdict !== 'MISSING' && r.path; if (path) pywebview.api.play(path); }
    : e.key === 'Enter' ? () => { if (!adding && row.open) row.open(); else if (!adding) { opened = true; info(); } else if (addable(row)) add(row); } : null;
  if (act) { e.preventDefault(); act(); }
});

addEventListener('pywebviewready', async () => {
  await showLibrary();
  account(); pywebview.api.choices().then(c => choice = c || choice);
  if ((await pywebview.api.status(0)).state === 'idle') screen('start'); else begin();     // app.py starts the check by itself
});
