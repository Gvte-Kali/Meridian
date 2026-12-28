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
}finally{await browser.close()}
})().catch(e=>{console.error(e.message.slice(0,300));process.exitCode=1});
