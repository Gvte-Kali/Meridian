(() => {
"use strict";
const form=document.getElementById("free-sim"), result=document.getElementById("sim-result"), error=document.getElementById("sim-error");
const money=new Intl.NumberFormat("fr-FR",{style:"currency",currency:"EUR"});
const decimal=new Intl.NumberFormat("fr-FR",{maximumFractionDigits:10});
const get=n=>form.elements.namedItem(n);
function num(n,optional=false){const raw=get(n).value.trim().replace(",",".");if(optional&&!raw)return null;if(!/^\d+(?:\.\d{1,10})?$/.test(raw))throw Error("Valeur décimale invalide : "+get(n).dataset.label);return Number(raw);}
function calculate(){
const held=num("held"), buy=num("buy"), entry=num("entry"), quote=num("quote",true), amount=num("sold",true), goal=num("goal"), tick=num("tick"), margin=num("margin");
const pea=get("envelope").value==="PEA", pct=get("sold_unit").value==="percent";
const sold=amount===null?held:pct?(amount===100?held:Math.floor(held*amount/100*1e10+1e-8)/1e10):amount;
if(!(held>0&&buy>0&&tick>0&&sold>0&&sold<=held&&(!pct||amount===null||amount<=100))||quote===0)throw Error("Vérifiez les prix et la quantité à vendre.");
const cost=held*buy+entry,basis=cost*sold/held,taxRate=pea?0:0.314;
const desired=get("unit").value==="percent"?goal*basis/100:goal;
const grossGoal=get("goal_tax").value==="after"?desired/(1-taxRate):desired;
const fee=gross=>pea?Math.min(1,gross*.005):1;
const raw=g=>Math.min((basis+1+g)/sold,pea?(basis+g)/(sold*.995):Infinity);
const ceil=g=>Math.ceil(raw(g)/tick-1e-10)*tick;
const target=ceil(grossGoal+margin),gross=target*sold,fees=fee(gross),profit=gross-fees-basis,tax=Math.max(0,profit)*taxRate;
const values={target:money.format(target),net:money.format(profit-tax),breakEven:money.format(ceil(0)),profitable:money.format((Math.floor(raw(0)/tick+1e-10)+1)*tick),basis:money.format(basis),pru:money.format(cost/held),sold:decimal.format(sold),remaining:decimal.format(held-sold),gross:money.format(gross),fees:money.format(fees),liquid:money.format(gross-fees),profit:money.format(profit),tax:money.format(tax),return:decimal.format((profit-tax)/basis*100)+" %",current:quote===null?"Non renseigné":money.format(quote*sold-fee(quote*sold)-basis),recover:money.format(ceil(cost-basis))};
if(!Number.isFinite(target)||!Number.isFinite(profit)||target/tick>Number.MAX_SAFE_INTEGER)throw Error("Valeurs trop grandes pour une simulation fiable.");
for(const [key,value] of Object.entries(values))document.getElementById("sim-"+key).textContent=value;
result.hidden=false;error.textContent="";result.scrollIntoView({block:"nearest",behavior:"smooth"});
}
form.addEventListener("submit",e=>{e.preventDefault();try{calculate()}catch(e){result.hidden=true;error.textContent=e.message;}});
form.addEventListener("input",()=>{result.hidden=true;error.textContent="";});
document.querySelectorAll("[data-sim-pct]").forEach(b=>b.addEventListener("click",()=>{get("sold_unit").value="percent";get("sold").value=b.dataset.simPct;result.hidden=true;}));
document.getElementById("sim-example").addEventListener("click",()=>{Object.entries({envelope:"CTO",held:"0.5",buy:"100",entry:"1",quote:"105",sold:"100",sold_unit:"percent",goal:"5",unit:"eur",goal_tax:"after",tick:"0.01",margin:"0.50"}).forEach(([k,v])=>get(k).value=v);form.requestSubmit();});
})();