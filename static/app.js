const el = id => document.getElementById(id);
const number = (n, digits = 0) => n.toLocaleString('en-US',
  { minimumFractionDigits: digits, maximumFractionDigits: digits });
function label(day, format = { month: 'short', day: 'numeric', year: 'numeric' }) {
  return new Date(day + 'T12:00:00Z').toLocaleDateString('en-US', { timeZone:'UTC', ...format });
}
const shortDate = day => label(day, {month:'short', day:'numeric'});
let days = [], saved = [], stats, selected, range = 30, list = 'saved', toast;
const icons = [
  '<path d="M4 10a8 8 0 1 1 1 7M4 5v5h5M12 8v5l3 2"/>',
  '<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v4m10-4v4M3 10h18M8 15h3"/>',
  '<path d="M4 19V9m5 10V4m5 15v-7m5 7V7"/>',
  '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1"/>'
];

async function api(path, options) {
  const response = await fetch(path, options);
  const contentType = response.headers.get('content-type') || '';
  if (!contentType.includes('application/json')) {
    const detail = response.ok ? 'unexpected response' : 'HTTP ' + response.status;
    throw new Error('Could not load forecasts (' + detail + ').');
  }
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || 'Could not load forecasts.');
  return result;
}
function error(message) {
  el('status').className = 'failed';
  el('status').textContent = 'Check connection';
  el('error').hidden = false;
  el('error').textContent = message + ' ';
  const retry = document.createElement('a');
  retry.textContent = 'Reload';
  retry.href = location.href;
  retry.onclick = () => location.reload();
  el('error').append(retry);
}

function selectDay(index) {
  selected = index;
  const d = days[index];
  el('prev').disabled = index === 0;
  el('next').disabled = index === days.length - 1;
  el('day').value = d.rental_date;
  el('day-label').textContent = label(d.rental_date);
  const weekday = label(d.rental_date, {weekday:'long'});
  el('date-full').textContent = weekday + ', ' + label(d.rental_date);
  el('estimate').textContent = number(d.forecast);
  el('actual').textContent = number(d.actual);
  el('gap').textContent = number(Math.abs(d.actual - d.forecast));
  const previous = new Date(d.rental_date);
  previous.setUTCDate(previous.getUTCDate() - 1);
  el('asof').textContent = 'History through ' + shortDate(previous.toISOString().slice(0,10));
  const fields = [
    ['Previous day',number(d.rentals_yesterday),'Rentals yesterday'],
    ['Previous week',number(d.baseline),'Same day last week'],
    ['7-day average',number(d.previous_7_day_mean),'Rentals per day'],
    ['Calendar',weekday,d.is_holiday ? 'Public holiday' : 'Non-holiday']
  ];
  el('inputs').innerHTML = fields.map(([title,value,hint],i) =>
    `<article><span>${title}</span><svg viewBox="0 0 24 24" aria-hidden="true">${icons[i]}</svg>
    <b>${value}</b><small>${hint}</small></article>`).join('');
  draw();
}

function draw() {
  const plot = el('plot');
  if (!days.length || !plot.clientWidth) return;
  document.querySelectorAll('[data-days]').forEach(btn =>
    btn.setAttribute('aria-pressed', Number(btn.dataset.days) === range));
  const start = Math.max(0, Math.min(selected - Math.floor(range * 0.72), days.length - range));
  const slice = days.slice(start, start + range);
  const width = plot.clientWidth, height = plot.clientHeight, left = 36, right = width - 20;
  const x = i => left + i * (right - left) / (range - 1);
  const max = Math.ceil(Math.max(...slice.flatMap(d => [d.forecast,d.actual])) / 2000) * 2000;
  const y = n => 10 + (height - 37) * (1 - n / max);
  const line = key => slice.map((d,i) => `${x(i)},${y(d[key])}`).join(' ');
  let svg = `<svg role="img" aria-label="Actual and predicted rentals from ${shortDate(slice[0].rental_date)} to ${shortDate(slice.at(-1).rental_date)}">
    <defs><linearGradient id="fill" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#2a9b78" stop-opacity=".18"/><stop offset="1" stop-color="#2a9b78" stop-opacity="0"/></linearGradient></defs>`;
  for (let i = 0; i <= 4; i++) {
    const value = max * i / 4;
    svg += `<path stroke="#e2e9e5" stroke-width="1" stroke-dasharray="3 4" d="M${left} ${y(value)}H${right}"/>
      <text text-anchor="end" x="${left - 9}" y="${y(value) + 4}">${value ? value/1000+'k' : '0'}</text>`;
  }
  const ticks = width < 440 ? 4 : 6;
  for (let i = 0; i < ticks; i++) {
    const j = Math.round(i * (range - 1) / (ticks - 1));
    svg += `<text x="${x(j)}" y="${height-5}" text-anchor="middle">${shortDate(slice[j].rental_date)}</text>`;
  }
  plot.innerHTML = svg + `<polygon stroke="none" fill="url(#fill)" points="${left},${y(0)} ${line('actual')} ${right},${y(0)}"/>
    <polyline stroke="#13765e" stroke-width="2.6" points="${line('actual')}"/>
    <polyline stroke="#e0713b" stroke-dasharray="6 5" stroke-width="2.35" points="${line('forecast')}"/>
    <g id="markers"></g></svg>`;
  function mark(index) {
    const d = slice[index];
    el('markers').innerHTML = `<path stroke="#82948d" stroke-width="1" stroke-dasharray="3 4" d="M${x(index)} 5V${y(0)}"/>
      <circle cx="${x(index)}" cy="${y(d.actual)}" r="4.5" fill="#13765e" stroke="white"/>
      <circle cx="${x(index)}" cy="${y(d.forecast)}" r="4.5" fill="#e0713b" stroke="white"/>`;
    el('readout').innerHTML = `<b>${shortDate(d.rental_date)}</b><span>Actual <b>${number(d.actual)}</b></span><span>Forecast <b>${number(d.forecast)}</b></span>`;
  }
  const indexAt = e => Math.min(range-1,Math.max(0, Math.round(
    (e.clientX - plot.getBoundingClientRect().left - left) * (range-1) / (right-left))));
  plot.onpointermove = e => mark(indexAt(e));
  plot.onpointerleave = () => mark(selected - start);
  plot.onclick = e => selectDay(start + indexAt(e));
  mark(selected - start);
}

function table(rows, showTime = true) {
  if (!rows.length) {
    const hint = !saved.length && showTime ? 'Run a forecast to save the first date here.' : 'No forecasts for this month.';
    return `<article class="empty">${hint}</article>`;
  }
  return `<div class="table"><table><thead><tr><th>Date</th><th>Forecast</th><th>Actual</th><th>Abs. error</th>
    <th>${showTime?'Saved at (local)':'Last week'}</th></tr></thead><tbody>` + rows.map(row =>
    `<tr><td><button data-date="${row.rental_date}">${label(row.rental_date)}</button></td>
    <td>${number(row.forecast)}</td><td>${number(row.actual)}</td><td>${number(Math.abs(row.actual-row.forecast))}</td>
    <td>${showTime ? new Date(row.requested_at).toLocaleString('en-US', {month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'}) : number(row.baseline)}</td></tr>`
  ).join('') + '</tbody></table></div>';
}
function historyView() {
  el('recent').innerHTML = table(saved.slice(0,3));
  const rows = list === 'saved' ? saved : days;
  el('records').innerHTML = table(rows.filter(r =>
    !el('month').value || r.rental_date.slice(5,7) === el('month').value), list === 'saved');
  document.querySelectorAll('[data-list]').forEach(b => b.setAttribute('aria-pressed', b.dataset.list===list));
}
function performanceView() {
  const errorOf = d => Math.abs(d.actual - d.forecast);
  const wins = days.filter(d => errorOf(d) < Math.abs(d.actual-d.baseline)).length;
  const worst = days.reduce((a,b) => errorOf(a)>errorOf(b)?a:b);
  const pct = 100 * (1 - stats.mae / stats.baseline_mae);
  el('metrics').innerHTML = `<article><span>Lower average error</span><b>${pct.toFixed(1)}%</b><small>Compared with last week</small></article>
    <article><span>Mean absolute error</span><b>${number(stats.mae,2)}</b><small>Rentals per test day</small></article>
    <article><span>Closer forecasts</span><b>${wins} / ${days.length}</b><small>Days the model beat the baseline</small></article>`;
  el('bars').innerHTML = [['mae','Mean absolute error (MAE)'],['rmse','Root mean squared error (RMSE)']].map(([k,name]) =>
    `<div><b>${name}</b>` + [['Linear regression',stats[k]],['Last week',stats['baseline_'+k]]].map(([model,value]) =>
    `<p>${model}<b>${number(value,2)}</b></p><i style="--pct:${value/stats.baseline_rmse*100}%"></i>`).join('')+'</div>').join('');
  el('miss').innerHTML = `<h2>Largest error</h2><p>On ${label(worst.rental_date)}, the model predicted ${number(worst.forecast)} rentals.
    Only ${number(worst.actual)} were recorded. A week of demand history gives little warning of a sudden drop.</p>
    <button class="link" data-date="${worst.rental_date}">Explore this date →</button>`;
}

async function run() {
  const btn = el('run');
  btn.disabled = true;
  btn.querySelector('span').textContent='Running…';
  try {
    const result = await api('/predict',{method:'POST', headers:{'Content-Type':'application/json'},
      body:JSON.stringify({date:days[selected].rental_date})});
    const i = days.findIndex(d=>d.rental_date===result.rental_date);
    days[i]=result;
    saved = await api('/predictions');
    if (selected === i) selectDay(i);
    list='saved';
    el('month').value='';
    historyView();
    el('notice').textContent = `Saved ${label(result.rental_date)} · ${number(result.forecast)} predicted rentals`;
    el('notice').hidden=false;
    clearTimeout(toast);
    toast=setTimeout(()=>el('notice').hidden=true,3400);
  } catch (err) { error(err.message); }
  finally {btn.disabled=false;btn.querySelector('span').textContent='Run forecast';}
}

function route() {
  const page = ['forecast','performance','history'].find(k=>'#'+k===location.hash) || 'forecast';
  document.querySelectorAll('main section').forEach(section=> section.hidden = section.id!==page);
  document.querySelectorAll('nav a').forEach(link=>{
    if (link.hash==='#'+page) link.setAttribute('aria-current','page');
    else link.removeAttribute('aria-current');
  });
  if (page==='forecast') draw();
  if (page==='history') api('/predictions').then(rows=>{saved=rows;historyView()}).catch(e=>error(e.message));
  window.scrollTo(0,0);
}
function exportDays() {
  const csv = ['date,forecast,actual,last_week,absolute_error',
    ...days.map(d=>[d.rental_date,d.forecast,d.actual,d.baseline,Math.abs(d.actual-d.forecast).toFixed(4)].join(','))].join('\n');
  const link = document.createElement('a');
  link.download='bikeflow-test-days.csv';
  link.href=URL.createObjectURL(new Blob([csv],{type:'text/csv'}));
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),500);
}

async function start() {
  const data = await api('/results');
  days=data.days;
  stats=data.model;
  saved=await api('/predictions');
  el('day').innerHTML=days.map(d=>`<option value="${d.rental_date}">${label(d.rental_date)}</option>`).join('');
  el('day').onchange = e=>selectDay(e.target.selectedIndex);
  el('prev').onclick=()=>selectDay(selected-1);
  el('next').onclick=()=>selectDay(selected+1);
  el('run').onclick=run;
  el('month').onchange=historyView;
  document.querySelector('.download').onclick=exportDays;
  document.addEventListener('click',e=>{
    const btn=e.target.closest('button');
    if (!btn) return;
    if (btn.dataset.days) {range=Number(btn.dataset.days);draw();}
    if (btn.dataset.list) {list=btn.dataset.list;historyView();}
    if (btn.dataset.date) {
      selectDay(days.findIndex(d=>d.rental_date===btn.dataset.date));
      location.hash='forecast';
      window.scrollTo(0,0);
    }
  });
  el('status').textContent='PostgreSQL';
  el('status').className='live';
  selectDay(days.findIndex(d=>d.rental_date==='2012-12-13'));
  historyView();
  performanceView();
  window.addEventListener('hashchange',route);
  window.addEventListener('resize',draw);
  route();
}
start().catch(e=>error(e.message));
