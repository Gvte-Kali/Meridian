// Keep the two rows inside the visible area when Android resizes or restores the app.
;(() => {
  const shell = document.querySelector('body.with-nav');
  if (!shell) return;
  const mobile = window.matchMedia('(max-width:800px), (pointer:coarse) and (max-height:540px) and (max-width:1100px)');
  const view = window.visualViewport;
  let frame = 0;
  function fit() {
    frame = 0;
    if (!mobile.matches || (view && view.scale !== 1)) {
      shell.style.removeProperty('--visible-height');
      shell.style.removeProperty('--visible-top');
      return;
    }
    const height = view?.height || window.innerHeight;
    if (height <= 0) return;
    shell.style.setProperty('--visible-height', Math.floor(height) + 'px');
    shell.style.setProperty('--visible-top', Math.max(0, view?.offsetTop || 0) + 'px');
  }
  function schedule() {
    if (!frame) frame = requestAnimationFrame(fit);
  }
  const menus = [...shell.querySelectorAll('.mobile-tools > details, .topbar .profile-picker')];
  for (const menu of menus) {
    menu.addEventListener('toggle', () => {
      if (menu.open) for (const other of menus) if (other !== menu) other.open = false;
    });
  }
  document.addEventListener('pointerdown', event => {
    for (const menu of menus) if (menu.open && !menu.contains(event.target)) menu.open = false;
  });
  document.addEventListener('keydown', event => {
    if (event.key !== 'Escape') return;
    for (const menu of menus) if (menu.open) {
      menu.open = false;
      menu.querySelector('summary').focus({preventScroll:true});
    }
  });
  fit();
  mobile.addEventListener?.('change', schedule);
  window.addEventListener('resize', schedule);
  window.addEventListener('pageshow', schedule);
  document.addEventListener('visibilitychange', schedule);
  view?.addEventListener('resize', schedule);
  view?.addEventListener('scroll', schedule);
})();

// Offer legacy browser settings only on the first sign-in without saved preferences.
const oldTheme = document.querySelector('input[name="old_theme"]');
if (oldTheme) {
  try {
    oldTheme.value = localStorage.getItem('theme') || '';
    document.querySelector('input[name="old_clock"]').value = localStorage.getItem('meridian-clock') || '';
  } catch { /* Storage may be disabled. */ }
}
document.querySelector('[data-position-filter]')?.addEventListener('input',event=>{
  for(const item of document.querySelectorAll('[data-search]')){
    item.hidden=!item.textContent.toLowerCase().includes(event.target.value.toLowerCase())
  }
})

for (const table of document.querySelectorAll('[data-table]')) {
  const rows = [...table.querySelectorAll('[data-row]')];
  let page = 0;
  const refresh = () => {
    const query = table.querySelector('[data-filter]').value.toLowerCase();
    const kind = table.querySelector('select[data-kind]').value;
    const direction = table.querySelector('[data-direction]')?.value || '';
    const start = table.querySelector('[data-date-start]')?.value || '';
    const end = table.querySelector('[data-date-end]')?.value || '';
    const invalid = start && end && start > end;
    const error = table.querySelector('[data-date-error]');
    if(error) error.textContent = invalid ? 'La date de début doit précéder la date de fin.' : '';
    const matches = rows.filter(r => !invalid && (!start || r.dataset.date >= start) && (!end || r.dataset.date <= end) && (!kind || r.dataset.kind === kind) && (!direction || r.dataset.direction === direction) && (r.textContent.toLowerCase().includes(query) || r.dataset.kind.toLowerCase().includes(query)));
    page = Math.max(0, Math.min(page, Math.ceil(matches.length / 25) - 1));
    rows.forEach(r => r.hidden = true);
    matches.slice(page * 25, page * 25 + 25).forEach(r => r.hidden = false);
    table.querySelector('[data-count]').textContent = matches.length ? (page*25+1) + '–' + Math.min(matches.length,(page+1)*25) + ' / ' + matches.length : '0 opération';
    table.querySelector('[data-prev]').disabled = page === 0;
    table.querySelector('[data-next]').disabled = (page+1)*25 >= matches.length;
  };
  table.querySelector('[data-filter]').addEventListener('input',()=>{page=0;refresh()});
  table.querySelector('select[data-kind]').addEventListener('change',()=>{page=0;refresh()});
  table.querySelector('[data-direction]')?.addEventListener('change',()=>{page=0;refresh()});
  for(const input of table.querySelectorAll('input[type=date]')) input.addEventListener('change',()=>{page=0;refresh()});
  table.querySelector('[data-date-clear]')?.addEventListener('click',()=>{for(const input of table.querySelectorAll('input[type=date]')) input.value='';page=0;refresh()});
  table.querySelector('[data-prev]').addEventListener('click',()=>{page--;refresh()});
  table.querySelector('[data-next]').addEventListener('click',()=>{page++;refresh()});
  refresh();
}

const registryFilter=document.querySelector('[data-registry-filter]');
registryFilter?.addEventListener('input',()=>{
  let found=0;
  const query=registryFilter.value.trim().toLocaleLowerCase('fr');
  for(const item of document.querySelectorAll('[data-registry-item]')){
    item.hidden=!item.querySelector('summary').textContent.toLocaleLowerCase('fr').includes(query);
    if(!item.hidden)found++;
  }
  document.querySelector('[data-registry-empty]').hidden=found!==0;
});

for(const button of document.querySelectorAll('.row-toggle')){
  button.addEventListener('click',()=>{const row=document.getElementById(button.getAttribute('aria-controls'));if(!row)return;row.hidden=!row.hidden;button.setAttribute('aria-expanded',String(!row.hidden));button.textContent=row.hidden?'Déplier':'Replier';});
}
for(const group of document.querySelectorAll('[data-goal]')){
  const unit=group.querySelector('select'),goal=group.querySelector('input[name=goal]'),range=group.querySelector('input[type=range]'),box=group.querySelector('.goal-range');
  const update=()=>{box.hidden=unit.value!=='%';const value=Number(goal.value.replace(',','.'));if(Number.isFinite(value))range.value=Math.max(0,Math.min(100,value));};
  unit.addEventListener('change',update);goal.addEventListener('input',update);range.addEventListener('input',()=>{goal.value=range.value;});update();
}

for(const group of document.querySelectorAll('[data-sale-quantity]')){
  const form=group.closest('form'),heldInput=form.querySelector('[name=hyp_units]');
  const unit=group.querySelector('select'),sold=group.querySelector('[name=sold]'),range=group.querySelector('[type=range]'),presets=group.querySelector('[data-sale-presets]'),preview=group.querySelector('[data-sale-preview]');
  const num=v=>Number(String(v).trim().replace(',','.'));
  const fmt=v=>v.toLocaleString('fr-FR',{maximumFractionDigits:10});
  const update=()=>{
    const held=num(heldInput?heldInput.value:group.dataset.held),value=sold.value.trim()===''?(unit.value==='percent'?100:held):num(sold.value);
    const pct=unit.value==='percent',qty=pct?held*value/100:value;
    presets.hidden=!pct;
    if(pct&&Number.isFinite(value))range.value=Math.max(1,Math.min(100,value));
    preview.textContent=!(held>0)?'Renseignez la quantité achetée.':!Number.isFinite(qty)||qty<=0||qty>held?'Quantité invalide : choisissez entre 0 et la totalité détenue.':fmt(qty)+' titre(s) à vendre · '+fmt(held-qty)+' restant(s) (estimation)';
  };
  unit.addEventListener('change',()=>{sold.value=unit.value==='percent'?'100':(heldInput?heldInput.value:group.dataset.held);update();});
  sold.addEventListener('input',update);heldInput?.addEventListener('input',update);
  range.addEventListener('input',()=>{sold.value=range.value;update();});
  for(const button of group.querySelectorAll('[data-pct]'))button.addEventListener('click',()=>{sold.value=button.dataset.pct;update();});
  update();
}

for(const pie of document.querySelectorAll('[data-pie]')){
  const slices=[...pie.querySelectorAll('[data-slice]')],rows=[...pie.querySelectorAll('[data-pie-row]')];
  const status=pie.querySelector('[data-pie-status]'),reset=pie.querySelector('[data-pie-reset]');
  if(!slices.length)continue;
  let active=null;
  function select(id){
    active=active===id?null:id;
    pie.classList.toggle('has-selection',active!==null);
    for(const slice of slices){
      const on=slice.dataset.slice===active;
      slice.classList.toggle('is-selected',on);
      slice.setAttribute('aria-pressed',String(on));
      if(on){slice.setAttribute('transform',slice.dataset.offset);slice.parentNode.appendChild(slice);}
      else slice.removeAttribute('transform');
    }
    for(const row of rows){
      const on=row.dataset.pieRow===active;
      row.classList.toggle('is-selected',on);
      row.querySelector('button').setAttribute('aria-pressed',String(on));
    }
    const selected=slices.find(s=>s.dataset.slice===active);
    status.textContent=selected?selected.getAttribute('aria-label'):'Sélectionnez un actif ou une part.';
    reset.hidden=active===null;
  }
  for(const row of rows)row.addEventListener('click',()=>select(row.dataset.pieRow));
  for(const slice of slices){
    slice.addEventListener('click',()=>select(slice.dataset.slice));
    slice.addEventListener('keydown',event=>{
      if(event.key==='Enter'||event.key===' '){event.preventDefault();select(slice.dataset.slice);}
    });
  }
  reset.addEventListener('click',()=>{if(active!==null)select(active);});
  pie.addEventListener('keydown',event=>{if(event.key==='Escape'&&active!==null)select(active);});
}
for(const button of document.querySelectorAll('[data-copy]')){
  button.addEventListener('click',async()=>{
    const status=button.closest('.copy-actions').querySelector('[data-copy-status]');
    try{await navigator.clipboard.writeText(button.dataset.copy);status.textContent='Copié : '+button.dataset.copy;}
    catch{status.textContent='Copie indisponible. Valeur à saisir : '+button.dataset.copy;}
  });
}

const projectionForm=document.querySelector('[data-projection]');
if(projectionForm){
  const monthly=projectionForm.querySelector('[data-projection-monthly]');
  const update=()=>{let sum=0;for(const x of projectionForm.querySelectorAll('[name^="monthly_"]'))sum+=Number(x.value)||0;monthly.textContent=sum.toLocaleString('fr-FR',{style:'currency',currency:'EUR'});};
  projectionForm.addEventListener('input',update);update();
  document.querySelector('[data-projection-example]')?.addEventListener('click',()=>{
    if(!window.confirm('Remplacer les champs de simulation par un exemple fictif ? Tes soldes réels ne seront pas modifiés.'))return;
    projectionForm.elements.years.value='20';projectionForm.elements.inflation.value='2';projectionForm.elements.capital_goal.value='0';
    const example={CTO:[1000,50,5],PEA:[1000,100,6],LIVRET_A:[1000,50,2]};
    for(const card of projectionForm.querySelectorAll('[data-plan-book]')){
      const values=example[card.dataset.kind]||[0,0,0];
      ['initial_','monthly_','rate_'].forEach((prefix,i)=>card.querySelector('[name^="'+prefix+'"]').value=values[i]);
    }update();
  });
}

// Display timestamps in the browser's zone without changing stored UTC values.
const clockMode=document.querySelector('#clock-mode');
function refreshClock(){
  const local=document.documentElement.dataset.clock==='device';
  const formatter=new Intl.DateTimeFormat('fr-FR',{dateStyle:'short',timeStyle:'short',...(local?{}:{timeZone:'Europe/Paris'})});
  for(const node of document.querySelectorAll('time[data-local-time]')){const date=new Date(node.dateTime);if(!Number.isNaN(date.getTime()))node.textContent=formatter.format(date);}
  const clock=document.querySelector('#device-clock');if(clock)clock.textContent=formatter.format(new Date());
}
if(clockMode) setInterval(refreshClock,30000);
refreshClock();

document.getElementById("research-copy")?.addEventListener("click", async () => {
  const box = document.getElementById("research-prompt");
  const status = document.getElementById("copy-status");
  try {
    await navigator.clipboard.writeText(box.value);
    status.textContent = "Demande copiée.";
  } catch {
    box.focus();
    box.select();
    status.textContent = "Texte sélectionné. Utilisez la commande Copier de votre appareil.";
  }
});

function openLinkedAccount() {
  if (!/^#(account-\d+|new-account)$/.test(location.hash)) return;
  const account = document.getElementById(location.hash.slice(1));
  if (account) {
    if (account instanceof HTMLDialogElement) { if (!account.open) account.showModal(); }
    else { account.open = true; account.scrollIntoView(); }
  }
}
addEventListener('hashchange', openLinkedAccount);
openLinkedAccount();

const upload = document.getElementById('statement-upload');
if (upload) {
  const input = upload.elements.namedItem('file');
  const bank = upload.querySelector('[data-bank]');
  const trade = upload.querySelector('[data-tr]');
  async function showDestination() {
    const file = input.files[0];
    bank.hidden = trade.hidden = true;
    bank.querySelector('select').required = false;
    if (!file) return;
    let header = '';
    try { header = (await file.slice(0,4096).text()).split(/[\r\n]/,1)[0]; }
    catch { bank.hidden = trade.hidden = false; return; }
    if (input.files[0] !== file) return;
    const native = ['transaction_id','account_type','asset_class','datetime'].every(k => header.includes(k));
    trade.hidden = !native;
    bank.hidden = false;
    bank.querySelector('select').required = true;
  }
  input.addEventListener('change', showDestination);
  showDestination();
}

for (const button of document.querySelectorAll('[data-account-open]')) {
  button.addEventListener('click', () => {
    const dialog = document.getElementById(button.dataset.accountOpen);
    if (dialog instanceof HTMLDialogElement && !dialog.open) dialog.showModal();
  });
}
for (const button of document.querySelectorAll('[data-account-close]')) {
  button.addEventListener('click', () => button.closest('dialog')?.close());
}

for (const form of document.querySelectorAll('.budget-month')) {
  const month = form.querySelector('[data-budget-month]');
  const year = form.querySelector('[data-budget-year]');
  if (!month || !year) continue;
  const currentYear = new Date().getFullYear();
  const selectedYear = Number(year.value) || currentYear;
  const firstYear = Math.min(currentYear-100, selectedYear);
  const lastYear = Math.max(currentYear+100, selectedYear);
  year.replaceChildren();
  for (let y=firstYear; y<=lastYear; y++) year.add(new Option(String(y),String(y).padStart(4,'0')));
  year.value = String(selectedYear).padStart(4,'0');
  const update = () => { form.elements.namedItem('month').value = year.value + '-' + month.value; };
  form.addEventListener('submit', update);
  for (const select of [month, year]) select.addEventListener('change', () => { update(); form.requestSubmit(); });
  form.querySelector('[data-budget-submit]').hidden = true;
}


for (const table of document.querySelectorAll('[data-finance-table]')) {
  const body = table.tBodies[0], headers = Array.from(table.tHead.rows[0].cells);
  const rows = Array.from(body.rows).filter(r => !r.hasAttribute('data-empty'));
  const toolbar = document.createElement('div'); toolbar.className = 'finance-toolbar';
  const search = document.createElement('input'); search.type='search'; search.placeholder='Rechercher…'; search.setAttribute('aria-label','Rechercher dans le tableau'); toolbar.append(search);
  const filters = [];
  const value = (r,i) => r.cells[i].dataset.value ?? r.cells[i].textContent.trim();
  headers.forEach((h,i) => {
    const label=h.textContent.trim();
    if(h.hasAttribute('data-filter')){
      const select=document.createElement('select'); select.setAttribute('aria-label',label);
      select.add(new Option(label+' : tous',''));
      for(const v of [...new Set(rows.map(r=>value(r,i)))].sort((a,b)=>a.localeCompare(b,'fr'))) if(v) select.add(new Option(v,v));
      filters.push([i,select]); toolbar.append(select);
    }
    if(!h.dataset.sort)return;
    const b=document.createElement('button'); b.type='button'; b.className='finance-sort'; b.textContent=label+' ↕'; h.replaceChildren(b);
    b.addEventListener('click',()=>{
      const asc=h.getAttribute('aria-sort')!=='ascending';
      headers.forEach(x=>{x.removeAttribute('aria-sort'); const btn=x.querySelector('.finance-sort'); if(btn)btn.textContent=btn.textContent.replace(/ [↕↑↓]$/,' ↕');});
      h.setAttribute('aria-sort',asc?'ascending':'descending'); b.textContent=label+(asc?' ↑':' ↓');
      rows.sort((a,b)=>{const x=value(a,i),y=value(b,i);return (asc?1:-1)*(h.dataset.sort==='number'?Number(x)-Number(y):x.localeCompare(y,'fr',{numeric:true}));});
      rows.forEach(r=>body.append(r));
    });
  });
  const count=document.createElement('span'); count.className='finance-count'; toolbar.append(count);
  const reset=document.createElement('button');reset.type='button';reset.textContent='Réinitialiser';toolbar.append(reset);
  table.closest('.finance-table').prepend(toolbar);
  const apply=()=>{let n=0;for(const r of rows){r.hidden=!r.textContent.toLocaleLowerCase('fr').includes(search.value.trim().toLocaleLowerCase('fr'))||filters.some(([i,s])=>s.value&&value(r,i)!==s.value);if(!r.hidden)n++;}count.textContent=n+' / '+rows.length;};
  const initial=()=>{rows.sort((a,b)=>Number(a.dataset.priority)-Number(b.dataset.priority)||value(a,0).localeCompare(value(b,0)));rows.forEach(r=>body.append(r));};
  search.addEventListener('input',apply);filters.forEach(([,s])=>s.addEventListener('change',apply));
  reset.addEventListener('click',()=>{search.value='';filters.forEach(([,s])=>s.value='');headers.forEach(h=>{h.removeAttribute('aria-sort');const b=h.querySelector('.finance-sort');if(b)b.textContent=b.textContent.replace(/ [↕↑↓]$/,' ↕');});initial();apply();});
  initial();apply();
}

for(const form of document.querySelectorAll('[data-quick-expense]')){
  const account=form.querySelector('[data-expense-account]');
  const associate=form.querySelector('[data-associate-envelope]');
  const picker=form.querySelector('[data-envelope-picker]');
  const envelope=form.elements.envelope;
  const options=Array.from(envelope.options);
  const preview=form.querySelector('[data-expense-preview]');
  const format=(value,currency)=>value.toLocaleString('fr-FR',{style:'currency',currency});
  function update(){
    const selected=account.selectedOptions[0];
    const balance=Number(selected?.dataset.balance);
    const currency=selected?.dataset.currency||'EUR';
    const amount=Number(form.elements.amount.value.replace(',','.'));
    const valid=Number.isFinite(amount)&&amount>0;
    const included=form.elements.included_in_balance.checked;
    picker.hidden=!associate.checked;
    envelope.disabled=!associate.checked;
    envelope.required=associate.checked;
    const before=form.querySelector('[data-balance-before]'),after=form.querySelector('[data-balance-after]');
    before.textContent=Number.isFinite(balance)?format(balance,currency):'—';
    after.textContent=Number.isFinite(balance)&&valid?format(balance-(included?0:amount),currency):'—';
    form.elements.booked.setCustomValidity(!included&&form.elements.booked.value<selected?.dataset.reference?'Cette dépense précède le dernier solde. Cochez l’option si elle est déjà comprise dans ce solde.':'');
    if(!associate.checked){preview.textContent='Aucune enveloppe associée.';return;}
    const option=envelope.selectedOptions[0];
    if(!option?.value){preview.textContent='Choisissez une enveloppe pour cette dépense.';return;}
    if(!valid){preview.textContent='';return;}
    if(form.elements.booked.value!==form.elements.booked.defaultValue){preview.textContent='Le budget sera recalculé pour le cycle de la date saisie.';return;}
    const remaining=Number(option.dataset.remaining)-amount;
    const value=format(Math.abs(remaining),currency);
    preview.textContent=remaining<0?'Enveloppe dépassée de '+value+' — enregistrement autorisé.':'Restant après dépense : '+value;
  }
  function filter(){
    envelope.replaceChildren(...options.filter(o=>!o.value||o.dataset.account===account.value));
    envelope.value='';
    update();
  }
  account.addEventListener('change',filter);
  associate.addEventListener('change',update);
  form.addEventListener('input',update);
  form.addEventListener('change',update);
  filter();
}

// Civil dates only. The server independently validates and saves the term.
for (const box of document.querySelectorAll('[data-duration]')) {
  const form = box.closest('form');
  const {end_month: month, unlimited} = form.elements;
  const rules = JSON.parse(box.dataset.timing);
  const output = box.querySelector('output');
  const iso = date => date.toISOString().slice(0, 10);
  const preview = () => {
    const start = box.dataset.start || form.elements.starts.value;
    month.required = !unlimited.checked;
    if (unlimited.checked) month.value = "";
    month.min = start.slice(0, 7) || '0001-01';
    if (unlimited.checked) return 'Sans date de fin';
    if (!month.value || !start || !month.validity.valid) return 'Vérifiez les mois de début et de fin.';
    const frequency = box.dataset.frequency || form.elements.frequency?.value;
    const first = new Date(start+'T00:00:00Z');
    const last = new Date(month.value+'-01T00:00:00Z');
    last.setUTCMonth(last.getUTCMonth()+1, 0);
    const display = d => 'Dernier prélèvement prévu le '+iso(d).split('-').reverse().join('/');
    if (frequency === 'Hebdomadaire') {
      last.setUTCDate(last.getUTCDate()-((last-first)/86400000)%7);
      return display(last);
    }
    while (last >= first) {
      const key = iso(last).slice(0, 7);
      const rule = rules.find(r => r.once_only ? r.period===key : r.period<=key);
      const delta = (last.getUTCFullYear()-first.getUTCFullYear())*12+last.getUTCMonth()-first.getUTCMonth();
      const day = frequency ? (frequency==='Deux fois par mois' ? 15 : first.getUTCDate())
                            : (rule?.due ?? Number(form.elements.due?.value));
      if (!Number.isInteger(day) || day<1 || day>31) return 'Vérifiez le jour de prélèvement.';
      if (rule?.enabled !== 0 && (frequency!=='Trimestriel' || delta%3===0)) {
        last.setUTCDate(Math.min(day,last.getUTCDate()));
        if (last>=first) return display(last);
      }
      last.setUTCDate(0);
    }
    return 'Aucun prélèvement sur cette période.';
  };
  function update(event) {
    if (event?.target===month && month.value) unlimited.checked=false;
    output.textContent=preview();
  }
  form.addEventListener('input',update);
  form.addEventListener('change',update);
  update();
}


// A month picker must remain usable in browsers without native type=month.
for (const input of document.querySelectorAll('input[type="month"]')) {
  if (input.type === 'month') continue;
  const form = input.form;
  const group = document.createElement('span');
  group.style.display = 'flex';
  group.style.gap = '0.5rem';
  const month = document.createElement('select');
  const year = document.createElement('select');
  month.setAttribute('aria-label', 'Mois');
  year.setAttribute('aria-label', 'Année');
  month.add(new Option('Choisir un mois', ''));
  year.add(new Option('Choisir une année', ''));
  const names = ['Janvier','Février','Mars','Avril','Mai','Juin','Juillet','Août','Septembre','Octobre','Novembre','Décembre'];
  names.forEach((name,i) => month.add(new Option(name,String(i+1).padStart(2,'0'))));
  const now = new Date().getFullYear();
  const initial = Number(input.value.slice(0,4)) || now;
  for (let y=Math.min(now-100,initial); y<=Math.max(now+100,initial); y++)
    year.add(new Option(String(y),String(y).padStart(4,'0')));
  const required = input.required;
  input.type = 'hidden';
  input.after(group);
  group.append(month,year);
  function refresh() {
    const [y,m] = input.value.split('-');
    year.value = y || '';
    month.value = m || '';
    const unlimited = input.name === 'end_month' && form?.elements.unlimited?.checked;
    month.required = year.required = !unlimited && (required || input.name === 'end_month' || Boolean(month.value || year.value));
  }
  function change() {
    if (month.value && year.value) {
      input.value = year.value+'-'+month.value;
      input.dispatchEvent(new Event('change',{bubbles:true}));
      refresh();
    } else {
      input.value = '';
      month.required = year.required = required || Boolean(month.value || year.value);
    }
  }
  month.addEventListener('change',change);
  year.addEventListener('change',change);
  form?.elements.unlimited?.addEventListener('change',refresh);
  refresh();
}

for (const panel of document.querySelectorAll('[data-overview-due]')) {
  const account=panel.querySelector('[data-due-account]');
  const sort=panel.querySelector('[data-due-sort]');
  if (!account || !sort) continue;
  const body=panel.querySelector('tbody');
  const rows=Array.from(body.querySelectorAll('[data-due-row]'));
  function updateDue() {
    const ordered=rows.slice().sort((a,b)=>
      (sort.value==='account' ? a.dataset.bank.localeCompare(b.dataset.bank,'fr') : 0)
      || a.dataset.date.localeCompare(b.dataset.date));
    let visible=0;
    for (const row of ordered) {
      row.hidden=Boolean(account.value && row.dataset.account!==account.value);
      if (!row.hidden) visible++;
      body.append(row);
    }
    panel.querySelector('[data-due-empty]').hidden=visible!==0;
  }
  account.addEventListener('change',updateDue);
  sort.addEventListener('change',updateDue);
  updateDue();
}

for(const select of document.querySelectorAll('[data-operation-type]')){
 const dialog=select.closest('dialog');
 const update=()=>{for(const panel of dialog.querySelectorAll('[data-operation-panel]'))panel.hidden=panel.dataset.operationPanel!==select.value;};
 select.addEventListener('change',update);update();
}

for(const form of document.querySelectorAll('[data-operation-panel="transfer"] form')){
 const source=form.elements.account, refund=form.elements.refund_envelope;
 const update=()=>{for(const option of refund.options){option.hidden=option.disabled=!!option.dataset.source&&option.dataset.source!==source.value;}if(refund.selectedOptions[0]?.disabled)refund.value='';};
 source.addEventListener('change',update);update();
}

// Shared confirmation for scheduled operations; no inline handlers (CSP).
{
 const dialog=document.getElementById('execution-confirm-dialog');
 if(dialog){let pending=null;
 for(const form of document.querySelectorAll('[data-execution-form]')){
 const checkbox=form.querySelector('input[type=checkbox]');
 checkbox.addEventListener('change',()=>{checkbox.checked=form.dataset.confirmed==='yes';pending=form;const undo=checkbox.checked;dialog.querySelector('[data-execution-title]').textContent=undo?'Annuler la confirmation':'Confirmer l’exécution';for(const key of ['name','account','amount'])dialog.querySelector('[data-execution-'+key+']').textContent=form.dataset[key];dialog.querySelector('[data-execution-message]').textContent=undo?'Remettre cette opération parmi les échéances à exécuter ?':'Confirmer que cette opération a déjà été exécutée ? Les provisions seront recalculées.';dialog.showModal();});
 }
 dialog.querySelectorAll('[data-execution-cancel]').forEach(button=>button.addEventListener('click',()=>dialog.close()));
 dialog.addEventListener('close',()=>{pending=null;});
 dialog.querySelector('[data-execution-submit]').addEventListener('click',()=>{const form=pending;if(form){pending=null;dialog.close();form.requestSubmit();}});
 }
}

{
 const d=document.getElementById('quick-expense');
 if(d && d.querySelector('[data-wizard-choose]')){
 const choose=d.querySelector('[data-wizard-choose]'),fields=d.querySelector('[data-wizard-fields]'),review=d.querySelector('[data-wizard-review]'),progress=d.querySelector('[data-wizard-progress]');
 let type='',form=null,approved=false;
 const titles={expense:'Nouvelle dépense',refund:'Remboursement d’une dépense avancée',transfer:'Virement interne',debt:'Rembourser une dette personnelle',receivable:'Encaisser une créance'};
 const stage=n=>{choose.hidden=n!==1;fields.hidden=n!==2;review.hidden=n!==3;progress.textContent='Étape '+n+' sur 3';};
 const reset=()=>{approved=false;form=null;stage(1);};
 d.addEventListener('close',reset);
 for(const button of d.querySelectorAll('[data-wizard-type]'))button.addEventListener('click',()=>{
 type=button.dataset.wizardType;approved=false;
 for(const p of d.querySelectorAll('[data-operation-panel]'))p.hidden=p.dataset.operationPanel!==(type==='refund'?'transfer':type);
 form=d.querySelector('[data-operation-panel="'+(type==='refund'?'transfer':type)+'"] form');
 d.querySelector('[data-wizard-heading]').textContent=titles[type];
 for(const [key,normal,refundLabel] of [['source','Compte source','Compte qui est censé financer la dépense'],['dest','Compte destinataire','Compte ayant avancé la dépense'],['amount','Montant','Montant à rembourser']]){const el=d.querySelector('[data-wizard-'+key+'-label]');if(el)el.textContent=type==='refund'?refundLabel:normal;}
 const refund=d.querySelector('[name=refund_envelope]');
 if(refund){refund.required=type==='refund';refund.disabled=type!=='refund';if(type!=='refund')refund.value='';}
 for(const el of d.querySelectorAll('[data-wizard-refund]'))el.hidden=type!=='refund';
 stage(2);
 });
 d.querySelector('[data-wizard-back]').addEventListener('click',reset);
 d.querySelector('[data-wizard-edit]').addEventListener('click',()=>stage(2));
 for(const f of d.querySelectorAll('form'))f.addEventListener('submit',event=>{
 if(approved&&f===form)return;
 event.preventDefault();if(f!==form)return;
 const source=f.elements.account,dest=f.elements.destination;
 if(source&&dest&&source.value===dest.value){dest.setCustomValidity('Choisissez un compte différent du compte source.');dest.reportValidity();return;}
 const summary=d.querySelector('[data-wizard-summary]');summary.replaceChildren();
 const add=(label,value)=>{const dt=document.createElement('dt'),dd=document.createElement('dd');dt.textContent=label;dd.textContent=value;summary.append(dt,dd);};
 const selected=el=>el?.selectedOptions?.[0]?.textContent?.trim()||'';
 add('Type',titles[type]);add('Compte',selected(source||f.querySelector('[data-expense-account]')));
 if(dest)add('Destination',selected(dest));
 if(type==='expense')add('Enveloppe',f.querySelector('[data-associate-envelope]')?.checked?selected(f.elements.envelope):'Aucune');
 if(type==='refund')add('Enveloppe',selected(f.elements.refund_envelope));
 if(f.elements.debt){add('Dette ou créance',selected(f.elements.debt));add('Impact bancaire',f.elements.included.checked?'Déjà compris':'Mettre à jour le solde');}
 add('Montant',f.elements.amount.value);add('Date',f.elements.booked.value);
 if(type==='expense'){add('Solde avant',f.querySelector('[data-balance-before]').textContent);add('Solde après',f.querySelector('[data-balance-after]').textContent);add('Impact sur le solde',f.elements.included_in_balance.checked?'Déjà compris — aucune déduction':'Déduire la dépense');}
 const label=f.elements.label||f.elements.name;if(label?.value)add('Libellé',label.value);
 stage(3);
 });
 for(const el of d.querySelectorAll('[name=destination],[name=account]'))el.addEventListener('change',()=>{const dest=el.form.elements.destination;if(dest)dest.setCustomValidity('');});
 d.querySelector('[data-wizard-save]').addEventListener('click',()=>{if(form){approved=true;form.requestSubmit();approved=false;}});
 reset();
 }
}

/* Shared creation wizard: preserve native forms and server validation. */
for(const form of document.querySelectorAll('[data-create-wizard]')){
 const steps=Array.from(form.querySelectorAll('[data-create-step]'));
 if(!steps.length)continue;
 const submit=form.querySelector('button:not([type]),button[type=submit]');
 if(!submit)continue;
 const make=(tag,txt)=>{const el=document.createElement(tag);el.textContent=txt;return el;};
 const progress=make('p','');progress.className='wizard-progress';form.prepend(progress);
 const heading=make('h4','');progress.after(heading);
 const review=document.createElement('dl');review.className='wizard-review';form.insertBefore(review,submit);
 const back=make('button','Retour'),next=make('button','Continuer');back.type=next.type='button';back.className='account-secondary';
 const actions=document.createElement('div');actions.className='execution-actions';submit.before(actions);actions.append(back,next,submit);
 let stage=0;
 const kind=form.elements.kind,source=form.elements.account,dest=form.elements.destination;
 function conditional(){
  const credit=form.elements.credit_create_schedule;
  if(credit){
   const option=form.querySelector('[data-credit-option]'),fields=form.querySelector('[data-credit-fields]');
   const isCredit=kind.value==='Crédit';option.hidden=!isCredit;credit.disabled=!isCredit;
   if(!isCredit)credit.checked=false;
   fields.hidden=!credit.checked;
   for(const el of fields.querySelectorAll('input,select'))el.disabled=!credit.checked;
   const source=form.elements.credit_source;
   for(const opt of source.options)opt.disabled=!!opt.value&&opt.dataset.currency!==form.elements.currency.value.toUpperCase();
   if(source.selectedOptions[0]?.disabled)source.value='';
  }
  if(!dest)return;
  const allowed=['Virement interne','Épargne'].includes(kind.value);
  dest.disabled=!allowed;dest.required=kind.value==='Virement interne';dest.closest('label').hidden=!allowed;
  if(!allowed)dest.value='';
  for(const opt of dest.options)opt.disabled=!!opt.value&&opt.value===source.value;
  if(dest.value===source.value)dest.value='';
  const variable=form.elements.variable;if(variable){variable.closest('label').hidden=kind.value!=='Dépense';if(kind.value!=='Dépense')variable.checked=false;}
 }
 function show(){
  conditional();
  steps.forEach((el,i)=>el.hidden=i!==stage);
  review.hidden=stage!==steps.length;
  progress.textContent='Étape '+(stage+1)+' sur '+(steps.length+1);
  heading.textContent=stage===steps.length?'Vérifiez votre saisie':steps[stage].dataset.createStep;
  back.hidden=stage===0;next.hidden=stage===steps.length;submit.hidden=stage!==steps.length;
  if(stage===steps.length){review.replaceChildren();for(const el of form.querySelectorAll('input,select,textarea')){
   if(el.type==='hidden'||el.disabled||!el.name||(!el.value&&el.type!=='checkbox'))continue;
   const label=el.closest('label');if(!label||label.hidden)continue;
   const title=Array.from(label.childNodes).filter(n=>n.nodeType===3).map(n=>n.textContent).join('').trim()||el.name;
   const value=el.type==='checkbox'?(el.checked?'Oui':'Non'):el.tagName==='SELECT'?el.selectedOptions[0]?.textContent:el.value;
   review.append(make('dt',title),make('dd',value||'—'));
  }}
 }
 function advance(){for(const el of steps[stage].querySelectorAll('input,select,textarea'))if(!el.checkValidity()){el.reportValidity();return;}stage++;show();}
 next.addEventListener('click',advance);back.addEventListener('click',()=>{stage--;show();});
 form.addEventListener('change',conditional);
 form.addEventListener('submit',ev=>{if(stage<steps.length){ev.preventDefault();advance();}});
 form.addEventListener('invalid',ev=>{const idx=steps.findIndex(el=>el.contains(ev.target));if(idx>=0&&idx!==stage){stage=idx;show();}},true);
 form.closest('dialog')?.addEventListener('close',()=>{stage=0;show();});show();
}

for(const f of document.querySelectorAll('[data-debt-operation]')){
 const debt=f.elements.debt,account=f.elements.account,amount=f.elements.amount;
 function update(){
  const opt=debt.selectedOptions[0];if(!opt)return;
  for(const a of account.options)a.disabled=!!a.value&&a.dataset.currency!==opt.dataset.currency;
  if(account.selectedOptions[0]?.disabled)account.value='';
  const n=Number(amount.value.replace(',','.')),remaining=Number(opt.dataset.remaining);
  amount.setCustomValidity(amount.value&&(!Number.isFinite(n)||n<=0||n>remaining)?'Montant supérieur au restant ou invalide.':'');
  f.querySelector('[data-debt-preview]').textContent=n>0&&n<=remaining?'Restant après remboursement : '+(remaining-n).toLocaleString('fr-FR',{style:'currency',currency:opt.dataset.currency}):'';
 }
 f.addEventListener('input',update);f.addEventListener('change',update);update();
}

for(const f of document.querySelectorAll('[data-finance-export]')){
 function update(){for(const panel of f.querySelectorAll('[data-export-mode]')){panel.hidden=panel.dataset.exportMode!==f.elements.export_mode.value;for(const el of panel.querySelectorAll('input'))el.disabled=panel.hidden;}}
 f.elements.export_mode.addEventListener('change',update);update();
}
