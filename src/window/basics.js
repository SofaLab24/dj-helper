// What the window knows right now, small helpers, and what there is to know about a track

const $ = id => document.getElementById(id);
const LIBRARY = 'your rekordbox library';        // what api.py calls it. Anything else is the path of a folder
const MARKS = { good: 'Good', low: 'Real, but below 320', unsure: 'Not sure', fake: 'Fake', broken: 'Broken', raw: 'Not checked yet' };
const WORTH = { 3: 'Lossless', 2: '320', up: '320 or better', 1: 'Below 320', q2: 'Not sure', q1: 'Not sure' };
const letters = new Intl.Collator(undefined, { numeric: true, sensitivity: 'base' });
const day = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
const clock = new Intl.DateTimeFormat('en-GB', { timeStyle: 'short' });
let all = [], got = 0, seen = 0;                 // the tracks, and how many of the results and of the changes are in there already
let folder = '', library = {}, name = '', checked = '';     // name: of the Soulseek account
let scan = null, timer = 0;                      // the check that is running
let whole = {}, playlists = [], holders = {};    // holders: playlist -> itself and the folders it is in
let at = whole, chip = 'all', sort = '', dir = 1;       // what the list shows
let rows = [], cur = null, opened = false;       // cur: the track with the keyboard on it. opened: whether it's on the right side
let joined = new Map();                          // the tracks that were added since the last time it said so: path -> whether rekordbox didn't have it before
let run = { state: 'idle' }, tally = 0, unknown = new Set(), closed = '';    // the upgrade or the gig, how many tracks it changed, the new files that rekordbox didn't have, and the text that was closed
let finding = { state: 'idle', new: [] }, adding = false, addPlace = whole;    // new tracks, and the playlist they were searched for
let versions = new Map(), folded = new Set(), shelves = '';     // folded: searches that only show what was downloaded, since the next one
let again = null, refused = '';                  // what needed a login, to go on with it after that, and what Soulseek said about the last one
let undoing = false, past = false;              // past: the library is different since the last gig
let choice = { players: [], rekordbox: false };  // what the export window can offer
let made = [], lines = [];                       // the copies as the app lists them, and as places on the left
let gig = null, ghost = null;                    // what the export window shows, and the dashed line of a copy that isn't there yet

function el(tag, cls, text) {                    // text only: file names are never treated as HTML
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
}
function icon(id, cls) {
  const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), use = document.createElementNS('http://www.w3.org/2000/svg', 'use');
  use.setAttribute('href', '#i-' + id); s.setAttribute('aria-hidden', true); s.append(use);
  if (cls) s.classList.add(cls);
  return s;
}
function button(cls, id, text, act) {            // with an icon and a word
  const b = el('button', cls);
  b.type = 'button';
  if (id) b.append(icon(id, ['up', 'check', 'same'].includes(id) ? 'yes' : id === 'play' ? 'play' : ''));
  b.append(text); b.onclick = e => { e.stopPropagation(); act(); };
  return b;
}
function mark(state, title = MARKS[state]) {
  const s = el('span', 'st ' + state, { unsure: '?', broken: '!' }[state]), shape = { good: 'check', low: 'check', fake: 'x' }[state];
  if (shape) s.append(icon(shape));
  s.title = title; s.setAttribute('role', 'img'); s.setAttribute('aria-label', title);
  return s;
}
function bars(worth, cls = '') {
  const s = el('span', `bars b${worth} ${cls}`), title = cls ? 'Not checked yet' : WORTH[worth];
  s.append(el('i'), el('i'), el('i')); s.title = title; s.setAttribute('role', 'img'); s.setAttribute('aria-label', title);
  return s;
}
const screen = id => ['start', 'window'].forEach(s => $(s).hidden = s !== id);
const plain = s => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();   // so "beyonce" finds "Beyoncé"
const finder = typed => { const words = plain(typed).split(/\s+/); return text => words.every(w => text.includes(w)); };   // in any order
const plural = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;
const needs = n => `${n} need${n === 1 ? 's' : ''} your ears`;
const needsYou = n => `${n} need${n === 1 ? 's' : ''} you`;
const and = names => names.length > 1 ? `${names.slice(0, -1).join(', ')} and ${names.at(-1)}` : names.join();
function copyDiff(c) {                           // how the playlist changed since this copy was made
  if (c?.state !== 'changed') return '';
  const parts = [c.added && `${c.added} new`, c.removed && `${c.removed} gone`].filter(Boolean);
  return `The playlist changed: ${parts.length ? parts.join(', ') : 'another order'}`;
}
const length = s => s ? `${Math.floor(Math.round(s) / 60)}:${String(Math.round(s) % 60).padStart(2, '0')}` : '';
const title = r => r.name.replace(/\.\w{2,4}$/, '');
const format = name => /\.(\w{2,4})$/.exec(name)?.[1].toUpperCase() || '';
const lossless = r => r.claims.endsWith(' lossless');
const homes = r => (r.lists || []).map(i => playlists.find(p => p.id === i)).filter(Boolean);
function space(bytes) {                          // counted like in Windows Explorer
  const mb = bytes / 2 ** 20;
  if (mb >= 1023.5) return `${(mb / 1024).toFixed(1)} GB`;
  if (!mb || mb >= .95) return `${Math.round(mb)} MB`;
  return mb >= .05 ? `${mb.toFixed(1)} MB` : `${Math.ceil(bytes / 1024)} KB`;
}
const files = tracks => [...new Map(tracks.map(r => [r.path.toLowerCase(), r])).values()];      // one that the library has twice counts once
const bytes = tracks => files(tracks).reduce((sum, r) => sum + r.size, 0);
const weigh = tracks => `${plural(tracks.size, 'track')}, ${space(bytes([...tracks.values()].flat()))}`;       // from tracksIn(): each track once, with all its files
function fill(box, nodes) {                      // only moves what is in another place, so the focus and the scrolling stay
  const stay = new Set(nodes);
  for (const c of [...box.children]) if (!stay.has(c)) c.remove();
  let next = box.firstChild;
  for (const n of nodes) if (n === next) next = next.nextSibling; else box.insertBefore(n, next);
}
function say(text, ms = 8000, undo) {            // for a moment. undo: what a button next to it does
  $('said').textContent = text; $('said').hidden = !text;
  if (undo) $('said').append(button('pill', 'back', 'Undo', () => { $('said').hidden = true; undo(); }));
  clearTimeout(say.t); say.t = setTimeout(() => $('said').hidden = true, ms);
}

// ---------------------------------------------- what there is to know about a track. api.py says what it is

const alive = () => ['working', 'rekordbox', 'almost'].includes(run.state);
const working = () => ['working', 'rekordbox'].includes(run.state);
const gigging = () => !!run.goal?.sound && !['upgrade', 'same'].includes(run.goal.sound);     // run is an upgrade, same-file or a gig
const unifying = () => run.goal?.sound === 'same';
const mine = p => gigging() && (p.copy ? run.folder === p.copy : run.playlist === p.id);        // whether it belongs to this place
const settled = r => r.job?.state === 'ready';
const asks = r => r.job?.ask === 'new' || r.job?.ask === 'same';          // a better version or cues that the owner has to decide about
const busy = r => !!r.job && !settled(r) && !asks(r);
const here = () => at === whole || at === acts || adding && at.folder ? null : at.holds;      // the playlists that Undo is about. null: all
const canUndo = (r, places = here()) => (r.undo || []).some(lists => !places || lists.some(i => places.includes(i)));
const doubted = r => r.doubt && canUndo(r) ? `${r.doubt}. Listen to it, and press Undo if it's the wrong one` : '';       // the owner chose it, and the sound isn't the same for sure
const upgraded = r => r.upgraded && canUndo(r);
const doubtful = r => r.state === 'unsure' && !r.copy;         // only the owner can say what it is
const can = r => !r.copy && ['fake', 'low', 'broken'].includes(r.state) && !!r.search;
const small = r => !r.copy && r.state === 'good' && r.bars === '2' && !!r.search && !(r.became === 'Converted' && r.was?.state === 'good');       // it's fine, and there may be a lossless one. What a gig made small on purpose has one: Undo
const toAiff = r => folder === LIBRARY && !r.copy && r.state === 'good' && r.bars === '3' && !!r.lists?.length && lossless(r) && (!r.claims.startsWith('AIF') || !!r.problems?.length);      // good WAV, FLAC, Apple Lossless or refused AIFF in a playlist
const rateFor = rate => rate === 44100 || rate === 48000 ? rate : rate && rate % 8000 === 0 ? 48000 : 44100;
const aiffSize = r => Math.trunc((r.seconds || 0) * rateFor(r.rate) * Math.min(2, r.channels || 2) * (r.bits > 16 ? 3 : 2));
const UP = () => folder === LIBRARY ? ['up', 'Upgrade'] : ['down', 'Download'];     // in a folder there is no playlist to put it into
const kindOf = r => asks(r) ? 'unsure' : r.state !== 'good' ? r.state : r.bars === '3' ? 'whole' : 'mp3';     // each track is of one kind: its chip, and its number on the left
const CHIPS = { all: ['All', () => true] };
for (const [kind, text] of Object.entries({ fake: 'Fake', unsure: 'Not sure', low: 'Below 320', broken: 'Broken', mp3: '320', whole: 'Lossless' })) CHIPS[kind] = [text, r => kindOf(r) === kind];

function word(t) {                               // how far it is
  if (t.state === 'downloading') return /(\d+%)/.exec(t.text)?.[1] || 'Waiting';
  return { looking: /^Waiting/.test(t.text) ? 'Waiting' : 'Searching', checking: 'Checking', converting: 'Converting', stopping: 'Stopping' }[t.state] || 'Waiting';
}
function outcome(t) {                            // why there is no better one
  return !t.text ? '' : /^You kept both/.test(t.text) ? 'You kept both' : /^You kept/.test(t.text) ? t.text : /^It can't be converted/.test(t.text) ? "It can't be converted" : /^Nobody has it lossless/.test(t.text) ? 'Nobody has it lossless' : /^Nobody/.test(t.text) ? 'No better one found' : 'Not upgraded';
}
const portion = t => ({ looking: .1, downloading: .1 + .008 * (parseInt(word(t)) || 0), checking: .95, converting: .95, ask: .95, ready: 1, found: 1 }[t.state] || (t.new || /^Nobody/.test(t.text) ? .95 : 0));

function verdict(r) {                            // the sentence on the right side, with the numbers in bold
  const says = lossless(r) ? 'lossless' : r.kbps, b = text => el('b', '', text);
  if (r.verdict === 'MISSING') return ['The file is gone'];
  if (r.verdict === 'ERROR') return ["It can't be read"];
  if (r.stops) return ['Stops at ', b(length(r.stops)), ', should be ', b(length(r.seconds))];
  if (r.said) return [`You said it's ${r.said}`];
  if (r.state === 'fake') return ['Says ', b(says), ', sounds like ', b(r.level)];
  if (r.state === 'unsure') return r.level ? ['Says ', b(says), ', maybe only ', b(r.level)] : ['Hard to tell'];
  return [r.state === 'low' ? 'Low, but honest' : lossless(r) ? 'Really lossless' : r.kbps >= 300 ? 'A real 320' : 'As good as a 320'];
}
