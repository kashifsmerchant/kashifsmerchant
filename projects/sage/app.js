(() => {
  'use strict';
  const P = window.SagePlanner;
  const el = id => document.getElementById(id);
  const sample = P.sample();
  const session = P.session(sample);
  const form = el('profile');
  const word = turf => turf === 'warm' ? 'Warm season' : 'Cool season';
  const format = options => {
    const fmt = new Intl.DateTimeFormat('en-US', {...options, timeZone:'UTC'});
    return iso => fmt.format(P.parse(iso));
  };
  const shortDate = format({month:'short', day:'numeric'});
  const fullDate = format({month:'short', day:'numeric', year:'numeric'});
  const weekday = format({weekday:'short'});
  const month = format({month:'short'});
  const monthYear = format({month:'long', year:'numeric'});
  const read = () => ({
    turf: form.elements.turf.value,
    start: el('start').value,
    frost: el('frost').value,
    interval: Number(el('interval').value)
  });
  const same = (a,b) => ['start','frost','turf','interval'].every(k => a[k] === b[k]);
  const shown = () => session.proposed || session.current;
  let filter = '', rows = [];

  function populate(spec) {
    form.elements.turf.value = spec.turf;
    for (const key of ['start', 'frost', 'interval']) el(key).value = spec[key];
  }
  function describe() {
    const input = read();
    const dirty = !same(input, session.current.spec);
    el('rule').textContent = input.turf === 'warm'
      ? 'Warm-season plans count forward from green-up for growth, photo and traffic checks.'
      : 'Cool-season plans count back from frost for the traffic and photo checks.';
    el('problem').hidden = true;
    try { P.validate(input); }
    catch (error) {
      el('problem').textContent = error.message;
      el('problem').hidden = false;
    }
    const invalid = !el('problem').hidden;
    const tooShort = invalid || P.validate(input)<104;
    el('later').disabled = el('earlier').disabled = tooShort;
    el('cancel').hidden = !dirty || !!session.proposed;
    el('preview').disabled = !dirty || !!session.proposed || !el('problem').hidden;
    el('preview').firstChild.nodeValue = session.proposed ? 'Preview ready' : 'Preview changes';
    el('undo').hidden = !session.canUndo || dirty || !!session.proposed;
    for (const key of ['start','frost']) el(key).setAttribute('aria-invalid',String(!el('problem').hidden));
  }
  function node(tag, cls, text) {
    const out = document.createElement(tag);
    if (cls) out.className = cls;
    if (text != null) out.textContent = text;
    return out;
  }
  function icon(id) {
    const ns = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(ns,'svg');
    const use = document.createElementNS(ns,'use');
    use.setAttribute('href','#' + id);
    svg.setAttribute('aria-hidden','true');
    svg.append(use);
    return svg;
  }
  function redrawMonths() {
    const counts = new Map([['', rows.length]]);
    for (const {event} of rows) {
      const key = event.date.slice(0,7);
      counts.set(key, (counts.get(key) || 0) + 1);
    }
    if (!counts.has(filter)) filter = '';
    const across = shown().spec.start.slice(0,4) !== shown().spec.frost.slice(0,4);
    const buttons = [];
    for (const [key, count] of counts) {
      const label = key ? month(key + '-01') + (across ? ' ’' + key.slice(2,4) : '') : 'All';
      const btn = node('button','',label);
      btn.type = 'button';
      btn.dataset.month = key;
      btn.setAttribute('aria-label', (key ? monthYear(key+'-01') : 'All months') + ', ' + count + (count===1?' entry':' entries'));
      btn.setAttribute('aria-pressed',String(key===filter));
      btn.append(node('span','',count));
      buttons.push(btn);
    }
    el('months').replaceChildren(...buttons);
  }
  function renderRows() {
    const selection = rows.filter(({event}) => event.date.startsWith(filter));
    const list = [];
    let prev = '';
    for (const {event,change} of selection) {
      const key = event.date.slice(0,7);
      if (key !== prev) {
        list.push(node('h3','month',monthYear(event.date)));
        prev = key;
      }
      const details = node('details','event' + (change?' '+change.kind:''));
      const line = node('summary');
      const when = node('time','',shortDate(event.date));
      when.dateTime = event.date;
      when.append(node('small','',weekday(event.date)));
      const glyph = node('div','glyph');
      const name = event.id.split('-')[0];
      glyph.append(icon({start:'camera',compare:'camera',soil:'path',growth:'leaf',close:'notes',moisture:'water'}[name]));
      const copy = node('div','description');
      copy.append(node('strong','',event.title),node('span','',event.rule));
      if (change) {
        const labels = { added:'New', removed:'Removed', updated:'New rule' };
        const changeText = change.kind === 'moved' ? 'Was '+ fullDate(change.previous.date) : labels[change.kind];
        copy.append(node('small','flag',changeText));
      }
      line.append(when,glyph,copy,icon('expand'));
      const note = node('p','',event.detail);
      if (change?.previous && change?.item && change.previous.rule !== change.item.rule) {
        note.append(node('span','previous','Previous rule · ' + change.previous.rule));
      }
      details.append(line,note);
      list.push(details);
    }
    el('events').replaceChildren(...list);
  }
  function render(message='') {
    const plan = shown();
    const {start,frost,turf} = plan.spec;
    const proposal = !!session.proposed;
    el('state').textContent = proposal ? 'Proposed plan' : 'Confirmed plan';
    el('schedule-title').textContent = (start.slice(0,4) === frost.slice(0,4) ? shortDate(start) : fullDate(start)) + ' – ' + fullDate(frost);
    el('summary').textContent = word(turf) + ' · ' + plan.days + ' days · ' + plan.reminders.length + ' reminders';
    el('notice').textContent = message;
    el('export').hidden = proposal;
    el('review').hidden = !proposal;
    const changes = proposal ? P.changes(session.current,plan) : [];
    const byId = new Map(changes.map(c => [(c.item || c.previous).id,c]));
    rows = plan.reminders.map(event => ({event,change:byId.get(event.id)}));
    if (proposal) {
      const counts = {};
      for (const change of changes) {
        counts[change.kind]=(counts[change.kind] || 0)+1;
        if (change.kind === 'removed') rows.push({event:change.previous,change});
      }
      rows.sort((a,b)=>a.event.date.localeCompare(b.event.date));
      el('diff').textContent = Object.entries(counts).map(([key,n])=>n+' '+key).join(' · ') || 'Dates stay the same.';
      if (counts.removed) el('diff').textContent += '. Month filters include removed entries.';
      el('footnote').textContent = 'Only confirmed reminders go into your calendar file.';
    } else {
      el('footnote').textContent = 'Open a reminder to see what to check. The calendar includes all confirmed months.';
    }
    filter = '';
    redrawMonths();
    renderRows();
    describe();
  }
  function inspect(id) {
    el(id).focus({preventScroll:true});
    if (window.matchMedia('(max-width: 850px)').matches) el('schedule').scrollIntoView({block:'start'});
  }
  function changed() {
    if (session.proposed) {
      session.discard();
      render();
    }
    describe();
    el('notice').textContent = same(read(),session.current.spec)?'':'Your edits are pending. The confirmed plan is unchanged.';
  }
  function preview() {
    describe();
    if (el('preview').disabled) return;
    session.preview(read());
    render();
    inspect('reviewTitle');
  }
  function scenario(key, days) {
    const values = read();
    values[key] = P.plus(values[key], days);
    populate(values);
    changed();
    preview();
  }
  form.addEventListener('input',changed);
  form.addEventListener('submit',evt=>{evt.preventDefault(); preview();});
  el('later').onclick = () => scenario('start',14);
  el('earlier').onclick = () => scenario('frost',-14);
  el('months').onclick = e => {
    const btn = e.target.closest('button');
    if (!btn) return;
    filter = btn.dataset.month;
    for (const child of el('months').children) child.setAttribute('aria-pressed', String(btn===child));
    renderRows();
  };
  el('reset').onclick = () => {
    session.discard();
    populate(sample);
    if (same(sample,session.current.spec)) render('Sample dates restored.');
    else preview();
  };
  el('cancel').onclick = el('discard').onclick = () => {
    session.discard();
    populate(session.current.spec);
    render('Changes discarded. Your confirmed dates are intact.');
    inspect('schedule-title');
  };
  el('confirm').onclick = () => {
    if (!session.proposed || !same(session.proposed.spec, read())) { changed(); return; }
    session.confirm();
    render('Plan confirmed for this session. Save a calendar file to keep it.');
    inspect('schedule-title');
  };
  el('undo').onclick = () => {
    session.undo();
    populate(session.current.spec);
    render('Previous plan restored.');
    inspect('schedule-title');
  };
  el('export').onclick = () => {
    const uri = URL.createObjectURL(new Blob([session.calendar()],{type:'text/calendar;charset=utf-8'}));
    const link = document.createElement('a');
    link.download = 'sage-' + session.current.spec.start + '.ics';
    link.href = uri;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(()=>URL.revokeObjectURL(uri),30000);
    el('notice').textContent = 'Calendar file prepared for all confirmed dates. Import it once to avoid duplicates.';
  };
  populate(sample);
  render();
})();
