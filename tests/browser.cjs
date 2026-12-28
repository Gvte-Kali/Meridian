// Synthetic, isolated local instance only (tests/verify_wealth.py with M10_UI=1).
const {chromium} = require('playwright')
const assert = require('node:assert/strict')
const url = process.env.TEST_URL
assert.equal(url, 'http://127.0.0.1:8108')
assert(process.env.TEST_PASSWORD)
async function run(){
  const browser = await chromium.launch({executablePath:process.env.CHROMIUM_PATH})
  try {
    const page = await browser.newPage()
    page.setDefaultTimeout(5000)
    const go = path => page.goto(url+path)
    const form = action => page.locator('form:has(input[name=action][value="'+action+'"])').first()
    const field = (root,name) => root.locator('[name="'+name+'"]').first()
    const fill = async (root,values) => {
      for (const [k,v] of Object.entries(values)) await field(root,k).fill(v)
    }
    const click = title => page.getByText(title,{exact:true}).filter({visible:true}).first().click()
    const post = async (path,values) => {
      const csrf = await field(page,'csrf').inputValue()
      const res = await page.request.post(url+path,{form:{csrf,...values}})
      const html = await res.text()
      assert(res.ok() && !html.includes('role="alert"'),values.action)
      return html
    }
    const profile = async () => {
      await go('/parametres')
      await fill(form('profile'),{name:'Recette '+Date.now()})
      await click('Créer le profil')
      await go('/patrimoine?tab=investments')
      await page.locator('a[href*="book="]').filter({hasText:'Voir les positions'}).first().click()
      return new URL(page.url()).searchParams.get('book')
    }
    await go('/')
    await fill(page,{username:'testuser',password:process.env.TEST_PASSWORD})
    await click('Continuer')
    await page.locator('.topbar').waitFor()
    const book=await profile()
    const owner=await page.locator('.profile-picker select').inputValue()
    const isin='FR0000120271'
    await fill(form('holding'),{name:'Test',isin,units:'10',average:'10,10',price:'12'})
    await form('holding').getByRole('button',{name:'Enregistrer',exact:true}).click()
    await page.getByText('+19,00 €').first().waitFor()
    // Legacy local tiers no longer have a creation button. Exercise the
    // maintained POST handler with the authenticated browser's CSRF token.
    const sale={book,isin,sold:'10',fee:'1',goal:'10',rate:'0',tick:'0.01',unit:'€'}
    const html=await post('/simulateur?kind=CTO&pick='+book+'-'+isin,{action:'simulate',...sale})
    assert(html.includes('11,20'))
    await post('/revente',{action:'order',...sale})
    await go('/revente')
    await click('Annuler le palier')
    await page.getByText(/annulé/).first().waitFor()
    const preview=async()=>{
      await go('/activite?tab=import')
      await field(page,'file').setInputFiles('tests/fixtures/trade_republic_fr.csv')
      await click('Prévisualiser')
      await page.locator('.csv-counts').waitFor()
    }
    await preview()
    await click('Valider l’import')
    await page.locator('.import-register a').first().waitFor()
    await preview()
    assert.equal(await page.locator('.csv-counts div').filter({hasText:'Nouvelles'}).locator('b').textContent(),'0')
    await go('/activite')
    const lot=await form('delete_import').locator('[name=id]').inputValue()
    await post('/activite',{action:'undo',id:lot})
    await go('/activite')
    await page.locator('tr[data-kind="annulé"]').waitFor()
    await page.setViewportSize({width:390,height:844})
    await profile()
    assert.equal(await page.locator('[data-search]').count(),0)
    await page.locator('.profile-picker summary').click()
    await field(form('switch'),'profile').selectOption(owner)
    await click('Valider')
    await go('/patrimoine?tab=dashboard&book='+book)
    await page.getByText('+19,00 €').first().waitFor()
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
    await page.locator('.row-toggle').first().click()
    await click('Enregistrer une opération réalisée')
    await field(form('movement'),'side').selectOption('vente')
    await fill(form('movement'),{quantity:'5',amount:'12',fees:'1'})
    await click('Confirmer l’opération')
    await page.getByText('+8,50 €').first().waitFor()
    await go('/patrimoine?tab=projection')
    await page.locator('summary').filter({hasText:'Projection d’épargne'}).click()
    const projection=form('project_plan')
    await fill(projection,{years:'2',inflation:'0',capital_goal:'200'})
    for(const input of await projection.locator('article input').all()){
      const name=await input.getAttribute('name')
      await input.fill(name==='initial_'+book?'100':name==='monthly_'+book?'10':'0')
    }
    await projection.locator('button').last().click()
    await page.getByText(/Objectif 200,00 € : 10 mois/).first().waitFor()
    await page.locator('.profile-picker summary').click()
    await click('Se déconnecter')
    await field(page,'password').waitFor()
    console.log('Parcours Chromium réussi')
  }finally{await browser.close()}
}
run().catch(e=>{console.error(e.message.slice(0,420));process.exitCode=1})
