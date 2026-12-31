// The right: one track

function info() {
  const r = onRight(), box = $('draw'), was = document.querySelector('.item.open');
  if (was !== cur?.box || !opened) was?.classList.remove('open');
  if (!r || !opened || adding) { opened = false; box.hidden = true; info.shows = info.path = ''; clearTimeout(info.t); return; }
  cur.box?.classList.add('open'); box.hidden = false;
  const [kind, text, more] = lastOf(r), before = oldOf(r), shows = JSON.stringify([r.path, kind, text, more, r.state, r.said, r.lists, r.job?.new, before, undoing]);
  if (shows === info.shows) return;
  const same = info.path === r.path, focus = box.contains(document.activeElement) && document.activeElement.textContent;
  info.shows = shows; info.path = r.path;
  const close = el('button', 'x'), head = el('h2', '', title(r)), line = el('div', 'say'), sentence = el('span');
  close.append(icon('x')); close.title = 'Close'; close.setAttribute('aria-label', 'Close'); close.onclick = shut;
  sentence.append(...verdict(r)); line.append(mark(r.state), sentence);
  const listen = path => () => pywebview.api.play(path), there = r.verdict !== 'MISSING', doubt = asks(r), act = el('div', 'two'), loose = kind === 'here';
  const old = !doubt && canUndo(r) && (r.became === 'Replaced' ? r.was?.path : before?.old);       // the old version, not what a gig converted
  if (old) act.append(button('big caps', 'play', 'Play old', listen(old)));
  if (there) act.append(button('big caps', 'play', doubt || loose ? 'Play old' : old ? 'Play new' : 'Play', listen(r.path)));
  if (doubt || loose) act.append(button('big caps', 'play', 'Play new', listen(r.job.new)));
  if (doubt) act.append(button('big caps go', '', 'Use new', () => answer(r, 'use')), button('big caps', '', 'Keep old', () => answer(r, 'keep')));
  else if (kind === 'busy') act.append(progress(text));
  else if (doubtful(r)) act.classList.add('three'), act.append(button('big caps', 'check', 'Good', () => answer(r, 'good')), button('big caps', 'x', 'Fake', () => answer(r, 'fake')));
  else if (kind === 'can' || kind === 'word' || kind === 'undo' && small(r)) act.append(upgrader(r, small(r) ? 'big caps' : 'big caps go'));
  const parts = [close, head, line], p = (text, cls = 'sm') => el('p', cls, text);
  if (r.bars) parts.push(picture(r, same));
  const facts = [format(r.name), r.kbps && `${r.kbps} kbps`, r.bits && `${r.bits}-bit`, r.rate && `${r.rate / 1000} kHz`, r.size && space(r.size), r.date && `Added ${day.format(r.date * 1000)}`].filter(Boolean);
  if (there) { const f = el('div', 'facts'); f.append(...facts.map(text => el('span', '', text))); parts.push(f); }
  if (['unsure', 'broken'].includes(r.state) && r.reason) parts.push(p(`${r.reason}.`.replace(/\.\.$/, '.')));
  if (doubt || r.job?.text && settled(r) && (kind === 'word' || kind === 'can')) parts.push(p(r.job.text, doubt ? '' : 'sm'));
  parts.push(act);
  if (r.said && !r.copy && kind !== 'busy') parts.push(button('pill below', 'back', 'Undo', () => answer(r, '')));
  if (doubted(r)) parts.push(p(`${doubted(r)}.`));
  if (canUndo(r)) parts.push(button('pill below', 'back', r.became === 'Added' ? 'Undo, take it out again' : 'Undo, put the old one back', () => takeBack([r])), ...just.has(r.path) ? [p('In rekordbox, select it and choose Analyze Track.')] : []);
  parts.push(p(r.lists ? (r.lists.length ? `In ${and(homes(r).map(p => p.full))}` : 'In no playlist') : r.folder ? `In ${r.folder}` : ''));
  if (r.state === 'fake' && !r.stops && !r.said && !r.copy && ['can', 'word', ''].includes(kind)) parts.push(button('set', 'check', "No, it's good", () => answer(r, 'good')));
  if (there || loose) parts.push(button('set', 'folder', 'Show the file', () => pywebview.api.reveal(loose ? r.job.new : r.path)));
  if (before?.why) parts.push(p(`The old version stays: ${before.why[0].toLowerCase()}${before.why.slice(1)}.`));
  else if (before) {
    const b = button('set', 'bin', `Delete the old version, ${space(before.size)}`, () => discard([before], !!before.cues, !!before.doubt));
    if (before.cues) parts.push(p(`The old version has ${plural(before.cues, 'cue')}.`));
    if (before.doubt && !doubted(r)) parts.push(p('The new one may be another version.'));
    b.title = `${before.old.split(/[\\/]/).at(-1)} goes to the Recycle Bin`; b.disabled = undoing; parts.push(b);
  }
  box.replaceChildren(...parts);
  if (!same) { box.scrollTop = 0; if (upgraded(r)) askOlds(150); }     // not for every track while going through the list with the keys
  if (focus !== false) ([...box.querySelectorAll('button')].find(b => b.textContent === focus) || close).focus({ preventScroll: true });
}
function shut() { opened = false; info(); if (cur?.box) cur.box.focus({ preventScroll: true }); }

function picture(r, same) {                      // the sound over the length of the track, high notes at the top
  const box = el('div', 'spec');
  const draw = () => {
    const img = el('img'); img.src = r.image; img.alt = 'The sound of the track, high notes at the top';
    box.replaceChildren(img);
    if (!r.cutoff || !['FAKE', 'CHECK'].includes(r.verdict)) return;
    const gone = el('div', 'gone' + (r.verdict === 'CHECK' ? ' unsure' : ''));     // dots where sound is missing
    gone.style.height = (1 - Math.min(r.cutoff, 22) / 22) * 100 + '%';
    box.title = `Stops at ${r.cutoff.toFixed(1)} kHz. A real one reaches ${r.expected}`; box.append(gone);
  };
  if (r.image) { draw(); return box; }
  box.append(el('p', 'sm', 'Drawing'));
  clearTimeout(info.t);
  info.t = setTimeout(async () => {              // not for every track while going through the list with the keys
    const src = await pywebview.api.spectrogram(r.path);
    if (src) r.image = src;
    const now = onRight() === r && $('draw').querySelector('.spec');
    if (now && src) { now.replaceWith(picture(r)); } else if (now) now.replaceChildren(el('p', 'sm', 'No picture'));
  }, same ? 0 : 150);
  return box;
}
