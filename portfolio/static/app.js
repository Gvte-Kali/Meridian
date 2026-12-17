document.documentElement.classList.toggle('dark',localStorage.theme==='dark')
document.querySelector('#theme')?.addEventListener('click',()=>{
  localStorage.theme=document.documentElement.classList.toggle('dark')?'dark':'light'
})
document.querySelector('[type=search]')?.addEventListener('input',event=>{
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
    const matches = rows.filter(r => (!kind || r.dataset.kind === kind) && r.textContent.toLowerCase().includes(query));
    page = Math.max(0, Math.min(page, Math.ceil(matches.length / 25) - 1));
    rows.forEach(r => r.hidden = true);
    matches.slice(page * 25, page * 25 + 25).forEach(r => r.hidden = false);
    table.querySelector('[data-count]').textContent = matches.length ? (page*25+1) + '–' + Math.min(matches.length,(page+1)*25) + ' / ' + matches.length : '0 opération';
    table.querySelector('[data-prev]').disabled = page === 0;
    table.querySelector('[data-next]').disabled = (page+1)*25 >= matches.length;
  };
  table.querySelector('[data-filter]').addEventListener('input',()=>{page=0;refresh()});
  table.querySelector('select[data-kind]').addEventListener('change',()=>{page=0;refresh()});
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
