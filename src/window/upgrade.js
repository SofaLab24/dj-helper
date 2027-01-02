// Upgrades, and back to the old tracks

// ---------------------------------------------- an upgrade: it's found, checked and put into the playlists with one press

let stopping = false;
const just = new Set();                          // the tracks that rekordbox didn't analyze yet, as far as we know: what went in since the app was opened
async function upgrade(tracks, place = at.id ?? null) {
  again = () => upgrade(tracks, place);
  if (refused && !tracks.every(yours)) return login(refused);
  if (!tracks.length) return;
  const was = working();
  for (const r of tracks) { r.job = { state: 'waiting', text: '' }; paint(r); }
  bar(); info();
  const why = await pywebview.api.upgrade(tracks.map(r => r.path), place);
  if (why) for (const r of tracks) { r.job = null; paint(r); }
  if (why) { bar(); info(); return why === 'login' ? login('') : say(why); }
  if (!was) begun();
  await follow();
}
async function sameEverywhere(list, place = at.id ?? null) {
  if (!list.length) return;
  const was = working();
  for (const s of list) for (const f of [s.winner, ...s.olds]) { f.job = { state: 'waiting', text: '' }; paint(f); }
  bar(); info();
  const why = await pywebview.api.same_everywhere(list.map(s => [s.winner.path, s.olds.map(o => o.path)]), place);
  if (why) { for (const s of list) for (const f of [s.winner, ...s.olds]) { f.job = null; paint(f); } bar(); info(); return say(why); }
  if (!was) begun({ goal: { sound: 'same' } });
  await follow();
}
const convertTracks = (tracks, place = at.id ?? null) => sameEverywhere(tracks.map(convertItem), place);
function begun(what) { run = { ...what, state: 'working' }; tally = 0; unknown.clear(); closed = ''; past = false; if (at === acts) askActs(); }       // it may be over before the first look at it
async function answer({ path }, what, alone = false) {       // good or fake, use or keep, and '' takes back what was said. alone: without Soulseek. Keep both also says in which playlist it was pressed
  const r = { path }, now = await pywebview.api.answer(path, what, alone, ...what === 'keep' && known(path)?.job?.ask === 'same' ? [at.id ?? null] : []), fresh = now.rows;
  if (typeof now === 'string') return say(now);
  for (const f of fresh) {
    const x = all.find(x => x.path === f.path);
    if (!x) continue;
    if (rows.includes(x)) x.kept ??= { ...x };   // it stays where it was decided
    Object.assign(x, f); if (rests(x)) x.job = null;       // something else is wanted now
    paint(x);
  }
  if (fresh.length) { askVersions(); numbers(); if (!adding) { if (fresh.some(f => kin.has(f.path.toLowerCase()))) render(); else { chips(); bar(); info(); } } }      // the row may be about another file now
  const told = () => say(`You said it's ${what}.${alone ? ` ${run.name} gets ready without Soulseek.` : ''}`, 8000, () => { if ($('gig').open) $('gigClose').focus({ preventScroll: true }); answer(r, ''); });
  if (now.login) {                               // it's remembered already, but the gig asks until it can go on
    let on = false; const go = skip => () => { on = true; return answer(r, what, skip); };
    again = go(false); $('login').addEventListener('close', () => on || told(), { once: true });
    return login('', go(true));
  }
  if (fresh.length) { if (what) told(); else say(''); }
  if (!now.gig) return;                          // no run waits for it
  if (!working()) begun(run);
  await follow();
}
async function stop() {
  stopping = true; bar(); banner(); drawGig();
  await pywebview.api.stop_getting_ready();
  await follow();
}

async function stopTrack(path) { await pywebview.api.stop_track(path); await follow(); await recall(); }       // the others go on

const looking = () => ['connecting', 'working', 'pausing', 'rekordbox'].includes(finding.state);
async function follow() {                        // what happened since the last time. Every second while there is work. The new tracks come first, because one of them can turn into an upgrade
  const turn = follow.turn = (follow.turn || 0) + 1, list = all, was = working();
  const found = await pywebview.api.finding(), now = await pywebview.api.getting_ready(), news = scan ? [] : await pywebview.api.changed(seen);
  const copies_ = (was && !['working', 'rekordbox'].includes(now.state) || news.length) && await pywebview.api.copies();
  if (turn !== follow.turn || list !== all) return;       // a newer answer is on its way
  const before = finding, going = live();
  run = now; finding = found; made = copies_ || made;
  if (!working()) stopping = false;
  clearTimeout(follow.t);
  if (working() || looking()) follow.t = setTimeout(follow, 1000);
  seen += news.length;
  for (const n of news) { if (n.new !== false) { just.add(n.rows.at(-1).path); if (n.old) unknown.add(n.rows.at(-1).path); } if (n.old) { if (run.goal?.sound !== 'upgrade' || (n.how ?? 'Replaced') === 'Replaced') tally++; joined.delete(n.old); } else if (n.twin) past = true; else { past = true; joined.set(n.rows[0].path, n.new); } renew(all.find(r => r.path === n.old), n.rows, n.twin); }
  const left = all.filter(busy);
  lay(); if (attach() || news.length || copies_) askVersions();
  stock(); drawGig(); pulse();
  const goes = live();
  if (at === acts && (news.length || going.some(a => !goes.includes(a)))) askActs(); else drawActs();
  const fresh = joined.size && !coming().some(v => v.adds) ? [...joined.values()] : [];      // when the last one is in
  if (fresh.length) joined.clear();
  if (fresh.length && (gigging() || !was || working())) say(went(0, fresh));
  if ((was || tally) && !working()) { askOlds(); over(left, fresh); tally = 0; unknown.clear(); }
  else if (finding.state === 'login' && !['login', 'idle'].includes(before.state)) { refused = finding.text; login(refused); }
}
function attach() {                              // gives each track what the run says about it. -> whether something is asked now, or not anymore
  const jobs = new Map(), done = !alive();
  if (!gigging()) for (const t of run.tracks || []) { jobs.set(t.path, t); for (const p of t.olds || []) jobs.set(p, t); }
  let other = false;
  for (const r of all) {
    const t = jobs.get(r.path), had = asks(r);
    if (t && !(done && t.state !== 'ready')) r.job = t; else if (!settled(r)) r.job = null;
    if (r.back && r.job && settled(r) && !r.job.text) r.job = null;       // that was before the Undo
    if (had !== asks(r)) { other = true; if (rows.includes(r)) r.kept ??= { ...r }; }     // it stays where it was
    paint(r);
  }
  numbers(); banner(); gigButton();
  if (!adding && at !== acts) if (other) render(); else { chips(); bar(); info(); }
  return other;
}
function went(upgraded, added) {                 // unknown: the files of the upgraded ones that rekordbox didn't have before. added: for each of them, whether rekordbox didn't have it before. Only then it needs to be analyzed
  const what = [upgraded && `${plural(upgraded, 'track')} upgraded`, added.length && `${plural(added.length, 'track')} added`].filter(Boolean).join(', ');
  const n = Math.min(upgraded, unknown.size) + added.filter(Boolean).length, one = n === 1, them = n < upgraded + added.length ? `the new one${one ? '' : 's'}` : one ? 'it' : 'them';
  return what && `${what}.${n ? ` In rekordbox, select ${them} and choose Analyze Track.` : ''}`;
}
async function recall(anew = false) {            // why a track is left out, for those that say nothing now. anew: for all, because a gig also finds out what nobody has, and asks
  const list = all, why = await pywebview.api.tried();
  if (list !== all) return;
  for (const r of all) if (anew ? !busy(r) && !asks(r) : !r.job) { if (rests(r)) r.job = null; leave(r, why[r.path]); paint(r); }
  pulse(); drawActs();                           // it may remind of cues again
  if (!adding) { bar(); info(); }
}
function over(left, added) {
  recall(gigging());
  if (gigging()) return gigOver();
  const asking = all.filter(asks), ears = new Set(asking.map(r => r.job)).size, there = at === acts || adding && asking.every(r => shelved.some(v => v.own === r));      // there: you see the question already
  if (run.login) {
    refused = run.text; again = () => upgrade(left.filter(r => all.includes(r)));
    return login(refused);
  }
  if (unifying()) {
    const tracks = run.tracks || [], finished = tracks.filter(t => t.state === 'ready' && !t.text && !t.target), done = finished.length;
    const allAiff = done && finished.every(t => t.do === 'aiff'), anyAiff = finished.some(t => t.do === 'aiff');
    const analyze = anyAiff ? ` In rekordbox, select ${done === 1 ? 'it' : allAiff ? 'them' : 'the new ones'} and choose Analyze Track.` : '';
    const text = [done && `${allAiff ? `${plural(done, 'track')} converted to AIFF.` : `${plural(done, 'track')} now ${done === 1 ? 'uses' : 'use'} the same file everywhere.`}${analyze}`, ears && `${needsYou(ears)}${there ? '' : ': look in Activity'}.`];
    const both = tracks.filter(t => /Set the cues$/.test(t.text) && known(t.target)), one = both.length === 1 && known(both[0].target);
    if (both.length) text.push(one ? `${just.has(one.path) ? 'In rekordbox, choose Analyze Track, then set' : 'Set'} the cues on the ${format(one.name)}${just.has(one.path) ? '' : ' in rekordbox'}. It's in ${placeOf(one)}.` : `Set the cues on ${both.length} new files in rekordbox.`);
    if (done || ears || both.length) say(text.filter(Boolean).join(' '));
    return;
  }
  const text = [went(tally, added), ears && `${needs(ears)}${there ? '' : ': look in Activity'}.`];
  if (tally || added.length || ears) say(text.filter(Boolean).join(' '));
}
function banner() {                              // what the owner has to do, or why it waits
  const pauses = ['pausing', 'problem', 'rekordbox'].includes(finding.state) && finding.text;
  const there = gigging() && gig?.view === 'run';       // the export window says it already
  const ofRun = !there && (working() || run.state === 'failed' && !run.login) && run.text, text = ofRun || pauses || '';
  const works = ofRun ? working() : ['pausing', 'rekordbox'].includes(finding.state), its = ofRun || working() && finding.state === 'pausing', ends = its ? stopping : quitting;
  const [line, b] = $('banner').children;
  $('banner').hidden = !text || !works && text === closed; $('banner').classList.toggle('warn', (ofRun ? run : finding).state === 'rekordbox');
  if (line.textContent !== text) line.textContent = text;
  b.textContent = !works ? 'Close' : ends ? 'Stopping' : 'Stop'; b.disabled = works && ends; b.hidden = adding && works && !its && [...versions.values()].some(v => v.active);      // there is one above the versions
  b.onclick = !works ? () => { closed = text; banner(); } : its ? stop : () => quit();
}

// ---------------------------------------------- back to the old ones

async function takeBack(tracks, lists = here(), ...gig) {   // one by one, until something is in the way. lists: also when another playlist is opened in the meantime. gig: true for all that a gig changed
  if (undoing) return;
  const list = all;
  let n = 0, why = '', out = '';                 // out: where a new track was taken out of
  undoing = true;
  try {
    for (let r of tracks) {
      r.doing = 'Undoing'; paint(r); bar(); info(); if (adding) versions.forEach(tell);
      const added = r.became === 'Added';
      const rows = await pywebview.api.undo(r.path, lists, ...gig);
      r.doing = '';
      if (all !== list) return;
      if (typeof rows === 'string') why = rows; else if (rows.length) { n++; joined.delete(r.path); out = added && (rows[0].away && !r.lists.length ? 'rekordbox' : 'the playlist'); renew(r, rows); }
      paint(r); info();
      if (why) break;
    }
  } finally { undoing = false; }
  if (n) past = true;
  if (n && versions.size) finding = await pywebview.api.finding();       // the file of a new track is somewhere else now
  if (all !== list) return;
  if (n) await copies();
  if (all !== list) return;
  stock(); bar(); gigButton(); askOlds(); askVersions();
  if (at === acts) askActs();
  say([n && (out ? `It's out of ${out} again` : n === 1 ? 'The old one is back' : `${n} tracks are back as they were`), why].filter(Boolean).join('. '));
}

// ---------------------------------------------- the old versions, which go to the Recycle Bin

let olds = [], binning = false;                  // what the app says about the files that have a better one of the same track, and whether some are being deleted
const several = r => upgraded(r) || kin.get(r.path.toLowerCase())?.length > 1;
const oldsOf = r => working() || r.copy ? [] : olds.filter(o => o.track.some(p => p.toLowerCase() === r.path.toLowerCase()));
function askOlds(ms = 0) {                       // only when they are shown, because the app copies the library for it
  const list = all, turn = askOlds.turn = (askOlds.turn || 0) + 1;
  clearTimeout(askOlds.t);
  if (scan || adding || working() || folder !== LIBRARY || at !== acts && !(opened && onRight() && several(onRight()))) return;
  askOlds.t = setTimeout(async () => {
    const found = await pywebview.api.old_versions();
    if (list !== all || turn !== askOlds.turn) return;      // that was about another list, or before the last change
    olds = typeof found === 'string' ? [] : found;
    bar(); info();
    if (typeof found === 'string') say(found);
  }, ms);
}
async function discard(them, cues = false, doubt = false) {      // cues: also when it has more than the file that stays. doubt: also when it may not be the same track
  if (undoing) return;
  const list = all;
  let done, away = false;
  askOlds.turn++; undoing = binning = true; bar(); info();
  try { done = await pywebview.api.delete_old(them.map(o => o.old), cues, doubt); } finally { undoing = binning = false; }
  olds = olds.filter(o => !them.some(t => t.old === o.old));   // askOlds() says which ones are still there
  for (const f of list === all ? done.rows : []) {
    const x = all.find(x => x.path === f.path);
    if (!x) continue;
    if (f.away) {                                // it had a row, or was in the one of its track
      away = true; all.splice(all.indexOf(x), 1);
      if (cur === x) cur = all.find(y => trackOf(y) === trackOf(x)) || null;
      continue;
    }
    if (rows.includes(x)) x.kept ??= { ...x };   // it stays until another list
    Object.assign(x, f); paint(x);
  }
  say(done.text, 20000); askVersions();
  if (adding) return;
  if (away) { numbers(); render(); }
  chips(); bar(); info(); askOlds();
}

function renew(r, fresh, twin) {                 // the tracks that are different now. A new one takes the place of r in the list, and without r it goes to the end. twin: the path of another file of its track
  const was = r && seenAs(r), i = rows.indexOf(r), shown = i >= 0, others = [], stays = cur?.box?.contains(document.activeElement) || cur === r && $('draw').contains(document.activeElement) && fresh[0].away;
  if (twin && !kin.has(twin.toLowerCase())) kin.set(twin.toLowerCase(), [twin]);
  const keep = was && { ...was, kept: null }, track = kin.get((r?.path || twin)?.toLowerCase());
  for (const f of track ? fresh : []) if (!f.doubt && !kin.has(f.path.toLowerCase())) { track.push(f.path); kin.set(f.path.toLowerCase(), track); }      // askVersions() asks for sure, but the row stays one until then
  for (const f of fresh) {
    let x = all.find(x => x.path === f.path);
    if (!x) all.push(x = {});
    if (!r) for (const p of playlists) if (f.lists.includes(p.id) && !x.lists?.includes(p.id)) p.order.set(f.path, twin && p.order.has(twin) ? p.order.get(twin) + .5 : [...p.order.values()].reduce((a, b) => Math.max(a, b), -1) + 1);      // below its twin, like in rekordbox
    x.box?.remove();
    Object.assign(x, f, { box: null, text: null, words: null, key: null }); settle(x);
    if (f.away) all.splice(all.indexOf(x), 1);
    if (x === r) continue;
    others.push(x); x.job = null; leave(x, x.tried);
    for (const p of playlists) if (r && p.order.has(r.path) && !p.order.has(x.path)) p.order.set(x.path, p.order.get(r.path));
    if (shown && !rows.includes(x)) x.kept = keep;
  }
  if (cur === r && r) cur = all.includes(r) && inside(at).includes(r) && !shown ? r : others[0] || r;
  if (scan || adding || at === acts) return;
  const top = $('list').scrollTop;
  numbers(); render(); $('list').scrollTop = top;
  const next = cur || rows[Math.min(i, rows.length - 1)];       // the one below, when it's gone
  if (stays && next && !next.box.contains(document.activeElement)) focusOn(next);
}
