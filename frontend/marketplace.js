"use strict";
const API_URL = "http://" + (window.location.hostname || "localhost") + ":8080";
const el = id => document.getElementById(id);
const setText = (id, value) => { el(id).textContent = value; };
let current = null, chart = null, period = "6", requestId = 0, pending = null;
const DAY = 86400000;
function numeric(value) { return typeof value === "number" && Number.isFinite(value) ? value : null; }
function money(value, currency) {
    if (numeric(value) === null) return "—";
    const amount = value.toLocaleString("en-US", {minimumFractionDigits:2, maximumFractionDigits:2});
    return amount + (currency ? " " + currency : "");
}
function median(values) {
    if (!values.length) return null;
    const a = [...values].sort((x,y) => x-y), m = Math.floor(a.length/2);
    return a.length % 2 ? a[m] : (a[m-1]+a[m])/2;
}
function utcDay() {
    const now = new Date();
    return Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate());
}
function validSales(rows) {
    return (Array.isArray(rows) ? rows : []).filter(r => r && typeof r.dateOrdered === "string")
        .map(r => {
            let date = r.dateOrdered.trim();
            if (/^\d{4}-\d{2}-\d{2}$/.test(date)) date += "T00:00:00Z";
            else if (!/(Z|[+-]\d{2}:?\d{2})$/i.test(date)) date += "Z";
            return {time:Date.parse(date), price:numeric(r.unitPrice), quantity:numeric(r.quantity), seller:r.sellerCountry || "—"};
        })
        .filter(r => Number.isFinite(r.time) && r.time < utcDay()+DAY && r.price > 0 && r.quantity > 0)
        .sort((a,b) => a.time-b.time || a.price-b.price || a.quantity-b.quantity);
}
function score(rows) {
    if (rows.length < 10) return null;
    const prices = rows.map(r => r.price);
    const last = median(prices.slice(-5)), prior = median(prices.slice(-10,-5));
    const mean = prices.reduce((a,b)=>a+b,0)/prices.length;
    const sd = Math.sqrt(prices.reduce((n,x)=>n+(x-mean)**2,0)/(prices.length-1));
    const change = 100*(last/prior-1), cv = 100*sd/mean;
    const activity = rows.filter(r => r.time >= utcDay()-89*DAY).length;
    const clamp = n => Math.max(0, Math.min(100,n));
    const components = [clamp(50+2*change),clamp(100-2*cv),clamp(10*activity)];
    return {total:.4*components[0]+.3*components[1]+.3*components[2],components,change,cv,activity};
}
function updateScore(rows,currency,reportedCondition,requestedCondition) {
    const result = score(rows), factors = el("market-factors");
    factors.replaceChildren();
    setText("market-score",result ? result.total.toFixed(2) : "—");
    const matchingCondition = requestedCondition === "NEW" ? ["N","NEW"] : ["U","USED"];
    const verified = currency && matchingCondition.includes(String(reportedCondition || "").toUpperCase());
    setText("market-score-status",result ? (verified ? "Experimental score" : "Provisional — currency or condition not confirmed") : "Insufficient data: " + rows.length + " of 10 required sales.");
    if (!result) return;
    const data = [
        ["Price momentum · 40%",result.components[0],"Last-five vs previous-five median: "+result.change.toFixed(2)+"%","#c31f2c"],
        ["Price consistency · 30%",result.components[1],"Transaction price dispersion (CV): "+result.cv.toFixed(2)+"%","#1a5fb4"],
        ["Recorded activity · 30%",result.components[2],result.activity+" transactions in the last 90 UTC calendar days","#1e7a3d"]
    ];
    for (const [name,value,detail,color] of data) {
        const row = document.createElement("div"); row.className = "market-factor";
        const label = document.createElement("div"); label.className="market-factor-label";
        const title=document.createElement("span");title.textContent=name;
        const val=document.createElement("strong");val.textContent=value.toFixed(1)+" / 100";
        label.append(title,val);
        const bar=document.createElement("div");bar.className="market-factor-bar";
        const fill=document.createElement("span");fill.style.width=value+"%";fill.style.background=color;bar.append(fill);
        const note=document.createElement("p");note.textContent=detail;
        row.append(label,bar,note);factors.append(row);
    }
}
function chartStart(months) {
    const today = new Date(utcDay()), original = today.getUTCDate();
    today.setUTCDate(1); today.setUTCMonth(today.getUTCMonth()-months);
    const endOfMonth = new Date(Date.UTC(today.getUTCFullYear(),today.getUTCMonth()+1,0)).getUTCDate();
    today.setUTCDate(Math.min(original,endOfMonth));
    return today.getTime();
}
function dateLabel(time) { return new Date(time).toISOString().slice(0,10); }
function renderChart() {
    if (chart) { chart.destroy(); chart=null; }
    if (!current) return;
    const cutoff = period === "ALL" ? -Infinity : chartStart(Number(period));
    const visible = current.rows.filter(r=>r.time>=cutoff);
    const note = visible.length ? visible.length+" recorded sales in this range. Each dot is an actual returned transaction; no prices are interpolated." : "No recorded transactions in this range. Try a longer period or All.";
    setText("market-chart-note",note);
    if (!visible.length) return;
    if (typeof Chart !== "function") {setText("market-chart-note",note+" Chart.js could not load.");return;}
    chart = new Chart(el("market-chart"),{type:"scatter",data:{datasets:[{
        label:"Recorded unit sale price",data:visible.map(r=>({x:r.time,y:r.price,quantity:r.quantity})),
        backgroundColor:"#1e7a3d",pointRadius:4,pointHoverRadius:6
    }]},options:{responsive:true,maintainAspectRatio:false,
        plugins:{legend:{display:false},tooltip:{callbacks:{title:items=>dateLabel(items[0].parsed.x),label:item=>money(item.parsed.y,current.currency)+" · Quantity "+item.raw.quantity}}},
        scales:{x:{type:"linear",ticks:{maxTicksLimit:7,callback:v=>new Date(v).toLocaleDateString("en-US",{month:"short",day:"numeric",timeZone:"UTC"})},grid:{display:false}},
            y:{ticks:{callback:v=>money(v,current.currency)},grid:{color:"#24231c14"}}}
    }});
}
function renderSales(rows,currency) {
    const body=el("market-sales");body.replaceChildren();
    const recent=[...rows].reverse().slice(0,25);
    setText("market-table-count",recent.length+" of "+rows.length+" valid returned records");
    if (!recent.length) {
        const tr=document.createElement("tr"),td=document.createElement("td");td.colSpan=4;td.textContent="No valid dated sales returned.";tr.append(td);body.append(tr);return;
    }
    for(const row of recent) {
        const tr=document.createElement("tr");
        for(const val of [dateLabel(row.time),money(row.price,currency),row.quantity,row.seller]){
            const td=document.createElement("td");td.textContent=val;tr.append(td);
        }
        body.append(tr);
    }
}
function renderQuote(data, number, condition) {
    if (!data || typeof data.guide !== "object" || data.guide === null) throw new Error("Unexpected response from BrickLink.");
    const g=data.guide, rows=validSales(g.sales);
    const currency=typeof data.currencyCode==="string" && /^[A-Z]{3}$/.test(data.currencyCode) ? data.currencyCode : "";
    current={rows,currency};
    setText("market-set-label","SET #"+number+" · "+(condition==="NEW"?"New / Sealed":"Built / Used")+" (requested)");
    setText("market-name",typeof data.name==="string" && data.name.trim()?data.name:"LEGO set "+number);
    const reported=String(data.reportedCondition||"").toUpperCase();
    setText("market-meta","Currency: "+(currency||"not reported")+" · Condition reported: "+(reported||"not reported"));
    const hasSales=rows.length>0 || (numeric(g.totalQuantity)||0)>0;
    setText("market-avg",hasSales?money(numeric(g.averagePrice)>0?g.averagePrice:null,currency):"—");
    setText("market-median",money(median(rows.map(r=>r.price)),currency));
    setText("market-count",String(rows.length));
    setText("market-units",rows.reduce((n,r)=>n+r.quantity,0)+" units in valid records");
    for(const [id,key] of [["market-min","minPrice"],["market-max","maxPrice"],["market-weighted","quantityAveragePrice"]]){
        setText(id,hasSales?money(numeric(g[key])>0?g[key]:null,currency):"—");
    }
    const last=rows[rows.length-1];
    setText("market-latest",last?money(last.price,currency):"—");
    setText("market-latest-date",last?dateLabel(last.time):"—");
    setText("market-activity",String(rows.filter(r=>r.time>=utcDay()-89*DAY).length));
    el("market-add").href="index.html?"+new URLSearchParams({set:number,condition}).toString()+"#add-set";
    el("market-results").hidden=false;
    renderChart();renderSales(rows,currency);updateScore(rows,currency,reported,condition);
}
async function search() {
    const number=el("market-number").value.trim().replace(/-1$/,""), condition=el("market-condition").value;
    if (!/^\d{4,7}$/.test(number)) {
        setText("market-status","Enter a valid numeric LEGO set number.");el("market-status").classList.add("error");return;
    }
    const id=++requestId;
    if (pending) pending.abort();
    pending=new AbortController();
    const timer=setTimeout(()=>pending && id===requestId && pending.abort(),30000);
    el("market-submit").disabled=true;el("market-submit").textContent="Researching...";
    el("market-status").classList.remove("error");setText("market-status","Retrieving BrickLink sales for set "+number+"...");
    el("market-results").hidden=true;current=null;
    if(chart){chart.destroy();chart=null;}
    try {
        const response=await fetch(API_URL+"/api/bricklink/market/"+encodeURIComponent(number)+"?condition="+encodeURIComponent(condition),{credentials:"include",signal:pending.signal});
        if(!response.ok)throw new Error(response.status===404?"Marketplace endpoint not found. Restart the updated Spring Boot backend.": "Market data unavailable (HTTP "+response.status+"). Check the set number and backend connection.");
        const data=await response.json();
        if(id!==requestId)return;
        renderQuote(data,number,condition);
        setText("market-status","Market research loaded from the BrickLink sold-price guide.");
    }catch(error){
        if(id!==requestId)return;
        el("market-results").hidden=true;el("market-status").classList.add("error");
        setText("market-status",error.name==="AbortError"?"The request timed out. Try again.":error.message==="Failed to fetch"?"Cannot connect to Spring Boot. Confirm the backend is running on port 8080.":error.message);
    }finally{
        clearTimeout(timer);
        if(id===requestId){pending=null;el("market-submit").disabled=false;el("market-submit").textContent="Research set";}
    }
}
el("market-search").addEventListener("submit",e=>{e.preventDefault();search();});
el("market-condition").addEventListener("change",()=>{if(el("market-number").value.trim())search();});
document.querySelectorAll("[data-set]").forEach(button=>button.addEventListener("click",()=>{el("market-number").value=button.dataset.set;search();}));
document.querySelectorAll("#market-periods button").forEach(button=>button.addEventListener("click",()=>{
    period=button.dataset.period;
    document.querySelectorAll("#market-periods button").forEach(b=>b.classList.toggle("active",b===button));
    renderChart();
}));
