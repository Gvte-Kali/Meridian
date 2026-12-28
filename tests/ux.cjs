const {chromium}=require('playwright'),fs=require('fs');
(async()=>{
const browser=await chromium.launch({executablePath:'/usr/bin/chromium',args:['--no-sandbox']});
try {
const p=await browser.newPage({viewport:{width:375,height:812}});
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
fs.mkdirSync('/tmp/uxpics',{recursive:true});
const snap=async name=>p.screenshot({path:'/tmp/uxpics/'+name+'.png'});
for(const width of [320,360,375,390,430,768,1024,1440]){
await p.setViewportSize({width,height:830});
for(const [i,path] of ['/patrimoine','/patrimoine?tab=courant','/patrimoine?tab=budget','/patrimoine?tab=investments','/patrimoine?tab=projection','/patrimoine?tab=analysis','/simulateur','/activite','/parametres','/activite?tab=import'].entries()){
await go(path);
if(await p.locator('.topbar .upload:visible').count()!==1)throw Error('import '+path);
if(await p.locator('.dock>a:visible').count()!==(width<800?4:0))throw Error('dock '+path);
if(await p.locator('.topbar a:visible,.dock>a:visible,.dock summary:visible').evaluateAll(nodes=>nodes.some(node=>node.offsetWidth<44||node.offsetHeight<44)))throw Error('target '+path);
if(await p.evaluate(()=>[document.documentElement,document.querySelector('main')].some(e=>e.scrollWidth>e.clientWidth+1)))throw Error('overflow '+width+' '+path);
if(width==390||width==1440&&i==0)await snap(width+'-'+i);
if(i==0&&width<800){await p.locator('.dock summary').click();if(width===390)await snap('more');await p.locator('.dock nav a').last().click();await p.waitForURL('**/parametres')}
}
console.log(width,'OK')}
await p.setViewportSize({width:390,height:830});
await go('/patrimoine?tab=budget&view=monthly');
await snap('monthly');
await go('/patrimoine?tab=budget&view=journal');
await p.getByText('Journal bancaire',{exact:true}).waitFor();
await go('/patrimoine?tab=investments');
await p.getByRole('button',{name:'Consulter',exact:true}).first().click();
await snap('instrument');
await p.locator('.upload').click();
await p.locator('input[type=file]').setInputFiles({name:'exemple.csv',mimeType:'text/csv',buffer:Buffer.from('Date,Montant,Devise\n2025-02-02,-12.50,EUR')});
await p.locator('[data-bank] select').selectOption("1");
await p.getByRole('button',{name:'Prévisualiser'}).click();
await p.getByText('Confirmer 1 opération(s)').waitFor();
await snap('preview');
await go('/patrimoine');
await p.locator('.profile-picker summary').click();
await p.locator('.theme-icon').click();
await p.locator('html.dark main').waitFor();
await snap('dark');
await p.locator('.profile-picker summary').click();
await p.locator('.theme-icon').click();
await p.locator('html:not(.dark) main').waitFor();
console.log('Additional flows OK')
}finally{await browser.close()}
})().catch(e=>{console.error(e.message.slice(0,300));process.exitCode=1});
