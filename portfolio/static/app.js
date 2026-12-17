document.documentElement.classList.toggle('dark',localStorage.theme==='dark')
document.querySelector('#theme')?.addEventListener('click',()=>{
  localStorage.theme=document.documentElement.classList.toggle('dark')?'dark':'light'
})
document.querySelector('[type=search]')?.addEventListener('input',event=>{
  for(const item of document.querySelectorAll('[data-search]')){
    item.hidden=!item.textContent.toLowerCase().includes(event.target.value.toLowerCase())
  }
})
