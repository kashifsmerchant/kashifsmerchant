/* Local calendar math for an illustrative, observation-only lawn plan. */
(function (scope) {
  'use strict';

  const DAY = 86400000;
  const LOW = '2000-01-01', HIGH = '2099-12-31';
  const cadences = [14, 21, 28];
  const kinds = ['warm', 'cool'];

  function parse(iso) {
    if (typeof iso !== 'string' || !/^\d{4}-\d\d-\d\d$/.test(iso)) throw new Error('Enter both dates.');
    const date = new Date(iso + 'T00:00:00Z');
    if (!Number.isFinite(+date) || date.toISOString().slice(0, 10) !== iso) {
      throw new Error('Choose a valid calendar date.');
    }
    return date;
  }
  function plus(iso, days) {
    if (!Number.isInteger(days)) throw new Error('Choose a whole number of days.');
    return new Date(+parse(iso) + days * DAY).toISOString().slice(0, 10);
  }
  function validate(spec) {
    if (!spec || !kinds.includes(spec.turf) || !cadences.includes(spec.interval)) {
      throw new Error('Choose a grass type and a check-in interval.');
    }
    const start = parse(spec.start), frost = parse(spec.frost);
    if ([spec.start, spec.frost].some(d => d < LOW || d > HIGH)) {
      throw new Error('Choose dates between 2000 and 2099.');
    }
    const days = (frost - start) / DAY;
    if (days <= 0) throw new Error('First frost must come after green-up. Check the year on both dates.');
    if (days < 90 || days > 365) throw new Error('Allow 90 to 365 days between green-up and first frost.');
    return days;
  }
  function sample(today = new Date()) {
    let year = today.getFullYear();
    if (today.getMonth() > 3 || (today.getMonth() === 3 && today.getDate() > 10)) year++;
    return { turf: 'warm', start: year + '-04-10', frost: year + '-10-24', interval: 21 };
  }
  function plan(spec) {
    const days = validate(spec);
    const {turf, start, frost, interval} = spec, warm = turf === 'warm';
    const reminders = [];
    function add(id, date, title, rule, detail) {
      reminders.push({ id, date, title, rule, detail });
    }
    add('start', start, 'Photograph the lawn', 'At green-up',
        'Pick a repeatable camera angle and record a starting view of the grass.');
    add('growth', plus(start, warm ? 14 : 7), 'Check new growth',
        (warm ? '14' : '7') + ' days after green-up',
        'Look for uneven growth and note areas that still look dormant.');
    add('soil', warm ? plus(start, 60) : plus(frost, -75), 'Inspect high-traffic areas',
        warm ? '60 days after green-up' : '75 days before frost',
        'Check paths and play areas for hard surfaces or thinning grass.');
    add('compare', warm ? plus(start, 42) : plus(frost, -42), 'Compare the lawn photos',
        warm ? '42 days after green-up' : '42 days before frost',
        'Return to the original camera angle and compare patches in similar light.');
    for (let n = 1; n * interval < days - 7; n++) {
      add('moisture-' + n, plus(start, n * interval), 'Check soil moisture',
          'Every ' + interval / 7 + ' weeks from green-up',
          'Compare a shaded patch with one in full sun. Record recent rainfall and any pooling.');
    }
    add('close', plus(frost, -7), 'Review the season', '7 days before frost',
        'Compare your records and note what you would watch more closely next season.');
    reminders.sort((a, b) => a.date.localeCompare(b.date) || a.id.localeCompare(b.id));
    return { spec: {turf, start, frost, interval}, days, reminders };
  }
  function changes(before, after) {
    const index = new Map(before.reminders.map(a => [a.id, a]));
    const result = [];
    for (const item of after.reminders) {
      const old = index.get(item.id);
      index.delete(item.id);
      const kind = !old ? 'added' : old.date !== item.date ? 'moved' :
          old.rule !== item.rule ? 'updated' : null;
      if (kind) result.push({kind, item, previous: old || null});
    }
    for (const previous of index.values()) result.push({kind: 'removed', item: null, previous});
    return result;
  }
  // Review and export refer to separate state. A draft never replaces the committed schedule.
  function session(initial) {
    let current = plan(initial), proposed = null, history = null;
    return {
      get current() { return current; },
      get proposed() { return proposed; },
      get canUndo() { return !!history; },
      preview(input) {
        proposed = null;
        proposed = plan(input);
        return changes(current, proposed);
      },
      confirm() {
        if (!proposed) throw new Error('Preview the changes first.');
        history = current;
        current = proposed;
        proposed = null;
      },
      discard() { proposed = null; },
      undo() {
        if (!history || proposed) throw new Error('No confirmed change to undo.');
        current = history;
        history = null;
      },
      calendar(now) { return calendar(current, now); }
    };
  }
  function escapeLine(value) {
    return value.replace(/\\/g, '\\\\').replace(/\r\n?|\n/g, '\\n').replace(/[,;]/g, '\\$&');
  }
  function fold(line) {
    const encoder = new TextEncoder();
    let length = 0, out = '';
    for (const character of line) {
      const size = encoder.encode(character).length;
      if (length + size > 75) { out += '\r\n '; length = 1; }
      length += size;
      out += character;
    }
    return out;
  }
  function calendar(schedule, now = new Date()) {
    const stamp = now.toISOString().slice(0,19).replace(/[-:]/g,'') + 'Z';
    const compact = d => d.replace(/-/g, '');
    const {spec} = schedule;
    const lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Kashif Merchant//Sage Planner//EN',
      'CALSCALE:GREGORIAN'];
    for (const event of schedule.reminders) {
      lines.push(
        'BEGIN:VEVENT',
        'UID:' + [spec.turf, compact(spec.start), compact(spec.frost), spec.interval, event.id].join('-') + '@sage.invalid',
        'DTSTAMP:' + stamp,
        'DTSTART;VALUE=DATE:' + compact(event.date),
        'DTEND;VALUE=DATE:' + compact(plus(event.date, 1)),
        'SUMMARY:' + escapeLine('Sage · ' + event.title),
        'DESCRIPTION:' + escapeLine(event.rule + '. ' + event.detail),
        'TRANSP:TRANSPARENT', 'END:VEVENT'
      );
    }
    lines.push('END:VCALENDAR');
    return lines.map(fold).join('\r\n') + '\r\n';
  }
  const api = Object.freeze({ sample, parse, plus, validate, plan, changes, session, calendar });
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else scope.SagePlanner = api;
})(globalThis);
