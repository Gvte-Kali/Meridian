const {chromium}=require('playwright'),fs=require('fs');
(async()=>{
const browser=await chromium.launch({executablePath:'/usr/bin/chromium',args:['--no-sandbox']});
try {
const p=await browser.newPage({locale:"fr-FR",viewport:{width:375,height:812}});
const errors=[]; p.on('pageerror',()=>errors.push('JS')); p.on('response',r=>{if(r.status()>=500)errors.push('HTTP '+r.status())});
p.setDefaultTimeout(3500);
await p.goto('http://127.0.0.1:8108/');
const fill=(k,v)=>p.locator('[name="'+k+'"]').first().fill(v);
await fill('username','testuser');await fill('password',process.env.UX_PASSWORD);
await p.getByText('Continuer',{exact:true}).click();
await p.locator('.dock').waitFor();
if(await p.locator('html.dark').count()){
  await p.locator('.profile-picker summary').click();
  await p.locator('.theme-icon').click();
  await p.locator('html:not(.dark) main').waitFor();
}
const go=async path=>{let r=await p.goto('http://127.0.0.1:8108'+path);if(r.status()!=200)throw Error(path)};
fs.mkdirSync('/tmp/budgetpics',{recursive:true});
const snap=async name=>{await p.waitForLoadState('networkidle');await p.screenshot({path:'/tmp/budgetpics/'+name+'.png',animations:'disabled'})};
for(const width of [320,360,375,390,430,768,1024,1440,1920]){
await p.setViewportSize({width,height:830});
for(const [i,path] of ['/patrimoine','/patrimoine?tab=courant','/patrimoine?tab=budget','/patrimoine?tab=investments','/patrimoine?tab=projection','/patrimoine?tab=analysis','/simulateur','/activite','/parametres','/activite?tab=import','/patrimoine?tab=budget&view=monthly','/patrimoine?tab=budget&view=journal','/patrimoine?tab=budget&view=expenses'].entries()){
await go(path);
if(/\b\d{4}-\d{2}-\d{2}\b/.test(await p.locator("main").innerText()))throw Error("ISO visible "+path);
if(await p.evaluate(()=>{const ids=[...document.querySelectorAll("[id]")].map(e=>e.id);return new Set(ids).size!==ids.length}))throw Error('duplicate IDs '+path);
if(await p.locator('.topbar .upload:visible').count()!==1)throw Error('import '+path);
if(await p.locator('.dock>a:visible').count()!==(width<800?4:0))throw Error('dock '+path);
if(await p.locator('.topbar a:visible,.dock>a:visible,.dock summary:visible').evaluateAll(nodes=>nodes.some(node=>node.offsetWidth<44||node.offsetHeight<44)))throw Error('target '+path);
if(await p.evaluate(()=>[document.documentElement,document.querySelector('main')].some(e=>e.scrollWidth>e.clientWidth+1)))throw Error('overflow '+width+' '+path);
if(width==390||i==0)await snap(width+'-'+i);
if(i==0&&width<800){await p.locator('.dock summary').click();if(width===390)await snap('more');await p.locator('.dock nav a').last().click();await p.waitForURL('**/parametres')}
}
console.log(width,'OK')}
await p.setViewportSize({width:390,height:830});
await go('/patrimoine?tab=budget&view=monthly&panel=deadlines');
await snap('monthly');
const table=p.locator('table[data-finance-table]');
const records=table.locator('tbody tr');
if(!await records.first().getByText('Salaire démo').count())throw Error('salary not first');
await table.getByRole('button',{name:/Montant/}).click();
if(!await records.first().getByText('Courses').count())throw Error('incorrect sort');
const search=p.locator('.finance-toolbar input');
await search.fill('Placement');
if(await table.locator('tbody tr:visible').count()!==1)throw Error('filter');
await search.fill('');
await p.getByRole('button',{name:'Gérer',exact:true}).first().click();
await p.locator('dialog[open]').waitFor();
await p.keyboard.press('Escape');
await p.locator('[data-budget-month]').selectOption('02');
await p.waitForURL(/month=\d{4}-02/);
await p.locator('[data-budget-year]').selectOption('2028');
await p.waitForURL(/month=2028-02/);
await p.getByText('29/02/2028',{exact:true}).first().waitFor();
await go('/patrimoine');
await p.getByText('Voir le compte',{exact:true}).first().click();
await p.locator('dialog[open]').waitFor();
await p.keyboard.press('Escape');
await go('/patrimoine?tab=budget&view=journal');
await p.getByRole('heading',{name:'Transactions',exact:true}).waitFor();
await go('/patrimoine?tab=investments');
await p.getByRole('button',{name:'Consulter',exact:true}).first().click();
await snap('instrument');
await p.locator('.upload').click();
await p.locator('input[type=file]').setInputFiles({name:'exemple.csv',mimeType:'text/csv',buffer:Buffer.from('Date,Montant,Devise\n2025-02-02,-12.50,EUR')});
await p.locator('[data-bank] select').selectOption("1");
await p.getByRole('button',{name:'Prévisualiser'}).click();
await p.getByText('Confirmer 1 opération(s) et le solde renseigné').waitFor();
await snap('preview');
await go('/patrimoine');
await p.locator('.profile-picker summary').click();
await p.locator('.theme-icon').click();
await p.locator('html.dark main').waitFor();
await snap('dark');
await go('/patrimoine?tab=budget&view=expenses');
const openDialog=async key=>{
 await p.locator('[data-account-open="'+key+'"]:visible').first().click();
 await p.locator('dialog[open]').waitFor();
};
const submit=async (name,amount)=>{
 const dialog=p.locator('dialog[open]');
 if(amount)await dialog.locator('[name=amount]').fill(amount);
 await Promise.all([p.waitForNavigation(),dialog.getByRole('button',{name,exact:true}).click()]);
};
if(!await p.locator('[data-account-open^="envelope-"]').count()){
 await openDialog('new-envelope');
 await submit('Créer','200');
}
await openDialog('envelope-1');
await p.keyboard.press('Escape');
await openDialog('quick-expense');
await submit('Enregistrer la dépense','80');
await openDialog('expense-edit-1');
await submit('Enregistrer','75');
await openDialog('expense-edit-1');
if(!/^75([.,]0{1,2})?$/.test(await p.locator('dialog[open] [name=amount]').inputValue()))throw Error('expense edit');
await p.keyboard.press('Escape');
await snap('expenses');
await openDialog('expense-edit-1');
await submit('Supprimer la dépense déclarée');
if(await p.locator('[data-account-open^="expense-edit-"]').count())throw Error('expense deletion');
await go('/patrimoine?tab=budget&view=monthly&panel=deadlines');
await p.locator('[data-account-open="new-plan"]').click();
const newPlan=p.locator('#new-plan');
await newPlan.locator('[name=due]').fill('31');
await newPlan.locator('[name=end_month]').fill('2028-02');
await newPlan.getByText(/29\/02\/2028/).waitFor();
await snap('term');
await p.keyboard.press('Escape');
const manage=()=>p.getByRole('button',{name:'Gérer',exact:true}).first().click();
await manage();
const duration=p.locator('dialog[open] [data-duration]');
await duration.locator('[name=end_month]').fill('2099-03');
await duration.getByText(/02\/03\/2099/).waitFor();
await submit('Modifier la durée');
await manage();
if(await duration.locator('[name=end_month]').inputValue()!=='2099-03')throw Error('term not saved');
await duration.locator('[name=unlimited]').check();
await submit('Modifier la durée');
await manage();
if(!await duration.locator('[name=unlimited]').isChecked())throw Error('unlimited not saved');
await p.keyboard.press('Escape');
if(errors.length)throw Error(errors.join(','));
await p.locator('.profile-picker summary').click();
await p.locator('.theme-icon').click();
await p.locator('html:not(.dark) main').waitFor();
console.log('Additional flows OK')
}finally{await browser.close()}
})().catch(e=>{console.error(e.message.slice(0,300));process.exitCode=1});
