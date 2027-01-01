"use strict";

function statusText(value){
  if(typeof value!=="string"||!value)return "Niet beschikbaar";
  const labels={reported:"Metingen beschikbaar",unavailable:"Niet beschikbaar",not_connected:"Niet verbonden",
    not_configured:"Niet ingesteld",detected:"Gevonden",available:"Beschikbaar"};
  return labels[value]||value.replace(/\bpartial\b/gi,"Beperkte dekking").replaceAll("_"," ");
}

function element(tag, label) {
  const node = document.createElement(tag);
  if (label !== undefined) node.textContent = label;
  return node;
}

async function getJSON(path, signal) {
  const response = await fetch(path, {cache: "no-store", signal});
  if (!response.ok) throw new Error("Request failed");
  return response.json();
}

function formatBytes(bytes) {
  if (bytes === null) return "Unavailable";
  const units = ["B", "KiB", "MiB", "GiB", "TiB", "PiB", "EiB"];
  let unit = 0;
  while (bytes >= 1024 && unit < units.length - 1) {
    bytes /= 1024;
    unit++;
  }
  return new Intl.NumberFormat(undefined, {maximumFractionDigits: 2}).format(bytes) + " " + units[unit];
}

function makeTable(headers) {
  const wrapper = element("div");
  wrapper.className = "table-scroll";
  const table = element("table");
  const header = table.createTHead().insertRow();
  for (const label of headers) {
    const cell = element("th", label);
    cell.scope = "col";
    header.append(cell);
  }
  wrapper.append(table);
  return {wrapper, header, rows: table.createTBody()};
}

function addRow(rows, cells) {
  const row = rows.insertRow();
  for (const value of cells) {
    const cell = row.insertCell();
    if (typeof value === "string") cell.textContent = value;
    else cell.append(value);
  }
}

// Responsive SVG charts use reported measurements only; missing values are never zero-filled.
function measurementChart(title, rows, series, formatter=String, mode="bar", interactive=false,ceiling=0){
  const figure=element("figure");figure.className="measurement-chart";
  figure.append(element("h3",title));
  const usable=rows.filter(row=>series.some(s=>Number.isFinite(row[s.key])&&row[s.key]>=0));
  if(!usable.length){figure.append(element("p",interactive?"Nog geen meetwaarden voor deze selectie.":"No measurements available yet."));return figure;}
  const points=rows.slice(-90),width=720,height=300,left=100,right=700,top=24,bottom=238;
  const max=Math.max(1,ceiling,...points.flatMap(r=>series.map(s=>Number.isFinite(r[s.key])&&r[s.key]>=0?r[s.key]:0)));
  const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
  svg.setAttribute("viewBox","0 0 "+width+" "+height);svg.setAttribute("role","img");svg.setAttribute("aria-label",title);
  function shape(tag,attrs,label){const node=document.createElementNS(svg.namespaceURI,tag);for(const [k,v] of Object.entries(attrs))node.setAttribute(k,String(v));if(label!==undefined)node.textContent=label;svg.append(node);return node;}
  const readout=element("p", "Wijs een datapunt aan voor de waarde.");
  if(interactive)readout.className="dashboard-chart-readout";
  for(let i=0;i<=4;i++){const y=bottom-i*(bottom-top)/4;shape("line",{x1:left,x2:right,y1:y,y2:y,stroke:"currentColor",opacity:.16});shape("text",{x:left-8,y:y+4,"text-anchor":"end",fill:"currentColor","font-size":13},formatter(max*i/4));}
  const colors=["#039be5","#28a879","#e7a23b","#a881d5"], step=(right-left)/Math.max(1,points.length);
  const x=i=>left+step*(i+.5), y=v=>bottom-v/max*(bottom-top);
  for(const [j,s] of series.entries()){let previous=null;for(const [i,row] of points.entries()){const value=row[s.key];if(!Number.isFinite(value)||value<0){previous=null;continue;}const color=colors[j%colors.length];let mark;if(mode==="line"){if(previous!==null)shape("line",{x1:previous.x,y1:previous.y,x2:x(i),y2:y(value),stroke:color,"stroke-width":2.5});mark=shape("circle",{cx:x(i),cy:y(value),r:3.5,fill:color});previous={x:x(i),y:y(value)};}else{const barWidth=Math.min(46,step*.76/series.length);mark=shape("rect",{x:x(i)-barWidth*series.length/2+j*barWidth,y:y(value),width:barWidth,height:Math.max(1,bottom-y(value)),fill:color,rx:2});}const tip=document.createElementNS(svg.namespaceURI,"title");tip.textContent=row.label+" · "+s.label+": "+formatter(value);mark.append(tip);if(interactive){
    mark.setAttribute("tabindex","0");
    mark.setAttribute("aria-label",tip.textContent);
    const show=()=>{readout.textContent=tip.textContent;};
    mark.addEventListener("focus",show);mark.addEventListener("pointerenter",show);mark.addEventListener("click",show);
  }}}
  const stride=Math.max(1,Math.ceil(points.length/5));for(let i=0;i<points.length;i+=stride)shape("text",{x:x(i),y:bottom+22,"text-anchor":"middle",fill:"currentColor","font-size":12},String(points[i].label).slice(0,20));
  const legend=element("div");legend.className="chart-legend";for(const [i,s] of series.entries()){const item=element("span",s.label);item.style.borderColor=colors[i%colors.length];legend.append(item);}
  figure.append(svg,legend);if(interactive)figure.append(readout);const expand=element("button",interactive?"Grafiek vergroten":"Enlarge chart");expand.type="button";expand.addEventListener("click",()=>{const dialog=element("dialog");dialog.className="chart-dialog";const close=element("button","Close");close.type="button";close.addEventListener("click",()=>dialog.close());dialog.addEventListener("close",()=>dialog.remove());dialog.append(element("h2",title),close,svg.cloneNode(true),legend.cloneNode(true));document.body.append(dialog);dialog.showModal();});figure.append(expand);return figure;
}
const bytesSeries=[{key:"rx",label:"Download"},{key:"tx",label:"Upload"}];

function storageCells(app) {
  const total = formatBytes(app.reported_bytes);
  return [
    formatBytes(app.data_bytes),
    formatBytes(app.config_bytes),
    app.coverage === "partial" ? "≥ " + total : total,
    statusText(app.coverage),
  ];
}

function plotHistory(samples) {
  const chart = element("canvas");
  chart.width = 720;
  chart.height = 184;
  chart.setAttribute("role", "img");
  chart.setAttribute("aria-label", "Daily reported storage. Hollow points are incomplete measurements.");
  const pen = chart.getContext("2d");
  if (!pen) return chart;

  const start = Date.parse(samples[0].day);
  const end = Date.parse(samples.at(-1).day);
  const maximum = Math.max(1, ...samples.map(sample => sample.reported_bytes));
  const baseline = 155;
  pen.strokeStyle = "#8194a8";
  pen.strokeRect(48, 21, 652, baseline - 21);
  pen.fillStyle = "#405669";
  pen.fillText(formatBytes(maximum), 48, 16);
  pen.fillText(samples[0].day, 48, 174);
  if (start !== end) pen.fillText(samples.at(-1).day, 636, 174);

  let previous;
  for (const sample of samples) {
    const day = Date.parse(sample.day);
    const x = start === end ? 374 : 48 + 652 * (day - start) / (end - start);
    const y = baseline - 134 * sample.reported_bytes / maximum;
    const complete = sample.coverage === "complete";
    pen.strokeStyle = "#125b95";
    if (complete && previous?.complete && day - previous.day === 86400000) {
      pen.beginPath();
      pen.moveTo(previous.x, previous.y);
      pen.lineTo(x, y);
      pen.stroke();
    }
    pen.beginPath();
    pen.arc(x, y, 4, 0, 2 * Math.PI);
    pen.fillStyle = complete ? "#125b95" : "#ffffff";
    pen.fill();
    pen.stroke();
    previous = {day, x, y, complete};
  }
  return chart;
}

async function loadHistory(panel, app) {
  const heading = element("h3", app.name + " storage history");
  panel.replaceChildren(heading, element("p", "Loading history…"));
  try {
    const {daily,database} = await getJSON("api/storage/history/" + encodeURIComponent(app.slug));
    if (panel.firstChild !== heading) return;
    if (!daily.length) panel.replaceChildren(heading, element("p", "No daily measurements yet."));
    else {
    const note = element("p", "Up to 90 days in UTC. Hollow points show incomplete measurements.");
    const table = makeTable(["Date (UTC)", "Data", "Configuration", "Reported total", "Coverage"]);
    for (const sample of daily.slice().reverse()) {
      addRow(table.rows, [sample.day, ...storageCells(sample)]);
    }
    const details = element("details");
    details.append(element("summary", "Show daily measurements"), table.wrapper);
    const growth=makeTable(["Period","App data and configuration growth"]);
    const latest=daily.at(-1);
    const complete=new Map(daily.filter(row=>row.coverage==="complete"&&Number.isFinite(row.reported_bytes))
      .map(row=>[Date.parse(row.day),row.reported_bytes]));
    const newest=Date.parse(latest.day);
    for(const days of [1,7,30]){
      const earlier=complete.get(newest-days*86400000);
      const current=complete.get(newest);
      const delta=current==null||earlier==null?null:current-earlier;
      addRow(growth.rows,[days+" days",delta===null?"Unavailable":(delta<0?"−":"+")+formatBytes(Math.abs(delta))]);
    }
    panel.replaceChildren(heading, note, plotHistory(daily), details,growth.wrapper);
    }
    const databaseRows=database?.daily||[];
    const databaseLabels={postgresql:"PostgreSQL files",sqlite:"SQLite files",sqlite_candidates:"SQLite file candidates",legacy:"Earlier measurements"};
    const databaseScope=row=>Object.hasOwn(databaseLabels,row.database_scope)?row.database_scope:"legacy";
    const series=[...new Set(databaseRows.map(databaseScope))].map(key=>({key,label:databaseLabels[key]}));
    panel.append(measurementChart("Database size history",
      databaseRows.map(row=>({label:row.day,[databaseScope(row)]:row.database_bytes})),series,formatBytes,"line"));
    if(!databaseRows.length){
      panel.append(element("p","No database measurements for this app. Start Control Center Database Worker and check whether the database files are in its read-only app configuration mount."));
    }
    const dbTable=makeTable(["Period","Database growth"]);
    for(const n of [1,7,30]){const value=database?.growth?.[n];addRow(dbTable.rows,[n+" days",value==null?"Unavailable":(value<0?"−":"+")+formatBytes(Math.abs(value))]);}
    panel.append(element("h3","Database growth"),element("p",(databaseRows.length?databaseLabels[databaseScope(databaseRows.at(-1))]+". ":"")+"Database files only. PostgreSQL measurements cover base/global files in the local data directory. WAL and external tablespaces are excluded. Missing measurements are not estimated."),dbTable.wrapper);
  } catch {
    if (panel.firstChild === heading) {
      panel.replaceChildren(heading, element("p", "Storage history is unavailable."));
    }
  }
}

function moduleMetrics(parent, metrics){
  const grid=element("div");
  grid.className="module-metrics";
  for(const [label,value] of metrics){
    const card=element("div");
    card.className="module-metric";
    card.append(element("span",label),element("strong",String(value)));
    grid.append(card);
  }
  parent.append(grid);
}

async function loadStorage(section) {
  try {
    const inventory = await getJSON("api/storage");
    if (inventory.checked_at) {
      section.append(element("p", "Checked " + new Date(inventory.checked_at).toLocaleString()));
    }
    const measured = inventory.apps.filter(app => app.reported_bytes !== null).length;
    moduleMetrics(section,[["Apps in inventory",inventory.apps.length],["Apps with reported sizes",measured]]);
    if (!measured) section.append(element("p", "Supervisor app sizes are unavailable."));
    if (inventory.history_status === "unavailable") {
      section.append(element("p", "New measurements could not be saved to storage history."));
    }
    if (!inventory.apps.length) return;

    section.append(element("p", "Reported totals cover app data and configuration. Docker sizes are separate and must not be added across apps; database sizes remain separate."));
    const table = makeTable(["App", "Data", "Configuration", "Reported total", "Coverage", "Image", "Unique image", "Writable layer"]);
    const history = element("div");
    history.setAttribute("aria-live", "polite");
    const views = new Map();
    const sortable = [];
    for (const app of inventory.apps) {
      const button = element("button", app.name);
      button.type = "button";
      button.setAttribute("aria-pressed", "false");
      button.addEventListener("click", () => select(app));
      views.set(app.slug, button);
      const sizes = [app.image_bytes, app.unique_image_bytes, app.writable_bytes];
      addRow(table.rows, [button, ...storageCells(app), ...sizes.map(v=>formatBytes(v??null))]);
      sortable.push({row: table.rows.lastElementChild, values: [
        app.name, app.data_bytes, app.config_bytes, app.reported_bytes, app.coverage, ...sizes,
      ]});
    }
    for (const [index, cell] of Array.from(table.header.cells).entries()) {
      const button = element("button", cell.textContent);
      button.type = "button";
      cell.replaceChildren(button);
      button.addEventListener("click", () => {
        const ascending = cell.getAttribute("aria-sort") !== "ascending";
        for (const header of table.header.cells) header.removeAttribute("aria-sort");
        cell.setAttribute("aria-sort", ascending ? "ascending" : "descending");
        sortable.sort((a, b) => {
          const left = a.values[index], right = b.values[index];
          if (left == null || right == null) return Number(left == null) - Number(right == null);
          const order = typeof left === "number" ? left - right : left.localeCompare(right);
          return ascending ? order : -order;
        });
        for (const entry of sortable) table.rows.append(entry.row);
      });
    }
    function select(app) {
      for (const [slug, button] of views) button.setAttribute("aria-pressed", String(slug === app.slug));
      loadHistory(history, app);
    }
    const search=element("input");
    search.type="search";
    search.placeholder="Search apps";
    search.setAttribute("aria-label","Search storage apps");
    const count=element("p");
    count.setAttribute("role","status");
    function filterApps(){
      const query=search.value.trim().toLocaleLowerCase();
      let visible=0;
      for(const entry of sortable){
        entry.row.hidden=!entry.values[0].toLocaleLowerCase().includes(query);
        if(!entry.row.hidden)visible++;
      }
      count.textContent=visible+" of "+sortable.length+" apps";
    }
    search.addEventListener("input",filterApps);
    filterApps();
    section.append(measurementChart("App storage comparison",inventory.apps.map(a=>({...a,label:a.name})),[{key:"data_bytes",label:"Data"},{key:"config_bytes",label:"Configuration"}],formatBytes,"bar",true),search,count,table.wrapper,history);
    select(inventory.apps[0]);
  } catch {
    section.append(element("p", "Storage inventory is unavailable."));
  }
}

const trafficPeriods = [["day","Dag"],["week","Week"],["month","Maand"],["year","Jaar"]];
const trafficViews = [["host","Server"],["app","Apps"],["peer","IP-adressen"],["device","Apparaten"],
  ["compare","OpenWrt vergelijken"],["wan","OpenWrt WAN"]];
const trafficNumber = new Intl.NumberFormat("nl-NL", {maximumFractionDigits:2});

function trafficBytes(value) {
  if (!Number.isFinite(value) || value < 0) return "—";
  const units = ["B","kB","MB","GB","TB","PB"];
  let unit=0;
  while (value >= 1000 && unit < units.length-1) {value/=1000;unit++;}
  return trafficNumber.format(value)+" "+units[unit];
}

function trafficDate(value = new Date()) {
  return [value.getFullYear(),String(value.getMonth()+1).padStart(2,"0"),String(value.getDate()).padStart(2,"0")].join("-");
}

function trafficChart(rows, period, start, end) {
  const box=element("div");
  box.className="traffic-plot";
  const chart=document.createElementNS("http://www.w3.org/2000/svg","svg");
  chart.setAttribute("viewBox","0 0 760 244");
  chart.setAttribute("role","img");
  chart.setAttribute("aria-label","Verkeer over tijd");
  function mark(tag,attrs,text){
    const node=document.createElementNS(chart.namespaceURI,tag);
    for(const [key,value] of Object.entries(attrs))node.setAttribute(key,value);
    if(text!==undefined)node.textContent=text;
    chart.append(node);
    return node;
  }
  const points=new Map(rows.map(row=>[row.bucket,row]));
  const slots=[];
  const from=Date.parse(start+"T00:00:00Z"), to=Date.parse(end+"T00:00:00Z");
  const count=period==="day"?24:period==="year"?12:Math.min(31,1+Math.round((to-from)/86400000));
  for(let i=0;i<count;i++){
    const bucket=period==="day"?start+"T"+String(i).padStart(2,"0"):
      period==="year"?start.slice(0,4)+"-"+String(i+1).padStart(2,"0"):
      new Date(from+i*86400000).toISOString().slice(0,10);
    slots.push({bucket,...points.get(bucket)});
  }
  const peak=Math.max(1,...slots.flatMap(row=>[row.rx||0,row.tx||0]));
  const left=87,right=739,top=15,zero=111,bottom=207;
  const x=i=>left+i*(right-left)/Math.max(1,slots.length-1);
  mark("rect",{x:left,y:top,width:right-left,height:bottom-top,rx:9,class:"traffic-grid-bg"});
  for(const fraction of [-1,-.5,0,.5,1]){
    const y=zero-fraction*(zero-top);
    mark("line",{x1:left,x2:right,y1:y,y2:y,class:fraction===0?"traffic-zero":"traffic-gridline"});
    mark("text",{x:left-10,y:y+4,"text-anchor":"end"},(fraction<0?"−":"")+trafficBytes(peak*Math.abs(fraction)));
  }
  for(const [key,sign] of [["rx",1],["tx",-1]]){
    let segment=[];
    function flush(){
      if(!segment.length)return;
      const path=segment.map(([a,b])=>a+" "+b).join(" L ");
      mark("path",{d:"M "+segment[0][0]+" "+zero+" L "+path+" L "+segment.at(-1)[0]+" "+zero+" Z",class:"traffic-fill "+key});
      mark("path",{d:"M "+path,class:"traffic-line "+key});
      for(const [cx,cy] of segment)mark("circle",{cx,cy,r:2.5,class:"traffic-point "+key});
      segment=[];
    }
    slots.forEach((row,i)=>{
      if(Number.isFinite(row[key]))segment.push([x(i),zero-sign*(zero-top)*row[key]/peak]);
      else flush();
    });
    flush();
  }
  const stride=period==="day"?4:Math.max(1,Math.ceil(slots.length/6));
  slots.forEach((row,i)=>{
    if(i%stride===0)mark("text",{x:x(i),y:231,"text-anchor":"middle"},period==="day"?row.bucket.slice(-2)+":00":row.bucket.slice(5));
  });
  const detail=element("p","Wijs een meetpunt aan voor de waarden.");
  detail.className="traffic-plot-detail";
  slots.forEach((row,i)=>{
    if(!Number.isFinite(row.rx)&&!Number.isFinite(row.tx))return;
    const label=row.bucket.replace("T"," ")+" · Download "+trafficBytes(row.rx)+" · Upload "+trafficBytes(row.tx);
    const step=(right-left)/Math.max(1,slots.length-1);
    const hit=mark("rect",{x:Math.max(left,x(i)-step/2),y:top,width:Math.min(right,x(i)+step/2)-Math.max(left,x(i)-step/2),
      height:bottom-top,tabindex:0,role:"img","aria-label":label,class:"traffic-hit"});
    for(const event of ["pointerenter","focus"])hit.addEventListener(event,()=>{detail.textContent=label;});
  });
  box.append(chart,detail);
  return box;
}

function trafficTable(headers, rows, columns, label, renderCell) {
  const table=makeTable(headers);
  table.wrapper.tabIndex=0;
  table.wrapper.setAttribute("aria-label",label);
  const filter=element("input");
  filter.type="search";
  filter.placeholder="Zoeken…";
  filter.setAttribute("aria-label",label+" filteren");
  let column=headers.length-1, ascending=false;
  function refresh(){
    const term=filter.value.trim().toLocaleLowerCase("nl");
    const visible=rows.map(row=>({row,cells:columns(row)})).filter(({cells})=>cells.some(value=>String(value??"").toLocaleLowerCase("nl").includes(term)));
    visible.sort((a,b)=>{
      const left=a.cells[column],right=b.cells[column];
      if(left==null||right==null)return Number(left==null)-Number(right==null);
      const delta=typeof left==="number"&&typeof right==="number"?left-right:String(left).localeCompare(String(right),"nl",{numeric:true});
      return ascending?delta:-delta;
    });
    table.rows.replaceChildren();
    for(const {row,cells} of visible)addRow(table.rows,cells.map((value,i)=>
      renderCell?.(row,i)??(i>=headers.length-3?trafficBytes(value):String(value??"—"))));
    if(!visible.length){
      const cell=table.rows.insertRow().insertCell();
      cell.colSpan=headers.length;
      cell.textContent="Geen overeenkomende metingen.";
    }
  }
  Array.from(table.header.cells).forEach((cell,i)=>{
    const button=element("button",headers[i]);
    button.type="button";
    cell.replaceChildren(button);
    if(i===column)cell.setAttribute("aria-sort","descending");
    button.addEventListener("click",()=>{
      ascending=column===i?!ascending:i<headers.length-3;
      column=i;
      for(const heading of table.header.cells)heading.removeAttribute("aria-sort");
      cell.setAttribute("aria-sort",ascending?"ascending":"descending");
      refresh();
    });
  });
  filter.addEventListener("input",refresh);
  refresh();
  return [filter,table.wrapper];
}

async function loadBandwidth(section, {summary=false}={}) {
  section.classList.add("traffic-dashboard");
  section.replaceChildren();
  const toolbar=element("div");
  toolbar.className="traffic-toolbar";
  const tabs=element("div");
  tabs.className="traffic-choices";
  tabs.setAttribute("aria-label","Verkeersweergave");
  const periods=element("div");
  periods.className="traffic-choices";
  periods.setAttribute("aria-label","Periode");
  const dateLabel=element("label","Datum ");
  const date=element("input");
  date.type="date";
  date.required=true;
  date.min="0002-01-01";
  date.max="9998-12-31";
  date.value=trafficDate();
  dateLabel.append(date);
  const todayButton=element("button","Vandaag");
  const liveButton=element("button","Live");
  liveButton.type="button";
  liveButton.addEventListener("click",()=>{
    if(!breakdowns.has(kind)&&kind!=="wan")kind="host";
    source="";period="day";date.value=trafficDate();loadReport();
  });
  toolbar.append(periods,dateLabel,todayButton,liveButton);
  const output=element("div");
  output.className="traffic-content";
  const state=element("p");
  state.setAttribute("role","status");
  state.className="traffic-source";
  section.append(tabs,toolbar,state,output);

  let period="day", kind="host", source="", generation=0, compareSource="host", destinationPage=1;
  const breakdowns=new Set(["app","peer","device"]);
  function options(target,list,choose,selected){
    for(const [key,label] of list){
      const button=element("button",label);
      button.type="button";
      button.dataset.key=key;
      button.setAttribute("aria-pressed",String(key===selected));
      button.addEventListener("click",()=>choose(key));
      target.append(button);
    }
  }
  options(periods,trafficPeriods,key=>{period=key;loadReport();},period);
  options(tabs,trafficViews,key=>{kind=key;source="";
    loadReport();},kind);
  date.addEventListener("change",()=>loadReport());
  todayButton.addEventListener("click",()=>{date.value=trafficDate();loadReport();});

  function panel(title){
    const node=element("div");
    node.className="traffic-panel";
    node.append(element("h2",title));
    output.append(node);
    return node;
  }
  function pair(row) {return Number.isFinite(row.rx)&&Number.isFinite(row.tx)?row.rx+row.tx:null;}
  function reportButton(label, action){
    const button=element("button",label);
    button.type="button";
    button.addEventListener("click",action);
    return button;
  }
  function ipSummary(info){
    return [info?.asn,info?.as_name,info?.as_domain].filter(value=>typeof value==="string"&&value.trim()).join(" · ");
  }
  function ipCell(row){
    const summary=ipSummary(row.ipinfo);
    if(summary)return summary;
    if(typeof row.lookup_ip!=="string"||! /^[0-9a-f:.]{2,45}$/i.test(row.lookup_ip))return "—";
    const cell=element("span");
    const result=element("span");
    const button=reportButton("IP-info opvragen",async()=>{
      button.disabled=true;
      result.textContent=" Netwerk opzoeken…";
      try{
        const endpoint="api/ipinfo"+"?"+new URLSearchParams({ip:row.lookup_ip});
        const response=await fetch(endpoint,
          {cache:"no-store",credentials:"same-origin",redirect:"error",signal:AbortSignal.timeout(6000)});
        const info=await response.json();
        if(!response.ok||info.error)throw Error(info.error||"IPinfo ophalen mislukt.");
        row.ipinfo=info;
        if(!ipSummary(info))throw Error("Geen netwerkgegevens gevonden.");
        cell.replaceChildren(ipSummary(info));
      }catch(error){
        result.textContent=" "+(error.message||"IP-info niet beschikbaar");
        button.disabled=false;
      }
    });
    button.setAttribute("aria-label","IP-info opvragen voor "+row.lookup_ip);
    cell.append(button,result);
    return cell;
  }
  function ipSettings(){
    const settings=element("details");
    settings.append(element("summary","IP-info instellingen"));
    const token=element("input");
    token.type="password";token.autocomplete="off";token.maxLength=256;
    token.setAttribute("aria-label","IPinfo-token");
    const message=element("span");
    const save=reportButton("Token opslaan",async()=>{
      save.disabled=true;
      try{
        const response=await fetch("api/ipinfo/settings",{method:"POST",
          headers:{"Content-Type":"application/json","X-CC-IPInfo":"save"},
          body:JSON.stringify({token:token.value}),credentials:"same-origin",redirect:"error"});
        if(!response.ok)throw Error();
        token.value="";message.textContent="Token opgeslagen.";
      }catch{message.textContent="Token kon niet worden opgeslagen.";}
      finally{save.disabled=false;}
    });
    settings.append(token,save,message);
    return settings;
  }
  function drillDown(row){
    source=row.source;
    loadReport();
  }
  function render(report){
    output.replaceChildren();
    const sourceLabel=report.unverified?"Oude appmeting · niet geverifieerd":report.combined?
      ({host:"Server",app:"Apps",peer:"IP-adressen",device:"Apparaten",compare:"Meetpunten vergelijken",wan:"OpenWrt WAN"}[kind]+" · historie en nieuwe metingen"):
      report.native_wan?"OpenWrt WAN · gemeten door Control Center":
      report.native_app?(report.collector?.status==="docker"?"Live apps · gemeten via Docker":"Apps · Docker-meting niet beschikbaar"):
      report.native_peer?"Live IP-adressen · gemeten op de server":
      report.native_device?"Live apparaten · gemeten via OpenWrt":
      "Gecombineerde historie";
    state.textContent=sourceLabel+" · "+report.start+
      (report.end===report.start?"":" t/m "+report.end)+(report.first?" · historie vanaf "+report.first.slice(0,10):"");
    if(kind==="app"&&report.collector&&report.collector.status!=="docker")
      state.textContent+=" · Docker-meting niet beschikbaar ("+(report.collector.reason||report.collector.status)+"); appcijfers zijn onvolledig.";
    if(kind==="app"&&report.collector?.shared)
      state.textContent+=" · "+report.collector.shared+" apps delen een netwerk; geen afzonderlijke meting.";
    if(kind==="app"&&report.server_context&&!source){
      const context=panel("Serververkeer in dezelfde periode");
      context.append(element("p","Download "+trafficBytes(report.server_context.rx)+" · Upload "+trafficBytes(report.server_context.tx)+
        (report.server_context.estimated_hours?" · inclusief geschatte serveruren":"")));
      context.append(element("p","Dit verkeer omvat ook back-ups en gedeelde netwerkprocessen. Zonder afzonderlijke meting kunnen bytes niet aan een app worden toegewezen."));
    }
    if(report.native_wan&&report.collector_active===false)
      state.textContent+=" · opgeslagen metingen, router momenteel niet beschikbaar";
    if(report.estimated_host_hours)
      state.textContent+=" · "+report.estimated_host_hours+" ontbrekende serveruren aangevuld met gemeten IP-verkeer (schatting, niet dubbel geteld)";
    const coverage=kind==="compare"?report.date_coverage_by_source?.[compareSource]:report.date_coverage;
    if(coverage?.status==="unavailable"){
      state.textContent+=" · Datumdekking niet beschikbaar.";
    }else if(coverage&&Number.isInteger(coverage.elapsed_days)&&Array.isArray(coverage.missing_dates)){
      if(coverage.elapsed_days>0){
        const missing=coverage.missing_dates;
        state.textContent+=" · Metingen op "+coverage.observed_days+" van "+coverage.elapsed_days+" verstreken kalenderdagen.";
        if(missing.length){
          const details=element("details");
          details.append(element("summary",missing.length+" "+(missing.length===1?"dag":"dagen")+" zonder opgeslagen meting"),
            element("p","Geen opgeslagen meting betekent onbekend verkeer, niet nul. Een dag met een meting is niet noodzakelijk volledig."),
            element("p",missing.join(", ")));
          output.append(details);
        }
      }
    }
    if(kind==="app"&&report.app_history_sources?.previous_app){
      state.textContent+=" · Inclusief eerdere appmetingen (onbevestigd), zonder dubbele uren per app";
    }
    if(report.import_error){
      const warning=panel("Historie onvolledig");
      warning.append(element("p","De geïmporteerde verkeershistorie kon niet worden gelezen. Beschikbare andere metingen worden getoond; de oorspronkelijke import is niet gewijzigd."));
    }
    const available=report.buckets.length||report.rows.length||report.destinations.length||report.router_buckets?.length||report.modem_buckets?.length;
    if(!available){
      state.textContent=kind==="app"?
        "Geen appmetingen voor deze selectie. Docker-status: "+(report.collector?.status||"onbekend")+". Controleer de opgeslagen historie.":
        report.native_wan?"Geen OpenWrt-verkeer opgeslagen voor deze datum. Er zijn twee geldige metingen nodig.":
        report.native_peer&&report.collector_active===false?"IP-meting niet beschikbaar.":
        report.native_device&&report.collector_active===false?"OpenWrt-apparaatmeting niet beschikbaar.":
        report.native_app||report.native_device||report.native_peer?"Geen metingen voor deze periode." :
        breakdowns.has(kind)?"Geen opgeslagen metingen voor deze weergave en periode.":
        "Geen verkeersmetingen voor deze selectie.";
      const last=report.last?.slice(0,10);
      if(/^\d{4}-\d{2}-\d{2}$/.test(last||"")&&last!==date.value)
        output.append(reportButton("Laatste meting ("+last+")",()=>{date.value=last;loadReport();}));
      return;
    }
    if(kind==="app"&&source){
      const selected=report.rows.find(row=>row.source===source);
      const detail=panel(selected?.label||source);
      detail.append(reportButton("Terug naar alle apps",()=>{source="";loadReport();}));
    }
    let rows=report.buckets;
    if(kind==="compare"){
      const compare=panel("Meetpunten vergelijken");
      const series=[["host","Server",rows],["openwrt","OpenWrt WAN",report.router_buckets||[]],["modem","Modem",report.modem_buckets||[]]];
      const table=makeTable(["Meetpunt","Download","Upload","Totaal"]);
      const chooser=element("select");
      chooser.setAttribute("aria-label","Meetpunt in grafiek");
      for(const [key,label,data] of series){
        const option=element("option",label);option.value=key;chooser.append(option);
        const rx=data.length?data.reduce((sum,row)=>sum+row.rx,0):null;
        const tx=data.length?data.reduce((sum,row)=>sum+row.tx,0):null;
        addRow(table.rows,[label,trafficBytes(rx),trafficBytes(tx),trafficBytes(pair({rx,tx}))]);
      }
      chooser.value=compareSource;
      chooser.addEventListener("change",()=>{compareSource=chooser.value;render(report);output.querySelector("select")?.focus();});
      compare.append(chooser,table.wrapper);
      rows=series.find(([key])=>key===compareSource)[2];
    }
    if(kind!=="compare"&&report.rows.length){
      const selector=element("select");
      selector.setAttribute("aria-label","Meetpunt");
      const all=element("option","Alle meetpunten");
      all.value="";selector.append(all);
      if(source&&!report.rows.some(row=>row.source===source)){
        const current=element("option",source);current.value=source;selector.append(current);
      }
      for(const row of report.rows.slice(0,100)){
        const option=element("option",row.label||row.source);option.value=row.source;selector.append(option);
      }
      selector.value=source;
      selector.addEventListener("change",()=>{source=selector.value;loadReport();});
      output.append(selector);
    }
    if(rows.length){
      const rx=rows.reduce((sum,row)=>sum+row.rx,0),tx=rows.reduce((sum,row)=>sum+row.tx,0);
      const cards=element("div");
      cards.className="traffic-metrics";
      const previous=report.previous;
      for(const [label,value,before,style] of [["Totaal",rx+tx,previous?.rx+previous?.tx,"total"],
        ["Download",rx,previous?.rx,"rx"],["Upload",tx,previous?.tx,"tx"]]){
        const card=element("div");
        card.className="traffic-metric "+style;
        card.append(element("h2",label),element("strong",trafficBytes(value)));
        if(kind!=="compare"&&previous?.comparable&&before>0){
          const delta=100*(value-before)/before;
          card.append(element("small",(delta>=0?"+":"")+trafficNumber.format(delta)+"% t.o.v. vorige periode"+(previous.partial?" tot hetzelfde moment":"")));
        }
        if(style==="total"&&value>0){
          const split=element("meter");
          split.min=0;split.max=value;split.value=rx;
          split.setAttribute("aria-label","Aandeel download");
          card.append(split,element("small",trafficNumber.format(100*rx/value)+"% download · "+trafficNumber.format(100*tx/value)+"% upload"));
        }
        cards.append(card);
      }
      output.append(cards);
      const plot=panel("Verkeer over tijd");
      const legend=element("div");
      legend.className="traffic-legend";
      const graph=trafficChart(rows,period,report.start,report.end);
      for(const [label,key] of [["Download","rx"],["Upload","tx"]]){
        const toggle=reportButton(label,()=>{
          const shown=toggle.getAttribute("aria-pressed")!=="true";
          toggle.setAttribute("aria-pressed",String(shown));
          graph.classList.toggle("hide-"+key,!shown);
        });
        toggle.className=key;
        toggle.setAttribute("aria-pressed","true");
        legend.append(toggle);
      }
      const exportButton=element("button","Exporteren als CSV");
      exportButton.addEventListener("click",()=>{
        const csv=["tijdvak,download_bytes,upload_bytes",...rows.filter(row=>/^\d{4}-\d{2}(?:-\d{2}(?:T\d{2})?)?$/.test(row.bucket)).map(row=>[row.bucket,Number.isFinite(row.rx)?row.rx:"",Number.isFinite(row.tx)?row.tx:""].join(","))].join("\r\n");
        const url=URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"}));
        const link=element("a");
        link.href=url;link.download="control-center-verkeer-"+period+"-"+date.value+".csv";
        link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
      });
      plot.append(legend,graph,exportButton);
    }
    if((!summary&&kind==="host")||(kind==="app"&&source)){
      const destination=panel(kind==="app"?"App-bestemmingen":"Grootste bronnen en bestemmingen");
      destination.append(ipSettings());
      if(report.destinations.length){
        destination.append(element("p","Geobserveerd IP-verkeer. Bij download staat het bron-IP, bij upload het doel-IP."));
        destination.append(...trafficTable(["Domein / apparaat","IP-adres","IP-info","Type adres","Protocol","Poort","Download","Upload","Totaal"],
          report.destinations,row=>[row.domain||row.router_host?.name,row.ip,ipSummary(row.ipinfo),row.scope,row.protocol,
            row.port>=0?row.port:null,row.rx,row.tx,pair(row)],"Bestemmingen",(row,i)=>i===2?ipCell(row):undefined));
      }else destination.append(element("p",report.destinations_status==="reported"?
        "Geen bestemmingen gemeten in deze periode.":"Bestemmingen zijn niet beschikbaar in deze import."));
      if(destinationPage>1||report.destinations_limited){
        const controls=element("div");
        controls.className="traffic-choices";
        const previous=reportButton("Vorige bestemmingen",()=>loadReport(destinationPage-1));
        const next=reportButton("Meer bestemmingen",()=>loadReport(destinationPage+1));
        previous.disabled=destinationPage===1;
        next.disabled=!report.destinations_limited;
        controls.append(previous,element("span","Pagina "+destinationPage),next);
        destination.append(controls);
      }
    }
    if(kind!=="compare"&&report.rows.length){
      if(kind==="peer"){
        const peers=panel("Verkeer per IP-adres");
        peers.append(ipSettings());
        peers.append(...trafficTable(["IP-adres","Naam","IP-info","Download","Upload","Totaal"],report.rows,
          row=>[row.source,row.dns_name||row.router_host?.name||row.label,ipSummary(row.ipinfo),row.rx,row.tx,pair(row)],
          "IP-adressen",(row,i)=>i===2?ipCell(row):undefined));
      }else if(!source&&(kind==="app"||kind==="device"||report.rows.length>1)){
        const isApp=kind==="app";
        panel(isApp?"Verkeer per app":kind==="device"?"Verkeer per apparaat":"Verkeer per meetpunt").append(...trafficTable([isApp?"App":"Meetpunt","Download","Upload","Totaal"],report.rows,
          row=>[row.label||row.source,row.rx,row.tx,pair(row)],isApp?"Apps":"Meetpunten",
          (row,i)=>i===0?reportButton(row.label||row.source,()=>drillDown(row)):undefined));
      }
    }
  }
  let refreshTimer, lastRender;
  function refreshTraffic(){
    if(section.contains(document.activeElement)&&document.activeElement?.type==="password"){
      refreshTimer=window.setTimeout(refreshTraffic,60000);return;
    }
    if(section.isConnected&&date.value===trafficDate()&&
      (kind==="wan"||kind==="compare"||breakdowns.has(kind)||kind==="host"))loadReport(1,true);
  }
  async function loadReport(page=1, refresh=false){
    window.clearTimeout(refreshTimer);
    try{
      await fetchReport(page,refresh);
    }finally{
      if(section.isConnected&&date.value===trafficDate()&&
        (kind==="wan"||kind==="compare"||breakdowns.has(kind)||kind==="host")){
        window.clearTimeout(refreshTimer);
        refreshTimer=window.setTimeout(refreshTraffic,60000);
      }
    }
  }
  async function fetchReport(page,refresh){
    destinationPage=typeof page==="number"?page:1;
    const current=++generation;
    for(const group of [tabs,periods])for(const button of group.children)
      button.setAttribute("aria-pressed",String(button.dataset.key===(group===tabs?kind:period)));
    if(!date.value||!date.checkValidity()){state.textContent="Kies een geldige datum.";output.replaceChildren();return;}
    if(!refresh){
      lastRender=null;
      state.textContent="Verkeersmetingen laden…";
      output.replaceChildren();
    }
    const params=new URLSearchParams({date:date.value,period,kind,source});
    const valid=data=>data&&Array.isArray(data.buckets)&&typeof data.start==="string"&&typeof data.end==="string";
    const normalize=data=>({...data,rows:Array.isArray(data.rows)?data.rows:[],
      destinations:Array.isArray(data.destinations)?data.destinations:[]});
    function renderLatest(report){
      const fingerprint=JSON.stringify(report);
      if(refresh&&fingerprint===lastRender)return;
      lastRender=fingerprint;
      render(report);
    }
    const combined=await getJSON("api/bandwidth/report?"+new URLSearchParams({
      ...Object.fromEntries(params),mode:"auto",page:destinationPage,
    }),AbortSignal.timeout(10000)).catch(()=>null);
    if(!section.isConnected||current!==generation)return;
    if(valid(combined)){
      renderLatest(normalize(combined));
      return;
    }
    state.textContent="Verkeersbron momenteel niet bereikbaar.";

  }
  loadReport();
}

async function loadBackups(section) {
  try {
    const snapshot = await getJSON("api/backups");
    if (snapshot.checked_at) {
      section.append(element("p", "Checked " + new Date(snapshot.checked_at).toLocaleString()));
    }
    if (snapshot.status === "unavailable") {
      section.append(element("p", "Supervisor backup data is unavailable."));
      return;
    }
    if (!snapshot.backups.length) {
      section.append(element("p", snapshot.status === "reported" ? "No backups reported." : "No usable backup records."));
      return;
    }

    const backups=snapshot.backups.slice().sort((a,b)=>Date.parse(b.date)-Date.parse(a.date));
    const formatSize=value=>Number.isFinite(value)?trafficNumber.format(value)+" MB":"Unavailable";
    moduleMetrics(section,[["Reported backups",backups.length],["Newest backup",new Date(backups[0].date).toLocaleDateString()],
      ["Newest backup size",formatSize(backups[0].size_mb)]]);
    const filter=element("select");
    filter.setAttribute("aria-label","Filter backup type");
    for(const [value,label] of [["","All backup types"],...Array.from(new Set(backups.map(row=>row.type)),type=>[type,type==="partial"?"Gedeeltelijke back-up":type])]){
      const option=element("option",label);option.value=value;filter.append(option);
    }
    const output=element("div");
    function render(){
      const selected=backups.filter(row=>!filter.value||row.type===filter.value);
      const table=makeTable(["Backup time","Type","Whole backup size"]);
      for(const row of selected)addRow(table.rows,[new Date(row.date).toLocaleString(),row.type==="partial"?"Gedeeltelijke back-up":row.type,formatSize(row.size_mb)]);
      output.replaceChildren(measurementChart("Backup size history",selected.slice().reverse()
        .map(row=>({label:row.date.slice(0,10),size:row.size_mb})),[{key:"size",label:"Whole backup"}],formatSize,"line",true),table.wrapper);
    }
    filter.addEventListener("change",render);
    section.append(filter,output);
    render();
  } catch {
    section.append(element("p", "Backup inventory is unavailable."));
  }
}

async function loadSmart(section) {
  const panel = element("div");
  panel.className = "smart-diagnostics";
  const refresh = element("button", "Check collector status");
  refresh.type = "button";
  const result = element("div");
  result.setAttribute("aria-live", "polite");
  panel.append(element("h3", "SMART diagnostics"), refresh, result);
  section.append(panel);

  const reasons = {
    disabled: "No SMART measurements have arrived. Install and start Control Center SMART Worker from the Home Assistant app store.",
    worker_missing: "Waiting for a collector snapshot.",
    binary_missing: "The collector could not find smartctl.",
    no_devices: "The collector found no supported disk devices.",
    permission_denied: "Hardware or snapshot access denied. Check the isolated SMART worker permissions.",
    timeout: "The collector timed out while reading a disk.",
    unsupported: "The disk or controller did not return supported SMART measurements.",
    invalid_output: "The collector returned incomplete or invalid data.",
    command_failed: "The SMART command failed.",
    stale: "The collector snapshot is older than 15 minutes or has an invalid time.",
    reported: "SMART measurements received.",
  };

  function showFlag(value) {
    return value == null ? "Unknown" : value ? "Yes" : "No";
  }

  async function check() {
    refresh.disabled = true;
    try {
      const data = await getJSON("api/storage/smart");
      const message = element("p", reasons[data.reason] || "SMART status is unavailable.");
      const deviceCount = data.device_count === null ? "Unknown" : data.device_count;
      const state = element("p", "Enabled: " + showFlag(data.enabled) + " · Collector reporting: " + showFlag(data.worker_alive)
        + " · smartctl available: " + showFlag(data.binary_available) + " · Disks found: " + deviceCount);
      result.replaceChildren(message, state);
      if (data.worker_alive === true) {
        result.append(element("p", "SMART worker CAP_SYS_RAWIO: " + showFlag(data.sys_rawio)));
      }
      if (data.sampled_at !== null) {
        result.append(element("p", "Last snapshot " + new Date(data.sampled_at * 1000).toLocaleString()));
      }
      if (data.failed_devices > 0) {
        result.append(element("p", "Disk reads without metrics: " + data.failed_devices));
      }
      const inventory = Array.isArray(data.inventory) ? data.inventory : [];
      if (inventory.length) {
        result.append(element("h4", "Detected disk hardware"));
        const hardware = makeTable(["Disk", "Vendor / model", "Firmware", "Protocol", "Media",
          "SMART supported", "SMART enabled", "Read result", "Read method"]);
        const readStatus = {
          reported: "Measurements received", unsupported: "No supported measurements returned",
          permission_denied: "Hardware access denied", timeout: "Timed out", command_failed: "Command failed",
          invalid_output: "Invalid output", binary_missing: "smartctl unavailable",
        };
        for (const disk of inventory) {
          const name = [disk.vendor, disk.model].filter(Boolean).join(" / ") || "Unknown";
          const method = [disk.read_method, disk.exit_status == null ? null : "exit " + disk.exit_status].filter(Boolean).join(" · ");
          const status = (disk.read_status === "command_failed" && disk.exit_status === 2
            ? "Device open/IDENTIFY failed (or low-power mode)"
            : readStatus[disk.read_status] || "Unknown")
            + (disk.partial_read === true ? " · Partial read" : "");
          addRow(hardware.rows, [disk.device, name, disk.firmware || "Unknown", disk.protocol?.toUpperCase() || "Unknown",
            disk.rotational == null ? "Unknown" : disk.rotational ? "Rotational" : "Non-rotational",
            showFlag(disk.smart_supported), showFlag(disk.smart_enabled), status,
            method || "Unavailable"]);
        }
        result.append(hardware.wrapper);
      }
      if (!data.devices.length) return;
      result.append(element("h4", "SMART health measurements"));
      const table = makeTable(["Disk", "SMART", "Temperature", "Power-on hours", "Wear", "Media errors",
        "Reallocated sectors", "Pending sectors", "Uncorrectable sectors"]);
      function reading(value, suffix = "") {
        return value === null ? "Unavailable" : String(value) + suffix;
      }
      for (const disk of data.devices) {
        addRow(table.rows, [disk.device, disk.passed === null ? "Unknown" : disk.passed ? "Passed" : "Failed",
          reading(disk.temperature_c, " °C"), reading(disk.power_on_hours), reading(disk.wear_percent, "%"),
          reading(disk.media_errors), reading(disk.reallocated_sectors), reading(disk.pending_sectors),
          reading(disk.uncorrectable_sectors)]);
      }
      result.append(measurementChart("Disk temperatures",data.devices.map(r=>({...r,label:r.device})),[{key:"temperature_c",label:"Temperature"}],v=>v.toFixed(1)+" °C"),table.wrapper);
    } catch {
      result.textContent = "SMART diagnostics are unavailable.";
    } finally {
      refresh.disabled = false;
    }
  }

  refresh.addEventListener("click", check);
  check();
}

function formatPercent(value) {
  return value === null ? "Unavailable" : new Intl.NumberFormat(undefined, {
    style: "percent", maximumFractionDigits: 2,
  }).format(value / 100);
}

async function loadImport(target) {
  try {
    const generation = routeGeneration;
    const imported = await getJSON("api/imported-history");
    if(generation !== routeGeneration)return;
    if (imported.status === "not_configured") return;
    const section = target.querySelector("#module-performance");
    if (!section) return;
    section.classList.add("imported-history");
    section.append(element("h3", "Imported history"));
    if (imported.status !== "reported" || !imported.performance.length) {
      section.append(element("p", "Imported performance history is unavailable."));
      return;
    }
    const rows = imported.performance.slice().sort((a,b)=>a.sampled_at-b.sampled_at);
    const table = makeTable(["Measured at", "CPU", "RAM", "Swap"]);
    for (const row of rows.slice().reverse()) {
      addRow(table.rows, [new Date(row.sampled_at*1000).toLocaleString(), ...[row.cpu,row.ram,row.swap].map(formatPercent)]);
    }
    section.append(measurementChart("Imported performance history",rows.map(r=>({...r,label:new Date(r.sampled_at*1000).toLocaleString()})),[{key:"cpu",label:"CPU"},{key:"ram",label:"RAM"},{key:"swap",label:"Swap"}],v=>v.toFixed(0)+"%","line"),table.wrapper);
  } catch {
    // The live module overview remains usable if the optional import is unavailable.
  }
}

function performanceChart(samples) {
  const chart=element("canvas");
  chart.width=720;chart.height=190;
  chart.setAttribute("role","img");
  chart.setAttribute("aria-label","CPU, RAM and swap utilization over the last hour; missing values are gaps");
  const ctx=chart.getContext("2d");
  if(!ctx)return chart;
  const left=38,right=700,top=18,bottom=160;
  ctx.strokeStyle="#8194a8";
  ctx.strokeRect(left,top,right-left,bottom-top);
  ctx.fillStyle="#405669";
  ctx.fillText("100%",2,top+4);ctx.fillText("0%",8,bottom);
  const end=Date.parse(samples.at(-1)?.checked_at);
  if(!Number.isFinite(end))return chart;
  for(const [key,color] of [["cpu","#125b95"],["ram","#21844a"],["swap","#aa6422"]]){
    ctx.strokeStyle=color;ctx.fillStyle=color;ctx.beginPath();
    const points=[];
    let previous=null;
    for(const row of samples){
      const time=Date.parse(row.checked_at),value=row[key];
      if(!Number.isFinite(time)||!Number.isFinite(value)||value<0||value>100||time<end-3600000||time>end){previous=null;continue;}
      const x=right-(end-time)/3600000*(right-left),y=bottom-value/100*(bottom-top);
      if(previous!==null&&time-previous<=15000&&time>=previous)ctx.lineTo(x,y);else ctx.moveTo(x,y);
      points.push([x,y]);
      previous=time;
    }
    ctx.stroke();
    if(points.length<12)for(const [x,y] of points){
      ctx.beginPath();ctx.arc(x,y,2,0,2*Math.PI);ctx.fill();
    }
  }
  ctx.fillText("60 min ago",left,180);ctx.fillText("Now",right-25,180);
  return chart;
}

function loadPerformance(section) {
  const currentPanel=networkPanel(section,"Actuele prestaties");
  const historyPanel=networkPanel(section,"Live historie · afgelopen uur");
  const currentOutput=element("div");
  const historyOutput=element("div");
  currentPanel.append(currentOutput);
  historyPanel.append(historyOutput);
  currentOutput.textContent="Actuele metingen laden…";
  historyOutput.textContent="Historie laden…";
  async function refresh(){
    const deadline=AbortSignal.timeout(4500);
    const [current,history]=await Promise.all([
      getJSON("api/performance",deadline).catch(()=>null),getJSON("api/performance/history",deadline).catch(()=>null),
    ]);
    if(!section.isConnected)return;
    currentOutput.replaceChildren();
    historyOutput.replaceChildren();
    if(!current||current.status==="unavailable"){
      currentOutput.append(element("p",current&&!current.checked_at?"Wachten op de eerste lokale meting…":"Actuele prestatiemetingen zijn niet beschikbaar."));
    }else{
      const used=value=>Number.isFinite(value)?formatBytes(value):"—";
      const percent=value=>Number.isFinite(value)?formatPercent(value):"—";
      moduleMetrics(currentOutput,[["CPU-belasting",percent(current.cpu)],["RAM-gebruik",percent(current.ram?.percent)],
        ["Swapgebruik",current.swap?.total_bytes===0?"Geen swap":percent(current.swap?.percent)]]);
      if(Number.isFinite(Date.parse(current.checked_at)))
        currentOutput.append(element("p","Gemeten op "+new Date(current.checked_at).toLocaleString()));
      const table=makeTable(["Middel","Gebruikt","Totaal","Benutting"]);
      addRow(table.rows,["CPU","—","—",percent(current.cpu)]);
      for(const [label,key] of [["RAM","ram"],["Swap","swap"]]){
        const row=current[key];
        addRow(table.rows,[label,used(row?.used_bytes),used(row?.total_bytes),percent(row?.percent)]);
      }
      currentOutput.append(table.wrapper);
    }
    if(history?.samples?.some(row=>[row.cpu,row.ram,row.swap].some(Number.isFinite))){
      historyOutput.append(element("p",(history.status==="unavailable"?"Tijdelijke metingen uit deze sessie. ":"")+
        "Blauw: CPU · Groen: RAM · Oranje: swap"),performanceChart(history.samples));
    }else{
      historyOutput.append(element("p",history?"Nog geen bruikbare live metingen opgeslagen.":"Live historie is niet beschikbaar."));
    }
    window.setTimeout(()=>{if(section.isConnected)refresh();},5000);
  }
  refresh();
}

function friendlyApp(slug) {
  return slug.replace(/^[a-f0-9]{8}_/i,"");
}

function vulnerabilitySearch(section, appName) {
  const panel=element("div");
  panel.className="security-search";
  panel.append(element("h2","Kwetsbaarheden zoeken"),
    element("p","Trivy vergelijkt geïnstalleerde pakketten met bekende kwetsbaarheden. Bestand en regel worden getoond wanneer het scannerbewijs die locatie bevat."));
  const form=element("form");
  form.className="security-filters";
  const input=element("input");
  input.type="search";
  input.maxLength=160;
  input.placeholder="Bijv. CVE-2026-1234 openssl";
  function labeled(label,control){
    const wrapper=element("label",label);
    control.setAttribute("aria-label",label);
    wrapper.append(control);
    return wrapper;
  }
  function options(select, choices){
    select.replaceChildren(...choices.map(([value,label])=>{
      const option=element("option",label);option.value=value;return option;
    }));
  }
  const severity=element("select"), fix=element("select"), sort=element("select");
  const severities={critical:"Kritiek",high:"Hoog",medium:"Middel",low:"Laag",unknown:"Onbekend"};
  options(severity,[["","Alle niveaus"],...Object.entries(severities)]);
  options(fix,[["","Alle bevindingen"],["available","Fix beschikbaar"],["missing","Geen fix gemeld"]]);
  options(sort,[["severity","Ernst"],["advisory","Advies-ID"],["app","App"],["package","Pakket"]]);
  const appPicker=element("details");
  appPicker.className="security-app-picker";
  const appSummary=element("summary","Alle apps");
  const appChoices=element("div");
  appChoices.className="security-app-choices";
  appChoices.setAttribute("role","group");
  appChoices.setAttribute("aria-label","Apps selecteren");
  const allApps=element("button","Alle apps");
  const noApps=element("button","Selectie wissen");
  allApps.type=noApps.type="button";
  const appActions=element("div");
  appActions.className="security-app-actions";
  appActions.append(allApps,noApps);
  appPicker.append(appSummary,appActions,appChoices);
  let selectedApps=null;
  const appInputs=new Map();
  const reset=element("button","Filters wissen");
  const download=element("button","Exporteren als CSV");
  reset.type="reset";
  download.type="button";
  download.disabled=true;
  const downloadStatus=element("p");
  downloadStatus.setAttribute("role","status");
  downloadStatus.hidden=true;
  form.append(labeled("CVE, app of pakket",input),labeled("Ernst",severity),appPicker,
    labeled("Fix",fix),labeled("Sortering",sort),reset,download);

  const status=element("p");
  status.setAttribute("role","status");
  const result=element("div");
  const pager=element("div");
  pager.className="security-page";
  const previous=element("button","Vorige"), next=element("button","Volgende"), pageLabel=element("span");
  previous.type=next.type="button";
  pager.append(previous,pageLabel,next);
  pager.hidden=true;
  const coverage=element("details");
  coverage.className="security-coverage";
  const coverageLabel=element("summary","Scandekking");
  const coverageBody=element("div");
  coverage.append(coverageLabel,coverageBody);
  panel.append(form,status,downloadStatus,result,pager,coverage);
  section.append(panel);

  let timer, pending, sequence=0, page=1, exportParams=null, downloading=false;
  function refreshAppChecks(){
    for(const [slug,checkbox] of appInputs)checkbox.checked=selectedApps===null||selectedApps.has(slug);
    appSummary.textContent=selectedApps===null?"Alle apps":selectedApps.size+" apps geselecteerd";
  }
  function showAppChoices(coverage){
    const slugs=[...new Set(coverage.map(row=>row.slug))].sort();
    if(slugs.length!==appInputs.size||slugs.some(slug=>!appInputs.has(slug))){
      appInputs.clear();
      appChoices.replaceChildren();
      for(const slug of slugs){
        const checkbox=element("input");
        checkbox.type="checkbox";
        checkbox.addEventListener("change",()=>{
          const next=new Set(selectedApps===null?appInputs.keys():selectedApps);
          if(checkbox.checked)next.add(slug);
          else next.delete(slug);
          chooseApps(next);
        });
        appInputs.set(slug,checkbox);
        appChoices.append(labeled(appName(slug),checkbox));
      }
    }
    refreshAppChecks();
  }
  function chooseApps(selection){
    selectedApps=selection;
    refreshAppChecks();
    search(1);
  }
  function updateDownload(){
    download.disabled=downloading||exportParams===null;
  }
  function showCoverage(data){
    const verified=data.coverage.filter(row=>row.identity==="matched"&&row.counts).length;
    coverageLabel.textContent="Scandekking · "+verified+" van "+data.coverage.length+" apps met gekoppelde scan";
    const nodes=[];
    if(data.sampled_at){
      const timestamp=new Date(data.sampled_at*1000);
      nodes.push(element("p","Laatste scannersnapshot: "+timestamp.toLocaleString("nl-NL")));
    }
    const table=makeTable(["App","Bewijs","Pakketten","Bevindingen","Details"]);
    const identityLabels={identity_unavailable:"Draaiende image-ID onbekend",identity_mismatch:"Andere image gescand. Start een nieuwe scan.",unscanned:"Nog geen scan",not_running:"App staat stil"};
    for(const row of data.coverage){
      const label=identityLabels[row.identity]||(row.counts?"Scan gekoppeld":"Geen bruikbaar scanbewijs");
      const total=row.counts?Object.values(row.counts).reduce((sum,value)=>sum+value,0):null;
      const evidence=element("span",label);
      if(row.identity==="identity_mismatch"&&row.scanned_digest&&row.running_digest){
        evidence.title="Gescand "+row.scanned_digest+" · Draait "+row.running_digest;
      }
      addRow(table.rows,[appName(row.slug),evidence,String(row.packages??"Onbekend"),total===null?"—":String(total),row.details_available?"Beschikbaar":"Niet beschikbaar"]);
    }
    if(data.coverage.length)nodes.push(table.wrapper);
    else nodes.push(element("p","Geen apps met beschikbare scangegevens."));
    coverageBody.replaceChildren(...nodes);
  }
  function showResults(data){
    showAppChoices(data.coverage);
    showCoverage(data);
    const pages=Math.max(1,Math.ceil(data.total/data.page_size));
    pager.hidden=pages<=1;
    previous.disabled=page<=1;
    next.disabled=page>=pages;
    pageLabel.textContent="Pagina "+page+" van "+pages;
    result.replaceChildren();

    const available=data.apps_with_details.length;
    const hasSelectedDetails=selectedApps===null||data.apps_with_details.some(slug=>selectedApps.has(slug));
    const sourceMessages={
      not_configured:"Sluit de CVE-worker aan om de resultaten te doorzoeken.",
      stale:"De CVE-snapshot is verlopen. Wacht op een nieuwe scan.",
      unavailable:"Er zijn geen actuele scangegevens beschikbaar.",
    };
    if(sourceMessages[data.status]){
      status.textContent=sourceMessages[data.status];
      return;
    }
    if(!available||!hasSelectedDetails){
      status.textContent="Geen doorzoekbare details voor deze selectie. Bekijk de scandekking.";
      return;
    }
    const coverageNote=data.coverage.some(row=>!row.details_available)?" · Details voor "+available+" van "+data.coverage.length+" apps.":"";
    status.textContent=(data.total===0?"Geen bevindingen voor deze filters.":data.total+" "+(data.total===1?"bevinding":"bevindingen"))+coverageNote;
    if(!data.findings.length)return;
    const table=makeTable(["Advies-ID en titel","Ernst","App","Scanbewijs","Pakket","Geïnstalleerd","Fixversie","Detectiebestand","Regel"]);
    table.wrapper.tabIndex=0;
    table.wrapper.setAttribute("aria-label","Gevonden kwetsbaarheden");
    for(const row of data.findings){
      const advisory=element("span");
      const advisoryUrl=/^CVE-[0-9]{4}-[0-9]{4,}$/i.test(row.id)?
        "https://nvd.nist.gov/vuln/detail/"+row.id.toUpperCase():
        /^GHSA-[a-z0-9]{4}-[a-z0-9]{4}-[a-z0-9]{4}$/i.test(row.id)?
          "https://github.com/advisories/"+row.id:"";
      if(advisoryUrl){
        const link=element("a",row.id);
        link.href=advisoryUrl;
        link.target="_blank";
        link.rel="noopener noreferrer";
        advisory.append(link);
      }else advisory.append(element("strong",row.id));
      if(row.title)advisory.append(element("small",row.title));
      advisory.className="security-advisory";
      const badge=element("span",severities[row.severity]||"Onbekend");
      badge.className="security-severity";
      badge.dataset.severity=row.severity;
      const appButton=element("button",appName(row.app));appButton.type="button";
      appButton.addEventListener("click",()=>{chooseApps(new Set([row.app]));appSummary.focus();});
      const proof=element("details");
      proof.className="finding-evidence";
      proof.append(element("summary","Bewijs bekijken"));
      const facts=element("dl");
      for(const [label,value] of [["Advies",row.id],["Aangetroffen pakket",row.package],
        ["Geïnstalleerde versie",row.installed],["Detectiebestand",row.file],["Detectieregel",row.line],
        ["Scandoel",row.target],["Pakket-ID",row.package_id],["PURL",row.purl],
        ["Adviesbron",row.source],["Imagelaag",row.layer],["Gescande image",row.scanned_digest]]){
        if(value)facts.append(element("dt",label),element("dd",value));
      }
      proof.append(facts);
      if(row.package_files?.length){
        const paths=element("ul");
        for(const file of row.package_files)paths.append(element("li",file));
        proof.append(element("p","Bestanden in het aangetroffen pakket"),paths);
      }
      const locationNote=row.line?
        "Dit is de detectielocatie van de afhankelijkheid. Raadpleeg het advies voor de kwetsbare code.":
        row.file?"Trivy herkende het pakket in dit bestand en gaf geen regelnummer.":
        "Trivy koppelde dit advies aan de aangetroffen pakketversie. Voor deze match is geen bestand of regel gerapporteerd.";
      proof.append(element("p",locationNote));
      addRow(table.rows,[advisory,badge,appButton,proof,row.package||"—",row.installed||"—",row.fixed||"Geen fix gemeld",row.file||"Pakketversie",row.line?String(row.line):"—"]);
    }
    result.append(table.wrapper);
  }
  async function search(targetPage){
    if(!panel.isConnected)return;
    clearTimeout(timer);
    pending?.abort();
    pending=new AbortController();
    const request=++sequence;
    page=targetPage;
    exportParams=null;
    updateDownload();
    downloadStatus.hidden=true;
    if(selectedApps?.size===0){
      status.textContent="Selecteer minstens één app om bevindingen te bekijken.";
      result.replaceChildren();
      pager.hidden=true;
      panel.removeAttribute("aria-busy");
      return;
    }
    status.textContent="Kwetsbaarheden laden…";
    panel.setAttribute("aria-busy","true");
    const filters=new URLSearchParams({q:input.value,severity:severity.value,fix:fix.value,sort:sort.value});
    if(selectedApps!==null){
      for(const slug of selectedApps)filters.append("app",slug);
    }
    const params=new URLSearchParams(filters);
    params.set("page",page);
    try{
      const response=await fetch("api/security/findings?"+params,{cache:"no-store",signal:pending.signal});
      if(!response.ok)throw Error();
      const data=await response.json();
      if(request===sequence&&panel.isConnected){
        showResults(data);
        if(data.total>0)exportParams=filters;
        updateDownload();
      }
    }catch(error){
      if(request===sequence&&panel.isConnected&&error.name!=="AbortError"){
        status.textContent="Kwetsbaarheden konden niet worden geladen.";
        result.replaceChildren();
        pager.hidden=true;
      }
    }finally{
      if(request===sequence)panel.removeAttribute("aria-busy");
    }
  }
  form.addEventListener("submit",event=>{event.preventDefault();search(1);});
  allApps.addEventListener("click",()=>chooseApps(null));
  noApps.addEventListener("click",()=>chooseApps(new Set()));
  form.addEventListener("reset",()=>setTimeout(()=>chooseApps(null),0));
  for(const control of [severity,fix,sort])control.addEventListener("change",()=>search(1));
  input.addEventListener("input",()=>{
    clearTimeout(timer);
    pending?.abort();
    ++sequence;
    exportParams=null;updateDownload();
    timer=setTimeout(()=>search(1),200);
  });
  download.addEventListener("click",async()=>{
    if(exportParams===null||downloading)return;
    const filters=exportParams;
    downloading=true;
    updateDownload();
    downloadStatus.hidden=false;
    downloadStatus.textContent="CSV voorbereiden…";
    try{
      const response=await fetch("api/security/findings.csv?"+filters,
        {cache:"no-store",signal:AbortSignal.timeout(60000)});
      if(!response.ok)throw Error();
      const url=URL.createObjectURL(await response.blob());
      const link=element("a");
      link.href=url;
      link.download="control-center-kwetsbaarheden.csv";
      link.click();
      setTimeout(()=>URL.revokeObjectURL(url),1000);
      downloadStatus.textContent="CSV gedownload.";
    }catch{
      downloadStatus.textContent="De CSV kon niet worden gedownload.";
    }finally{
      downloading=false;
      updateDownload();
    }
  });
  previous.addEventListener("click",()=>search(page-1));
  next.addEventListener("click",()=>search(page+1));
  search(1);
  return {refresh:()=>search(1), select:slug=>{chooseApps(new Set([slug]));appSummary.focus();}};
}

const scanFailureLabels={
  timeout:"De scanner heeft de tijdslimiet bereikt",
  scanner_error:"Trivy kon de image niet scannen",
  docker_image_unavailable:"De worker kon de lokale image niet lezen via Docker",
  report_unavailable:"Scanrapport kon niet worden gelezen",
  invalid_report:"Scanrapport was ongeldig of hoorde bij een andere image",
};

function securityScanControls(section,refreshFindings,appName){
  const toolbar=element("div");
  toolbar.className="security-page";
  const start=element("button","Scan starten");
  const stop=element("button","Scan stoppen");
  const clear=element("button","Alle bevindingen wissen");
  const refresh=element("button","Resultaten vernieuwen");
  const picker=element("details");
  picker.className="security-app-picker";
  const pickerLabel=element("summary","Kies apps voor de scan");
  const choices=element("div");
  choices.className="security-app-choices";
  choices.setAttribute("role","group");
  choices.setAttribute("aria-label","Apps voor de scan");
  const selected=new Set();
  const actions=element("div");
  actions.className="network-controls";
  for(const [label,checked] of [["Selecteer alle scanbare apps",true],["Scanselectie wissen",false]]){
    const button=element("button",label);
    button.type="button";
    button.addEventListener("click",()=>{
      for(const box of choices.querySelectorAll("input[type=checkbox]")){
        box.checked=checked;
        box.dispatchEvent(new Event("change"));
      }
    });
    actions.append(button);
  }
  picker.append(pickerLabel,actions,choices);
  const setup=element("div");
  setup.className="scan-worker-setup";
  setup.hidden=true;
  const setupReason=element("p");
  const setupLink=element("a","Installatiehandleiding");
  setupLink.href="https://github.com/ferrynl/ha-apps/blob/main/control_center_cve_worker/DOCS.md";
  setupLink.target="_blank";
  setupLink.rel="noopener noreferrer";
  setup.append(element("strong","Control Center CVE Worker instellen"),setupReason,
    element("p","Installeer of werk Control Center CVE Worker bij via Instellingen → Apps → Appwinkel en klik op Starten."),
    element("p","Schakel Beschermingsmodus alleen voor deze worker uit. Supervisor koppelt dan de Docker API waarmee de worker de geïnstalleerde images kan uitlezen. Deze toegang geeft controle over Docker op de host."),
    setupLink);
  for(const button of [start,stop,clear,refresh])button.type="button";
  stop.hidden=true;
  start.disabled=clear.disabled=true;
  const status=element("p","Scanworker controleren…");
  status.setAttribute("role","status");
  toolbar.append(picker,start,stop,clear,refresh);
  section.prepend(toolbar,status,setup);
  const progressPanel=element("div");
  progressPanel.className="security-scan-progress";
  progressPanel.hidden=true;
  const phaseList=element("ol");
  phaseList.setAttribute("aria-label","Scanfasen");
  const phaseLabels={
    discovery:"Apps en images ophalen",
    database:"Kwetsbaarhedendatabase voorbereiden",
    scan:"Images scannen",
    inventory:"Draaiende images controleren",
    publishing:"Resultaten verwerken",
  };
  const phases=Object.entries(phaseLabels).map(([key,label])=>{
    const row=element("li",label);
    phaseList.append(row);
    return {key,label,row};
  });
  const imageProgress=element("progress");
  imageProgress.setAttribute("aria-label","Voortgang images scannen");
  const summary=element("p");
  summary.className="scan-progress-summary";
  const details=element("details");
  const detailsLabel=element("summary","Verwerkte apps");
  const detailBody=element("div");
  details.append(detailsLabel,detailBody);
  const operation=element("p");
  operation.className="scan-current-operation";
  const timeline=element("div");
  timeline.className="scan-timeline";
  const timelineLabel=element("h3","Verloop van deze scan");
  const timelineBody=element("div");
  timeline.append(timelineLabel,timelineBody);
  const provenance=element("p");
  provenance.className="scan-provenance";
  progressPanel.append(operation,phaseList,imageProgress,summary,timeline,details,provenance);
  status.after(progressPanel);

  function renderProgress(data){
    const progress=data.progress;
    const running=data.state==="running";
    const events=Array.isArray(data.events)?data.events:[];
    timeline.hidden=!events.length;
    progressPanel.hidden=!progress?.phase&&!running&&!data.finished_at;
    if(events.length){
      const log=makeTable(["Verstreken","App of fase","Gebeurtenis"]);
      for(const row of events.slice().reverse()){
        const elapsed=Math.max(0,row.at-data.started_at);
        const description=row.event==="app_start"?(row.cached?"Resultaat van dezelfde image hergebruiken":"Image aan Trivy doorgegeven"):
          row.event==="app_end"?(row.reason?(scanFailureLabels[row.reason]||"Scan mislukt"):
            Number.isFinite(row.packages)?"Gereed · "+row.packages+" pakketten":"Gereed · geen pakketinventaris ontvangen"):"Fase gestart";
        addRow(log.rows,[elapsed.toLocaleString("nl-NL",{minimumFractionDigits:1,maximumFractionDigits:1})+" s",
          row.slug?appName(row.slug):phaseLabels[row.phase]||row.phase,description]);
      }
      timelineBody.replaceChildren(log.wrapper);
    }
    if(progressPanel.hidden)return;
    const available=Boolean(progress?.phase);
    phaseList.hidden=!available;
    const worker=data.worker_version?" · CVE-worker "+data.worker_version:"";
    operation.textContent=data.state==="cleared"?"":available?(running?"Nu bezig · "+(phaseLabels[progress.phase]||progress.phase):"Laatste fase · "+(phaseLabels[progress.phase]||progress.phase))+worker:
      "De verbonden CVE-worker meldt geen scanfasen. Controleer of de worker is bijgewerkt en met --control draait."+worker;
    if(!available){
      imageProgress.hidden=true;
      details.hidden=true;
      summary.textContent=Number.isFinite(data.started_at)?"Gestart om "+new Date(data.started_at*1000).toLocaleTimeString("nl-NL"):"";
      return;
    }
    const visited=Array.isArray(progress.visited)?progress.visited:[progress.phase];
    for(const {key,label,row} of phases){
      const current=key===progress.phase;
      const done=visited.includes(key);
      const state=current&&data.state==="running"?"Bezig":current&&data.state==="failed"?"Mislukt":
        done?"Klaar":data.state==="running"?"Wacht":"Overgeslagen";
      row.dataset.state=state;
      row.textContent=label+" · "+state;
      if(current&&data.state==="running")row.setAttribute("aria-current","step");
      else row.removeAttribute("aria-current");
    }
    const parts=[];
    imageProgress.hidden=!(progress.images_total>0&&Number.isFinite(progress.images_done));
    if(!imageProgress.hidden){
      imageProgress.max=progress.images_total;
      imageProgress.value=progress.images_done;
      parts.push(progress.images_done+" / "+progress.images_total+" images verwerkt");
    }
    if(Number.isFinite(progress.apps_total)&&Number.isFinite(progress.apps_done)){
      parts.push(progress.apps_done+" / "+progress.apps_total+" apps verwerkt");
    }
    if(progress.active_app&&data.state==="running"){
      parts.push((progress.cached?"Scan hergebruiken voor ":"Nu scannen: ")+appName(progress.active_app));
    }
    if(Number.isFinite(data.started_at)){
      const until=Number.isFinite(data.finished_at)?data.finished_at:Date.now()/1000;
      const elapsed=Math.max(0,Math.floor(until-data.started_at));
      parts.push(Math.floor(elapsed/60)+" min "+elapsed%60+" s");
    }
    if(running&&Number.isFinite(progress.phase_started_at)){
      const elapsed=Math.max(0,Math.floor(Date.now()/1000-progress.phase_started_at));
      parts.push("Huidige stap "+Math.floor(elapsed/60)+" min "+elapsed%60+" s");
    }
    summary.textContent=parts.join(" · ");
    const apps=Array.isArray(progress.apps)?progress.apps:[];
    details.hidden=!apps.length;
    detailsLabel.textContent="Verwerkte apps ("+apps.length+")";
    detailBody.replaceChildren();
    if(apps.length){
      const table=makeTable(["App","Resultaat"]);
      for(const row of apps){
        const outcome=row.state==="completed"?(row.cached?"Scan hergebruikt":"Gescand"):
          (row.reason?(scanFailureLabels[row.reason]||"Scan mislukt"):(row.cached?"Gedeelde scan mislukt":"Scan mislukt"));
        addRow(table.rows,[appName(row.slug),outcome]);
      }
      detailBody.append(table.wrapper);
    }
  }
  let busy=false, timer, lastFinished, evidenceRequest=0, currentState="unavailable", managed=false;
  async function loadChoices(){
    const report=await getJSON("api/security/cves").catch(()=>null);
    if(!section.isConnected||!report)return;
    const apps=report.apps.filter(app=>["matched","unscanned","identity_mismatch"].includes(app.running_identity));
    const valid=new Set(apps.map(app=>app.slug));
    for(const slug of selected)if(!valid.has(slug))selected.delete(slug);
    choices.replaceChildren();
    for(const app of apps.sort((a,b)=>appName(a.slug).localeCompare(appName(b.slug),"nl"))){
      const label=element("label",appName(app.slug));
      const box=element("input");
      box.type="checkbox";
      box.checked=selected.has(app.slug);
      box.addEventListener("change",()=>{
        if(box.checked)selected.add(app.slug);
        else selected.delete(app.slug);
        controls();
      });
      label.prepend(box);
      choices.append(label);
    }
    if(!apps.length)choices.append(element("p","Nog geen draaiende apps beschikbaar. Vernieuw zodra de worker de inventaris heeft gelezen."));
    controls();
  }
  function controls(){
    const running=currentState==="running";
    const ready=managed&&!busy&&!running;
    picker.hidden=!managed;
    start.disabled=!ready||!selected.size;
    stop.hidden=!running||!managed;
    clear.disabled=!ready;
    pickerLabel.textContent=selected.size?selected.size+" apps geselecteerd":"Kies apps voor de scan";
  }
  async function checkEvidence(data){
    const request=++evidenceRequest;
    provenance.textContent="";
    if(!Number.isFinite(data.snapshot_at))return;
    const evidence=await getJSON("api/security/cves").catch(()=>null);
    if(request!==evidenceRequest||!section.isConnected)return;
    const matches=evidence?.sampled_at===data.snapshot_at;
    provenance.textContent=matches?"Resultaten horen bij deze scan · worker "+
      (evidence.worker_version||"versie onbekend"):"De app leest het rapport van deze scan nog niet. Controleer of de app en worker dezelfde scanmap gebruiken.";
    provenance.dataset.state=matches?"reported":"partial";
  }
  const states={
    idle:"De scanworker is klaar.",
    running:"Beveiligingsscan bezig…",
    completed:"Beveiligingsscan voltooid.",
    partial:"Beveiligingsscan voltooid. Een deel van de apps kon niet worden gescand.",
    failed:"Beveiligingsscan mislukt. Controleer de scanworker.",
    no_apps:"Geen scanbare Home Assistant-apps gevonden in de Docker-inventaris.",
    cancelled:"Beveiligingsscan gestopt. Eerdere resultaten zijn behouden.",
    cleared:"Alle opgeslagen CVE-bevindingen zijn gewist.",
    unavailable:"Scanworker niet bereikbaar. Installeer of start Control Center CVE Worker via de Home Assistant-appwinkel.",
  };
  function render(data){
    const connected=data.managed_controls===true;
    if(connected&&(!managed||(!choices.querySelector("input")&&data.state!=="running")))loadChoices();
    managed=connected;
    currentState=data.state;
    setup.hidden=managed;
    setupReason.textContent=data.reason==="legacy_worker"?
      "De verbonden container ondersteunt de nieuwe scanbediening niet. Stop de handmatig gestarte worker voordat je de beheerde app start.":
      "Control Center kan geen beheerde worker bereiken.";
    stop.disabled=busy||Boolean(data.stopping)||data.progress?.phase==="publishing";
    controls();
    let label=states[data.state]||states.unavailable;
    if(data.state==="running"){
      if(lastFinished===undefined)lastFinished=null;
      ++evidenceRequest;
      provenance.textContent="";
    }
    if(data.state!=="running"&&Number.isFinite(data.finished_at)){
      label+=" "+new Date(data.finished_at*1000).toLocaleString("nl-NL")+".";
      if(Number.isFinite(data.scanned)&&Number.isFinite(data.failed))
        label+=" "+data.scanned+" gescand, "+data.failed+" mislukt.";
      if(lastFinished!==data.finished_at){
        checkEvidence(data);
        if(lastFinished!==undefined)refreshFindings();
      }
      lastFinished=data.finished_at;
    }
    status.textContent=data.stopping?"Beveiligingsscan wordt gestopt…":label;
    renderProgress(data);
  }
  async function check(){
    if(!section.isConnected||busy)return;
    busy=true;
    const data=await getJSON("api/security/scan").catch(()=>({state:"unavailable"}));
    busy=false;
    if(!section.isConnected)return;
    render(data);
    schedule(data.state==="running"?750:10000);
  }
  function schedule(delay){
    clearTimeout(timer);
    timer=setTimeout(check,delay);
  }
  async function command(action, apps){
    if(busy)return;
    busy=true;
    clearTimeout(timer);
    controls();
    stop.disabled=true;
    const headers={"X-CC-Scan":action};
    if(apps)headers["Content-Type"]="application/json";
    let data;
    try{
      const response=await fetch("api/security/scan",{method:"POST",headers,
        body:apps?JSON.stringify(apps):undefined,signal:AbortSignal.timeout(6000)});
      data=await response.json();
    }catch{data={state:"unavailable"};}
    busy=false;
    if(!section.isConnected)return;
    render(data);
    if(data.state==="cleared")refreshFindings();
    schedule(data.state==="running"?750:10000);
  }
  start.addEventListener("click",()=>command("select",[...selected]));
  stop.addEventListener("click",()=>command("stop"));
  clear.addEventListener("click",()=>{
    if(window.confirm("Alle opgeslagen CVE-bevindingen wissen? Je kunt ze opnieuw opbouwen met een nieuwe scan."))command("clear");
  });
  refresh.addEventListener("click",()=>{
    refreshFindings();
    if(managed)loadChoices();
    check();
  });
  check();
}

async function loadCveCoverage(panel, appName, selectApp) {
  try {
    const cves=await getJSON("api/security/cves");
    if(!panel.isConnected)return;
    const scan=makeTable(["App","Scanstatus","Draaiende image","Laatste scanbewijs","Gedetecteerde pakketten","Kritiek","Hoog","Middel","Laag","Onbekend"]);
    const statusLabels={findings:"Bekende CVE’s gemeld",no_findings_reported:"Geen bekende CVE’s gemeld",unscanned:"Nog geen scan",unknown:"Beperkte dekking"};
    for(const row of cves.apps){
      const unverifiedZero=row.status==="no_findings_reported"&&!row.packages;
      const label=row.reason?(scanFailureLabels[row.reason]||"Scan mislukt"):unverifiedZero?
        (row.packages===0?"Geen pakketten gedetecteerd":"Onbekend · pakketinventaris ontbreekt"):
        statusLabels[row.status]??statusText(row.status);
      const identity=({identity_mismatch:"Andere image gescand",identity_unavailable:"Image-ID onbekend",
        not_running:"App staat stil",matched:"Gekoppeld",unscanned:"Nog geen scan"})[row.running_identity]??"—";
      const evidence=row.counts&&Number.isFinite(row.sampled_at)?
        new Date(row.sampled_at*1000).toLocaleString("nl-NL"):"—";
      const outcome=row.last_failure?"Eerdere scan behouden · "+(scanFailureLabels[row.last_failure]||"Herscan mislukt"):label;
      addRow(scan.rows,[appName(row.slug),outcome,identity,evidence,String(row.counts?row.packages??"Onbekend":"—"),
        ...["critical","high","medium","low","unknown"].map(key=>String(unverifiedZero?"—":row.counts?.[key]??"—"))]);
    }
    const ranked=cves.apps.filter(row=>row.running_identity==="matched"&&row.counts&&Object.values(row.counts).some(Boolean))
      .sort((a,b)=>b.counts.critical-a.counts.critical||b.counts.high-a.counts.high||b.counts.medium-a.counts.medium||b.counts.low-a.counts.low);
    const ranking=makeTable(["App","Kritiek","Hoog","Middel","Laag","Totaal"]);
    for(const row of ranked.slice(0,10)){
      const button=element("button",appName(row.slug));
      button.type="button";
      button.addEventListener("click",()=>selectApp(row.slug));
      addRow(ranking.rows,[button,...["critical","high","medium","low"].map(key=>String(row.counts[key]??0)),
        String(Object.values(row.counts).reduce((sum,value)=>sum+value,0))]);
    }
    const coverage=element("details");
    coverage.open=true;
    coverage.append(element("summary","Scandekking per app ("+cves.apps.length+")"),scan.wrapper);
    panel.replaceChildren(element("h3","Central CVE inventory"),
      element("p","Nul betekent dat Trivy geen bekende CVE’s meldde binnen de gedetecteerde pakketten."));
    const matched=cves.apps.filter(row=>row.running_identity==="matched"&&row.counts);
    moduleMetrics(panel,[["Apps in inventaris",cves.apps.length],["Gekoppelde scanresultaten",matched.length],
      ["Apps met gemelde CVE’s",ranked.length]]);
    if(cves.apps.some(row=>row.running_identity==="matched"&&row.counts&&row.packages==null)){
      panel.append(element("p","Voor sommige gekoppelde scans ontbreekt het pakketaantal. Werk de CVE-worker bij en voer een nieuwe scan uit om het actuele pakketbewijs op te halen."));
    }
    if(ranked.length)panel.append(element("h3","Apps met de ernstigste bevindingen"),ranking.wrapper);
    panel.append(coverage);
  } catch {
    if(panel.isConnected)panel.replaceChildren(element("p","CVE evidence unavailable."));
  }
}

function semgrepCsv(text){
  const rows=[];
  let row=[], field="", quoted=false;
  for(let index=0;index<text.length;index++){
    const char=text[index];
    if(quoted){
      if(char==='"'&&text[index+1]==='"'){field+='"';index++;}
      else if(char==='"')quoted=false;
      else field+=char;
    }else if(char==='"'&&!field)quoted=true;
    else if(char===","){row.push(field);field="";}
    else if(char==="\n"||char==="\r"){
      if(char==="\r"&&text[index+1]==="\n")index++;
      row.push(field);
      if(row.some(Boolean))rows.push(row);
      row=[];field="";
    }else field+=char;
  }
  if(quoted)throw Error("CSV quote");
  row.push(field);
  if(row.some(Boolean))rows.push(row);
  return rows;
}

function readSemgrepReport(text){
  if(text.trimStart().startsWith("{")){
    const report=JSON.parse(text);
    if(!Array.isArray(report.results)||report.results.some(row=>!row||Array.isArray(row)||
      typeof row.check_id!=="string"||typeof row.path!=="string"||!Number.isInteger(row.start?.line)||
      row.start.line<1)||("errors" in report&&!Array.isArray(report.errors)))throw Error("Invalid Semgrep report");
    return {rows:report.results.map(row=>[row.check_id,row.extra?.severity,row.path,row.start?.line,
      row.extra?.validation_state||"Te beoordelen"]),errors:Array.isArray(report.errors)?report.errors.length:0};
  }
  const [header,...data]=semgrepCsv(text.replace(/^\uFEFF/,""));
  const names=["Rule Name","Severity","Line Of Code Url","Status"];
  const columns=names.map(name=>header?.indexOf(name)??-1);
  if(columns.includes(-1))throw Error("CSV headers");
  return {rows:data.map(row=>{
    const location=row[columns[2]]||"";
    const match=location.match(/^https:\/\/github\.com\/[^/]+\/[^/]+\/blob\/[a-f0-9]{40}\/(.+?)#L(\d+)/i);
    return [row[columns[0]],row[columns[1]],match?.[1]||location,match?.[2],row[columns[3]]];
  }),errors:0};
}

function builtinSourceReview(section){
  const panel=element("div");
  panel.className="connection-settings";
  const scan=element("button","Broncode controleren");
  scan.type="button";
  const message=element("p");
  message.setAttribute("role","status");
  const results=element("div");
  scan.addEventListener("click",async()=>{
    scan.disabled=true;
    message.textContent="Python-broncode controleren…";
    results.replaceChildren();
    try{
      const report=await getJSON("api/security/source-check");
      message.textContent=report.scanned+" bestanden gecontroleerd · "+report.rules+" regels · "+
        report.findings.length+(report.findings.length===1?" signaal":" signalen")+" voor beoordeling."+
        (report.errors.length?" Overgeslagen: "+report.errors.join(", ")+".":"")+
        (report.scanned===0?" Geen bestanden gecontroleerd.":"");
      if(report.findings.length){
        const table=makeTable(["Bestand","Regelnummer","Controleregel","Toelichting"]);
        report.findings.forEach(row=>addRow(table.rows,[row.file,String(row.line),row.rule,row.message]));
        results.append(table.wrapper);
      }
    }catch{
      message.textContent="De broncodecontrole is mislukt. Probeer het opnieuw.";
    }finally{
      scan.disabled=false;
    }
  });
  panel.append(element("h3","Ingebouwde broncodecontrole"),
    element("p","Controleert de meegeleverde Python-bestanden van Control Center lokaal op risicopatronen."),
    scan,message,results);
  section.append(panel);
}

function sourceReview(section){
  const panel=element("details");
  panel.className="connection-settings";
  panel.append(element("summary","Broncodebevindingen · Semgrep"));
  const description=element("p","Open een Semgrep-CSV of JSON-rapport. Je browser leest het bestand lokaal.");
  const file=element("input");
  file.type="file";file.accept=".csv,.json";file.setAttribute("aria-label","Semgrep-rapport openen");
  const message=element("p");message.setAttribute("role","status");
  const output=element("div");
  let generation=0;
  file.addEventListener("change",async()=>{
    const request=++generation;
    const selected=file.files[0];
    output.replaceChildren();
    message.textContent="";
    if(!selected)return;
    try{
      if(selected.size>4*1024*1024)throw Error("Report size");
      const report=readSemgrepReport(await selected.text());
      if(request!==generation)return;
      const table=makeTable(["Regel","Ernst","Bestand","Regelnummer","Status"]);
      for(const row of report.rows.slice(0,250))
        addRow(table.rows,row.map(value=>typeof value==="string"||Number.isInteger(value)?String(value).slice(0,500):"—"));
      message.textContent=report.rows.length+" signalen in dit rapport"+
        (report.rows.length>250?" · eerste 250 getoond":"")+
        (report.errors?" · onvolledige scan ("+report.errors+(report.errors===1?" scanfout)":" scanfouten)"):"")+".";
      if(report.rows.length)output.append(table.wrapper);
    }catch{
      if(request===generation)message.textContent="Kan dit rapport niet lezen. Kies een Semgrep-CSV of JSON van maximaal 4 MiB.";
    }
  });
  panel.append(description,file,message,output);
  section.append(panel);
}

async function loadSecurity(section) {
  const storage=await getJSON("api/storage").catch(()=>null);
  if(!section.isConnected)return;
  const names=new Map((storage?.apps||[]).filter(app=>app.name&&app.name!==app.slug).map(app=>[app.slug,app.name]));
  const appName=slug=>names.get(slug)||friendlyApp(slug);
  const findings=vulnerabilitySearch(section,appName);
  const coverage=element("div");
  function refreshSecurity(){
    findings.refresh();
    loadCveCoverage(coverage,appName,findings.select);
  }
  securityScanControls(section,refreshSecurity,appName);
  const exportLink=element("a","Beveiligingsdiagnostiek downloaden");
  exportLink.href="api/security/diagnostics.json";
  const actions=element("div");
  actions.className="network-controls module-toolbar";
  actions.append(exportLink);
  const runtime=element("details");
  runtime.className="connection-settings";
  runtime.append(element("summary","Procesbeveiliging"));
  section.append(actions,coverage,runtime);
  builtinSourceReview(section);
  sourceReview(section);
  loadCveCoverage(coverage,appName,findings.select);
  getJSON("api/security").then(data=>{
    const checks=new Map(data.checks.map(row=>[row.key,row.status]));
    const labels=[
      ["non_root","Draait zonder rootrechten"],
      ["effective_capabilities","Geen actieve Linux-capabilities"],
      ["no_new_privileges","Kan geen extra rechten verkrijgen"],
    ];
    const outcomes={ok:"In orde",warning:"Aandacht nodig",unknown:"Niet gemeten"};
    const summary=runtime.querySelector("summary");
    if(labels.every(([key])=>checks.get(key)==="ok"))summary.textContent="Procesbeveiliging · 3 controles in orde";
    else if(labels.some(([key])=>checks.get(key)==="warning")){
      summary.textContent="Procesbeveiliging · aandacht nodig";
      runtime.open=true;
    }
    const list=element("ul");
    for(const [key,label] of labels)list.append(element("li",label+" · "+(outcomes[checks.get(key)]||"Niet gemeten")));
    runtime.append(list);
  }).catch(()=>{runtime.querySelector("summary").textContent="Procesbeveiliging · niet beschikbaar";});
}

async function loadMigration(section) {
  try {
    const data=await getJSON("api/migration");
    const overview=element("div");
    function renderImports(current,imports){
      const imported=Object.values(imports).filter(item=>item.active).length;
      overview.replaceChildren();
      moduleMetrics(overview,[["Bronapps gevonden",current.filter(row=>row.status==="detected").length],["Actieve imports",imported]]);
      const table=makeTable(["Bronapp","Detectie","Versie","Historie in Control Center"]);
      for(const row of current){
        const state=imports[row.source]||{};
        addRow(table.rows,[row.source==="bandwidth"?"HA Bandwidth":"Security Center Pro (test)",
          statusText(row.status),row.version||"—",state.active?"Geïmporteerd":state.archived?"Gearchiveerd":"Nog niet geïmporteerd"]);
      }
      overview.append(table.wrapper);
      if(imports.bandwidth?.active)overview.append(networkLink("Geïmporteerd verkeer bekijken","bandwidth"));
    }
    renderImports(data.sources,data.imports||{});
    section.append(overview);
    const source=element("select");
    source.setAttribute("aria-label","Migration source");
    for(const [key,label] of [["bandwidth","HA Bandwidth SQLite backup"],["security","Security Center diagnostics JSON"]]){
      const option=element("option",label);option.value=key;source.append(option);
    }
    const mode=element("select");mode.setAttribute("aria-label","Source detection method");
    for(const [key,label] of [["auto","Automatically detect"],["select","Select installed app"],["manual","Enter app ID"]]){
      const option=element("option",label);option.value=key;mode.append(option);
    }
    const installed=element("select");installed.setAttribute("aria-label","Installed source app");
    const slug=element("input");slug.type="text";slug.maxLength=128;slug.setAttribute("aria-label","Manual app ID");
    const check=element("button","Check source");check.type="button";
    const sourceStatus=element("p");sourceStatus.setAttribute("role","status");
    function refreshSourceFields(){installed.hidden=mode.value!=="select";slug.hidden=mode.value!=="manual";sourceStatus.textContent="Source not yet checked.";}
    mode.addEventListener("change",refreshSourceFields);
    source.addEventListener("change",refreshSourceFields);
    installed.addEventListener("change",refreshSourceFields);
    slug.addEventListener("input",refreshSourceFields);
    refreshSourceFields();
    getJSON("api/migration/sources").then(payload=>{
      for(const row of payload.addons||[]){
        const option=element("option",row.slug+(row.version?" ("+row.version+")":""));option.value=row.slug;installed.append(option);
      }
    }).catch(()=>{sourceStatus.textContent="Installed app list unavailable.";});
    check.addEventListener("click",async()=>{
      const selection={source:source.value,mode:mode.value,slug:mode.value==="manual"?slug.value.trim():mode.value==="select"?installed.value:""};
      check.disabled=true;
      try{
        const response=await fetch("api/migration/source/check",{method:"POST",headers:{"Content-Type":"application/json","X-CC-Migration":"source-check"},body:JSON.stringify(selection)});
        if(!response.ok)throw Error();
        const report=await response.json();
        if(source.value!==selection.source||mode.value!==selection.mode||(selection.mode==="manual"&&slug.value.trim()!==selection.slug)||(selection.mode==="select"&&installed.value!==selection.slug))return;
        sourceStatus.textContent=statusText(report.status)+(report.addon?" · "+report.addon.slug:"")+" · "+report.scope;
      }catch{sourceStatus.textContent="Source check failed.";}
      finally{check.disabled=false;}
    });
    section.append(element("h3","Source app configuration"),source,mode,installed,slug,check,sourceStatus);
    const file=element("input");file.type="file";file.setAttribute("aria-label","Backup file");
    const button=element("button","Run migration preview");button.type="button";
    const result=element("p");result.setAttribute("role","status");
    function coverageText(payload){
      const coverage=payload.bandwidth_coverage;
      if(!coverage)return "";
      const imported=Object.entries(coverage.imported_tables).map(([name, count])=>name+" ("+count+" rows)").join(", ");
      const omitted=coverage.unsupported_tables.join(", ");
      return " Imported table coverage: "+imported+". Unsupported tables: "+coverage.unsupported_table_count+(omitted?" ("+omitted+")":"")+".";
    }
    const cancelPreview=element("button","Cancel upload preview");
    cancelPreview.type="button";
    cancelPreview.hidden=true;
    button.addEventListener("click",()=>{
      if(!file.files.length){result.textContent="Select a backup first.";return;}
      const selected=file.files[0], kind=source.value, max=kind==="bandwidth"?1024*1024*1024:16*1024*1024;
      if(!selected.size||selected.size>max){result.textContent="File exceeds the supported size limit.";return;}
      approved=null;refreshActions();button.disabled=true;cancelPreview.hidden=false;
      result.textContent="Sending backup…";
      const request=new XMLHttpRequest();
      request.open("POST","api/migration/preview/"+kind);
      request.responseType="json";
      request.setRequestHeader("Content-Type","application/octet-stream");
      request.setRequestHeader("X-CC-Migration","preview");
      cancelPreview.onclick=()=>request.abort();
      request.upload.onprogress=event=>{
        if(event.lengthComputable)result.textContent="Sending backup: "+Math.floor(100*event.loaded/event.total)+"%.";
      };
      request.upload.onload=()=>{result.textContent="Upload sent. Validating backup…";};
      request.onload=()=>{
        const data=request.response;
        if(request.status!==200||!data?.snapshot_sha256){result.textContent="Preview failed. Check backup format and available space.";return;}
        if(source.value!==kind||file.files[0]!==selected){result.textContent="Selection changed. Run a new preview.";return;}
        approved={file:selected,kind,digest:data.snapshot_sha256};refreshActions();
        result.textContent="Preview passed: "+data.bandwidth_rows+" traffic rows, "+data.performance_rows+" performance rows. Nothing imported."+coverageText(data);
      };
      request.onerror=()=>{result.textContent="Preview connection failed.";};
      request.onabort=()=>{result.textContent="Preview cancelled in this browser. Server validation may finish in the background.";};
      request.onloadend=()=>{button.disabled=false;cancelPreview.hidden=true;cancelPreview.onclick=null;};
      request.send(selected);
    });
    const commit=element("button","Import selected backup");commit.type="button";commit.disabled=true;
    const rollback=element("button","Roll back selected source");rollback.type="button";
    const restore=element("button","Restore selected source");restore.type="button";
    let approved=null,states=data.imports||{};
    function refreshActions(){
      const state=states[source.value]||{};
      commit.disabled=!(approved&&approved.file===file.files[0]&&approved.kind===source.value&&!state.active&&!state.archived);
      rollback.disabled=!state.active;
      restore.disabled=!state.archived;
    }
    source.addEventListener("change",()=>{approved=null;refreshActions();});
    file.addEventListener("change",()=>{approved=null;refreshActions();});
    async function operation(action){
      if(!window.confirm(action+" "+source.value+" history? Original apps remain unchanged."))return;
      const kind=source.value, selected=file.files[0];
      if(action==="import"&&(!approved||approved.file!==selected||approved.kind!==kind))return;
      commit.disabled=rollback.disabled=restore.disabled=button.disabled=true;
      try{
        const response=await fetch("api/migration/"+action+"/"+kind,{method:"POST",headers:{"Content-Type":"application/octet-stream","X-CC-Migration":action,...(action==="import"?{"X-CC-Snapshot-SHA256":approved.digest}:{})},body:action==="import"?selected:new Blob([])});
        if(!response.ok)throw Error();
        const payload=await response.json();states=payload.imports;approved=null;
        result.textContent=action+" completed. Reload the page to view updated imported history.";
        await refreshLocalSources();
      }catch{result.textContent="Operation failed; existing imports and original apps remain unchanged.";}
      finally{button.disabled=false;refreshActions();}
    }
    commit.addEventListener("click",()=>operation("import"));
    rollback.addEventListener("click",()=>operation("rollback"));
    restore.addEventListener("click",()=>operation("restore"));
    refreshActions();
    section.append(file,button,cancelPreview,commit,rollback,restore,result,element("p","Review the preview for supported history and excluded tables."));
    section.append(element("h3","Local migration (no download/upload)"),element("p","A source app must explicitly prepare a local snapshot first. Supported bandwidth tables and performance history are validated and copied. Unknown tables are excluded."));
    const localStatus=element("p");localStatus.setAttribute("role","status");
    const localTable=makeTable(["Source","Local snapshot","Size","Imported history"]);
    function renderLocalSources(sources){
      localTable.rows.replaceChildren();
      for(const key of ["bandwidth","security"]){
        const entry=sources?.[key], state=states[key]||{};
        addRow(localTable.rows,[key,statusText(entry?.status),formatBytes(entry?.bytes??null),state.active?"Imported":state.archived?"Archived":"Not imported"]);
      }
    }
    renderLocalSources(data.local_sources);
    async function refreshLocalSources(){
      try{const current=await getJSON("api/migration");states=current.imports||{};renderImports(current.sources,states);renderLocalSources(current.local_sources);refreshActions();}
      catch{localTable.rows.replaceChildren();for(const key of ["bandwidth","security"])addRow(localTable.rows,[key,"Status refresh failed","Unavailable","Unknown"]);}
    }
    const localPreview=element("button","Preview local snapshot");localPreview.type="button";
    const localImport=element("button","Import local snapshot");localImport.type="button";localImport.disabled=true;
    let localApproved=null;
    source.addEventListener("change",()=>{localApproved=null;localImport.disabled=true;});
    async function localOperation(action){
      const kind=source.value;
      if(action==="local-import"&&(localApproved?.kind!==kind||!window.confirm("Import the current local snapshot? Source apps remain unchanged.")))return;
      const digest=localApproved?.digest;
      localApproved=null;localPreview.disabled=localImport.disabled=true;
      localStatus.textContent="Validating local snapshot…";
      let localFailure="Local snapshot unavailable or validation failed.";
      try{
        const response=await fetch("api/migration/"+action+"/"+kind,{method:"POST",headers:{"Content-Type":"application/octet-stream","X-CC-Migration":action,...(action==="local-import"?{"X-CC-Snapshot-SHA256":digest}:{})}});
        if(!response.ok){localFailure="Local migration returned HTTP "+response.status+".";const detail=await response.json().catch(()=>null); if(typeof detail?.error==="string"&&detail.error.length<=240)localFailure+=" "+detail.error;throw Error();}
        const payload=await response.json();states=payload.imports;refreshActions();
        await refreshLocalSources();
        if(action==="local-preview"&&source.value===kind&&!states[kind]?.active&&!states[kind]?.archived)localApproved={kind,digest:payload.snapshot_sha256};
        localStatus.textContent=(action==="local-preview"?"Preview passed: ":"Import completed: ")+payload.bandwidth_rows+" traffic rows, "+payload.performance_rows+" performance rows."; 
        localStatus.textContent+=coverageText(payload);
        if(payload.traffic_verified)localStatus.textContent+=" · Traffic totals verified: "+formatBytes(payload.traffic_rx_bytes)+" download / "+formatBytes(payload.traffic_tx_bytes)+" upload.";
        localStatus.textContent+=" Source: "+formatBytes(payload.source_bytes)+" · imported: "+formatBytes(payload.imported_bytes)+". "+payload.scope;
        if(payload.destinations?.verified)localStatus.textContent+=" · Destinations verified: "+payload.destinations.rows+" rows.";
        if(payload.security_history?.verified)localStatus.textContent+=" · Security observations: "+payload.security_history.rows+" verified rows.";
        for(const [name,report] of Object.entries(payload.extra||{}))localStatus.textContent+=" · "+name+": "+report.rows+" verified rows.";
        for(const [name,report] of Object.entries(payload.health||{}))localStatus.textContent+=" · "+name+": "+report.rows+" verified rows, "+formatBytes(report.raw_payload_bytes)+" → "+formatBytes(report.stored_payload_bytes)+" payload.";
      }catch{localStatus.textContent=localFailure+" Original data was not modified.";}
      finally{localPreview.disabled=false;localImport.disabled=localApproved?.kind!==source.value;}
    }
    localPreview.addEventListener("click",()=>localOperation("local-preview"));
    localImport.addEventListener("click",()=>localOperation("local-import"));
    const prepare=element("button","Prepare selected source");prepare.type="button";
    prepare.addEventListener("click",async()=>{
      const selection={source:source.value,mode:mode.value,slug:mode.value==="manual"?slug.value.trim():mode.value==="select"?installed.value:""};
      if(!window.confirm("Prepare a local copy from the selected app? Other apps with share access may read the copy. Original data remains unchanged."))return;
      prepare.disabled=localPreview.disabled=localImport.disabled=true;localApproved=null;
      localStatus.textContent="Preparing source snapshot…";
      let failure="Source discovery or ingress routing failed.";
      try{
        const route=await fetch("api/migration/source/prepare",{method:"POST",headers:{"Content-Type":"application/json","X-CC-Migration":"source-prepare"},body:JSON.stringify(selection)});
        if(!route.ok){failure="Source discovery failed (HTTP "+route.status+"). Check installed source and Supervisor permissions.";throw Error();}
        failure="Invalid source ingress route.";
        const data=await route.json();
        if(!/^\/api\/hassio_ingress\/[A-Za-z0-9_-]{16,128}\/api\/migration\/prepare$/.test(data.path))throw Error();
        const header=selection.source==="bandwidth"?"X-HA-Bandwidth-Migration":"X-Security-Center-Migration";
        if(data.header!==header)throw Error();
        failure="Source ingress request failed. Open the source app in Home Assistant and retry.";
        const response=await fetch(data.path,{method:"POST",headers:{[header]:"1"},credentials:"same-origin",redirect:"error"});
        if(!response.ok){
          failure="Source preparation returned HTTP "+response.status+". "+(response.status===404?"Check source app version.":response.status===401||response.status===403?"Open the source app to establish its ingress session.":"Check source app logs and shared storage permissions.");
          if((response.headers.get("content-type")||"").includes("application/json")){
            const detail=await response.json().catch(()=>null);
            const known={"Unexpected body":"Source rejected HTTP body framing.","Invalid migration request":"Source rejected migration request framing or header.","Lokale overdracht mislukt.":"Bandwidth snapshot creation failed.","Local migration handoff unavailable":"Security snapshot creation failed."};
            if(typeof detail?.error==="string"&&Object.hasOwn(known,detail.error))failure+=" "+known[detail.error];
          }
          throw Error();
        }
        failure="Source app did not confirm snapshot preparation.";
        const prepared=await response.json();
        if(prepared.ok!==true&&prepared.status!=="prepared")throw Error();
        await refreshLocalSources();
        if(source.value!==selection.source||mode.value!==selection.mode||(selection.mode==="manual"&&slug.value.trim()!==selection.slug)||(selection.mode==="select"&&installed.value!==selection.slug)){
          localStatus.textContent="Snapshot prepared. Select the corresponding source before preview.";return;
        }
        await localOperation("local-preview");
      }catch{localStatus.textContent=failure;}
      finally{prepare.disabled=localPreview.disabled=false;localImport.disabled=localApproved?.kind!==source.value;}
    });
    section.append(localTable.wrapper,prepare,localPreview,localImport,localStatus);
    const settingsFile=element("input");settingsFile.type="file";settingsFile.accept=".json";settingsFile.setAttribute("aria-label","Legacy settings JSON");
    const settingsButton=element("button","Preview settings");settingsButton.type="button";
    let reviewedSettings=null;
    source.addEventListener("change",()=>{reviewedSettings=null;saveSettings.disabled=true;settingsResult.replaceChildren();});
    const saveSettings=element("button","Save reviewed preferences");saveSettings.type="button";saveSettings.disabled=true;
    const settingsResult=element("div");settingsResult.setAttribute("aria-live","polite");
    section.append(element("h3","Settings migration preview"),element("p","Only supported non-secret preferences are shown. Credentials and endpoints must be configured locally. Nothing is applied."),settingsFile,settingsButton,saveSettings,settingsResult);
    const localSettings=element("button","Preview local settings");localSettings.type="button";
    section.append(localSettings);
    localSettings.addEventListener("click",async()=>{
      reviewedSettings=null;saveSettings.disabled=true;localSettings.disabled=true;
      const selectedSource=source.value;
      try{
        const response=await fetch("api/migration/settings/local-preview",{method:"POST",headers:{"Content-Type":"application/octet-stream","X-CC-Migration":"settings-local-preview"},body:source.value});
        if(!response.ok)throw Error();
        const data=await response.json(),table=makeTable(["Preference","Value"]);
        if(source.value!==selectedSource)return;
        reviewedSettings=Object.keys(data.settings).length?data.settings:null;
        saveSettings.disabled=!reviewedSettings;
        for(const [key,value] of Object.entries(data.settings))addRow(table.rows,[key,String(value)]);
        settingsResult.replaceChildren(table.wrapper,element("p","Reconfigure locally: "+(data.reconfigure.join(", ")||"None detected")));
      }catch{settingsResult.textContent="Local settings snapshot unavailable or invalid.";}
      finally{localSettings.disabled=false;}
    });
    settingsFile.addEventListener("change",()=>{reviewedSettings=null;saveSettings.disabled=true;});
    saveSettings.addEventListener("click",async()=>{
      if(!reviewedSettings||!window.confirm("Save these preferences without activating collectors?"))return;
      saveSettings.disabled=settingsButton.disabled=true;
      try{
        const response=await fetch("api/migration/settings/save",{method:"POST",headers:{"Content-Type":"application/octet-stream","X-CC-Migration":"settings-save"},body:JSON.stringify(reviewedSettings)});
        if(!response.ok)throw Error();
        reviewedSettings=null;settingsResult.textContent="Preferences saved locally. Collectors remain unchanged.";
      }catch{settingsResult.textContent="Save failed.";}
      finally{settingsButton.disabled=false;saveSettings.disabled=!reviewedSettings;}
    });
    getJSON("api/migration/settings").then(data=>{if(data.status==="saved")section.append(element("p","Saved legacy preferences: "+Object.keys(data.settings).length+"; not activated."));}).catch(()=>{});
    settingsButton.addEventListener("click",async()=>{
      const selected=settingsFile.files[0];
      if(!selected||!selected.size||selected.size>65536){settingsResult.textContent="Select a JSON file up to 64 KiB.";return;}
      reviewedSettings=null;saveSettings.disabled=true;settingsButton.disabled=true;
      const selectedSource=source.value;
      try{
        const response=await fetch("api/migration/settings/preview",{method:"POST",headers:{"Content-Type":"application/octet-stream","X-CC-Migration":"settings-preview"},body:selected});
        if(!response.ok)throw Error();
        const data=await response.json(),table=makeTable(["Preference","Value"]);
        if(source.value!==selectedSource||settingsFile.files[0]!==selected)return;
        reviewedSettings=Object.keys(data.settings).length?data.settings:null;
        saveSettings.disabled=!reviewedSettings;
        for(const [key,value] of Object.entries(data.settings))addRow(table.rows,[key,String(value)]);
        settingsResult.replaceChildren(table.wrapper,element("p","Reconfigure locally: "+(data.reconfigure.join(", ")||"None detected")),element("p","Invalid preferences: "+data.invalid.length+" · Unsupported fields: "+data.unsupported_count));
      }catch{settingsResult.textContent="Settings preview failed.";}
      finally{settingsButton.disabled=false;settingsFile.value="";}
    });
  } catch {
    section.append(element("p","Source detection unavailable."));
  }
}

async function connectionEditor(section,kind,title){
  const settings=element("details");
  settings.className="connection-settings";
  settings.append(element("summary",title));
  section.append(settings);
  const endpoint="api/network/"+kind+"/settings";
  const config=await getJSON(endpoint).catch(()=>null);
  if(!config){
    settings.append(element("p","Instellingen niet beschikbaar."));
    return;
  }
  const form=element("form");
  form.className="connection-form";
  const mode=element("select");
  const modes=[["environment","Configuratie nog niet ingesteld in deze app"],
    ["direct",kind==="modem"?"Direct via Zyxel":"Directe LAN-verbinding"]];
  if(kind==="modem")modes.push(["sensors","Home Assistant-sensoren"]);
  modes.push(["disabled","Uitgeschakeld"]);
  for(const [key,label] of modes){
    const option=element("option",label);option.value=key;mode.append(option);
  }
  function field(label,control){
    const wrapper=element("label",label);
    control.setAttribute("aria-label",label);
    wrapper.append(control);
    return wrapper;
  }
  mode.value=config.mode;
  form.append(field("Meetbron",mode));
  const inputs={};
  function fields(list){
    const group=element("div");
    for(const [key,label,type,placeholder] of list){
      const input=element("input");
      input.type=type;
      input.value=config[key]||"";
      input.placeholder=placeholder||"";
      input.maxLength=512;
      if(type==="password")input.autocomplete="new-password";
      inputs[key]=input;
      group.append(field(label,input));
    }
    form.append(group);
    return group;
  }
  const directFields=[["url","LAN-adres","url",kind==="modem"?"https://192.168.2.254":"http://192.168.1.1"],
    ["username","Gebruikersnaam","text"],["password","Wachtwoord","password","Leeg laten om het opgeslagen wachtwoord te bewaren"]];
  if(kind==="router")directFields.push(["interface","WAN-interface","text","wan"]);
  if(kind==="modem")directFields.push(["fingerprint","SHA-256-certificaatvingerafdruk (optioneel)","text",
    "Vingerafdruk uit het certificaat van de Zyxel"]);
  const direct=fields(directFields);
  const sensors=kind==="modem"?fields([["download","Downloadsensor","text","sensor.modem_bytes_received"],
    ["upload","Uploadsensor","text","sensor.modem_bytes_sent"]]):null;
  if(sensors){
    const discover=element("button","WAN-sensoren zoeken");
    discover.type="button";
    const suggestions=element("div");
    const result=element("p");
    result.setAttribute("role","status");
    sensors.append(discover,result,suggestions);
    discover.addEventListener("click",async()=>{
      discover.disabled=true;
      suggestions.replaceChildren();
      result.textContent="Home Assistant-sensoren zoeken…";
      try{
        const response=await fetch("api/network/collector-action",{method:"POST",
          headers:{"X-CC-Network":"discover-sensors"},signal:AbortSignal.timeout(15000)});
        if(response.status===429){result.textContent="Wacht een minuut voordat je opnieuw zoekt.";return;}
        if(!response.ok)throw Error();
        const data=await response.json();
        if(data.status!=="reported"){result.textContent="Sensorlijst niet beschikbaar. Vul de sensor-ID’s handmatig in.";return;}
        result.textContent="Mogelijke cumulatieve WAN-tellers. Controleer de richting en meetbron voordat je opslaat.";
        for(const [direction,key,label] of [["rx","download","Download"],["tx","upload","Upload"]]){
          const rows=Array.isArray(data[direction])?data[direction]:[];
          if(!rows.length){suggestions.append(element("p","Geen passende "+label.toLowerCase()+"sensor gevonden."));continue;}
          const select=element("select");
          const placeholder=element("option","Kies een "+label.toLowerCase()+"sensor…");
          placeholder.value="";select.append(placeholder);
          for(const row of rows){
            const option=element("option",row.entity+" · "+row.unit+(row.status==="reported"?"":" · tijdelijk niet beschikbaar"));
            option.value=row.entity;select.append(option);
          }
          select.addEventListener("change",()=>{if(select.value)inputs[key].value=select.value;});
          suggestions.append(field(label+"suggesties",select));
        }
      }catch{result.textContent="Sensoren zoeken mislukt; handmatige invoer blijft mogelijk.";}
      finally{discover.disabled=false;}
    });
  }
  const note=element("p");
  const save=element("button","Instellingen opslaan");
  save.type="submit";
  const test=element("button","Zyxel-verbinding testen");
  test.type="button";
  const message=element("p");
  message.setAttribute("role","status");
  let busy=false;
  function visibility(){
    direct.hidden=mode.value!=="direct";
    if(sensors)sensors.hidden=mode.value!=="sensors";
    save.disabled=busy||mode.value==="environment";
    test.hidden=kind!=="modem"||mode.value!=="direct";
    test.disabled=busy;
    mode.disabled=busy;
    note.textContent=mode.value==="direct"&&kind==="modem"?
      "Gebruik de SHA-256-vingerafdruk als de Zyxel een eigen certificaat heeft. Laat het veld leeg voor standaard HTTPS-controle.":mode.value==="sensors"?
      "Kies twee oplopende datatellers, bijvoorbeeld in B of GB. De waarden en eventuele leesfouten staan op de netwerkpagina.":"";
    note.hidden=!note.textContent;
  }
  mode.addEventListener("change",visibility);
  visibility();
  form.append(note,test,save,message);
  test.addEventListener("click",async()=>{
    const data={mode:"direct"};
    for(const [key] of directFields)data[key]=inputs[key].value;
    busy=true;
    visibility();
    message.textContent="Zyxel uitlezen…";
    try{
      const response=await fetch(endpoint,{method:"POST",
        headers:{"X-CC-Network":"test","Content-Type":"application/json"},
        body:JSON.stringify(data),signal:AbortSignal.timeout(60000)});
      if(!response.ok)throw Error();
      const result=await response.json();
      message.textContent=result.status==="reported"?
        result.interfaces.map(row=>`${row.name}: download ${formatBytes(row.rx)}, upload ${formatBytes(row.tx)}`).join(" · "):
        result.reason||"De modem gaf geen bruikbare tellers.";
    }catch{message.textContent="Verbindingstest mislukt. Probeer het opnieuw.";}
    finally{busy=false;visibility();}
  });
  form.addEventListener("submit",async event=>{
    event.preventDefault();
    if(busy)return;
    const data={mode:mode.value};
    if(data.mode==="environment")return;
    if(data.mode==="direct"){
      for(const key of directFields.map(([key])=>key))data[key]=inputs[key].value;
      if(kind==="router"&&!data.interface)data.interface="wan";
    }else if(data.mode==="sensors"){
      data.download=inputs.download.value;
      data.upload=inputs.upload.value;
    }
    busy=true;
    visibility();
    message.textContent="Instellingen opslaan…";
    try{
      const response=await fetch(endpoint,{method:"POST",headers:{"X-CC-Network":"save","Content-Type":"application/json"},
        body:JSON.stringify(data),signal:AbortSignal.timeout(6000)});
      if(!response.ok)throw Error();
      message.textContent=kind==="modem"?"Opgeslagen. Een nieuwe modemmeting is aangevraagd.":"Opgeslagen. Nieuwe meting binnen één minuut.";
    }catch{message.textContent="Opslaan mislukt. Controleer het LAN-adres en de ingevulde velden.";}
    finally{inputs.password.value="";busy=false;visibility();}
  });
  settings.append(form);
}

function bandwidthIngress(){
  return getJSON("api/bandwidth/source").then(data=>
    /^\/api\/hassio_ingress\/[A-Za-z0-9_-]{16,128}$/.test(data?.path||"")?data.path:null).catch(()=>null);
}

function networkLink(label, route){
  const link=element("a",label);
  link.href="#"+route;
  return link;
}

function networkPanel(parent,title){
  const panel=element("article");
  panel.className="network-panel";
  panel.append(element("h2",title));
  parent.append(panel);
  return panel;
}

async function loadNetworkSettings(section){
  const shortcuts=element("div");
  shortcuts.className="network-controls module-toolbar";
  shortcuts.append(networkLink("Netwerk & apparaten","network"),networkLink("Migratie","migration"));
  section.append(shortcuts,element("h2","Netwerkinstellingen"));
  connectionEditor(section,"router","OpenWrt-router instellen");
  connectionEditor(section,"modem","Modem instellen");
  const panel=networkPanel(section,"NextDNS instellen");
  getJSON("api/network").then(({preferences})=>{
    if(!section.isConnected||!preferences?.budget)return;
    const budget=preferences.budget;
    const saved=networkPanel(section,"Opgeslagen verkeersvoorkeuren");
    saved.append(element("p","Budgetbron "+budget.source+" · Waarschuwing "+budget.warn_percent+"% · Resetdag "+budget.reset_day),
      element("p",budget.scope),element("p","Openstaande migratievoorkeuren "+(preferences.pending_preferences?.length??0)));
  }).catch(()=>{});

  const config=await getJSON("api/network/dns/settings").catch(()=>null);
  if(!panel.isConnected)return;
  if(!config){
    panel.append(element("p","NextDNS settings unavailable."));
    return;
  }
  const profile=element("input");profile.type="password";profile.placeholder="NextDNS profile ID";profile.setAttribute("aria-label","NextDNS profile ID");
  const primary=element("input");primary.value=config.ipv4_primary||"";primary.placeholder="Primary IPv4";primary.setAttribute("aria-label","Primary IPv4");
  const secondary=element("input");secondary.value=config.ipv4_secondary||"";secondary.placeholder="Secondary IPv4";secondary.setAttribute("aria-label","Secondary IPv4");
  const testIpv6=element("input");
  testIpv6.type="checkbox";testIpv6.checked=config.test_ipv6!==false;
  const ipv6Label=element("label");ipv6Label.className="nextdns-ipv6-setting";
  ipv6Label.append(testIpv6,document.createTextNode("IPv6 testen"));
  let configured=config.configured;
  const save=element("button","Save NextDNS settings"),disable=element("button","Disable NextDNS checks"),message=element("p",configured?"Geconfigureerd. Vul het profiel-ID alleen in om het te wijzigen.":"Niet ingesteld");
  save.type=disable.type="button";
  async function update(enabled){
    if(enabled&&!configured&&!profile.value){message.textContent="Enter profile ID.";return;}
    if(!enabled&&!window.confirm("Disable direct NextDNS probes?"))return;
    save.disabled=disable.disabled=true;
    try{
      const data={ipv4_primary:primary.value,ipv4_secondary:secondary.value,test_ipv6:testIpv6.checked};
      if(!enabled||profile.value)data.profile=enabled?profile.value:"";
      const response=await fetch("api/network/dns/settings",{method:"POST",headers:{"Content-Type":"application/octet-stream","X-CC-Migration":"dns-save"},body:JSON.stringify(data)});
      if(!response.ok)throw Error();
      configured=(await response.json()).configured;
      message.textContent="Opgeslagen. De volgende meting volgt binnen vijf minuten.";
    }catch{message.textContent="Invalid settings or save failed.";}
    finally{profile.value="";save.disabled=disable.disabled=false;}
  }
  save.addEventListener("click",()=>update(true));disable.addEventListener("click",()=>update(false));
  const fields=element("div");
  fields.append(profile,primary,secondary);
  const actions=element("div");
  actions.append(save,disable);
  const form=element("div");
  form.className="connection-form";
  message.setAttribute("role","status");
  form.append(fields,ipv6Label,actions,message);
  panel.append(form);
}

async function loadNetworkDevices(panel){
  const controls=element("div");
  controls.className="network-controls";
  const date=element("input");
  date.type="date";date.value=trafficDate();date.setAttribute("aria-label","Datum apparaatverkeer");
  const filter=element("input");
  filter.type="search";filter.placeholder="Zoek op naam of netwerk-ID";
  filter.setAttribute("aria-label","Apparaten zoeken");
  const sort=element("select");
  sort.setAttribute("aria-label","Apparaten sorteren");
  for(const [value,label] of [["traffic","Meeste verkeer"],["name","Naam A–Z"]]){
    const choice=element("option",label);choice.value=value;sort.append(choice);
  }
  controls.append(date,filter,sort);
  const state=element("p");
  state.setAttribute("role","status");
  const output=element("div");
  panel.append(controls,state,output);
  let generation=0, rows=[], source="";
  function render(){
    output.replaceChildren();
    const query=filter.value.trim().toLocaleLowerCase();
    const visible=rows.filter(row=>[row.label,row.source].some(value=>String(value??"").toLocaleLowerCase().includes(query)));
    if(sort.value==="name")visible.sort((a,b)=>String(a.label||a.source).localeCompare(String(b.label||b.source)));
    else visible.sort((a,b)=>(b.rx??0)+(b.tx??0)-(a.rx??0)-(a.tx??0));
    if(!rows.length)return;
    state.textContent=visible.length+" van "+rows.length+" waargenomen apparaten · "+source;
    if(!visible.length){output.append(element("p","Geen apparaten gevonden met dit filter."));return;}
    const table=makeTable(["Apparaat","Netwerk-ID","Download","Upload","Totaal"]);
    for(const row of visible)addRow(table.rows,[row.label||row.source,row.source,trafficBytes(row.rx),trafficBytes(row.tx),
      trafficBytes(Number.isFinite(row.rx)&&Number.isFinite(row.tx)?row.rx+row.tx:null)]);
    output.append(table.wrapper);
  }
  async function load(){
    const current=++generation;
    rows=[];output.replaceChildren();
    if(!date.value){state.textContent="Kies een datum.";return;}
    state.textContent="Apparaatverkeer laden…";
    const params=new URLSearchParams({kind:"device",mode:"native",period:"day",date:date.value});
    const report=await getJSON("api/bandwidth/report?"+params,AbortSignal.timeout(6000)).catch(()=>null);
    if(!panel.isConnected||current!==generation)return;
    rows=Array.isArray(report?.rows)?report.rows:[];
    source="Live OpenWrt-metingen";
    if(!rows.length){
      state.textContent=report?.collector_active?"Geen apparaatverkeer gemeten op deze datum.":
        "OpenWrt meldt geen apparaattellers. Controleer Bandwidth Monitor in de router.";
      return;
    }
    render();
  }
  filter.addEventListener("input",render);
  sort.addEventListener("change",render);
  date.addEventListener("change",load);
  await load();
}

async function loadNetwork(section){
  const links=element("div");
  links.className="network-controls";
  links.append(networkLink("Netwerkinstellingen","network-settings"),networkLink("Netwerkgezondheid","health"));
  section.append(links);
  const summary=element("div");
  summary.className="network-summary";
  section.append(summary);
  const measurements=element("div");
  measurements.className="network-measurements";
  section.append(measurements);
  const traffic=networkPanel(measurements,"WAN-verkeer");
  const diagnostics=networkPanel(measurements,"DNS-metingen");
  const devices=networkPanel(section,"Waargenomen apparaten");
  devices.append(element("p","Apparaten met gemeten verkeer op de gekozen datum."));
  loadNetworkDevices(devices);
  const loading=element("p","Netwerkmetingen laden…");
  loading.setAttribute("role","status");
  summary.append(loading);
  const [data,router,modem,dns]=await Promise.all(
    ["api/network","api/network/router","api/network/zyxel","api/network/dns"].map(path=>getJSON(path).catch(()=>null))
  );
  if(!section.isConnected)return;
  loading.remove();
  for(const [label,value] of [["OpenWrt-router",router],["Modem",modem],["NextDNS",dns]]){
    const card=networkPanel(summary,label);
    const labels={reported:"Metingen beschikbaar",partial:"Gedeeltelijke metingen",not_configured:"Niet ingesteld",
      invalid_configuration:"Configuratie ongeldig",not_connected:"Niet verbonden",dependency_missing:"Afhankelijkheid ontbreekt"};
    const indicator=status({status:value?.status||"unavailable"});
    indicator.textContent=labels[value?.status]||"Niet beschikbaar";
    card.append(indicator);
    const timestamp=Date.parse(value?.checked_at);
    if(Number.isFinite(timestamp))card.append(element("p","Gemeten op "+new Date(timestamp).toLocaleString()));
    if(label==="OpenWrt-router"&&value?.status!=="reported"){
      if(value?.reason)card.append(element("p",{
        access_denied:({
          login:"OpenWrt weigert de aanmelding. Controleer het opgeslagen routeraccount.",
          wan_interface:"OpenWrt weigert leestoegang tot de WAN-interface.",
          wan_device:"OpenWrt weigert leestoegang tot de WAN-tellers."
        }[value.access_stage]||"OpenWrt weigert toegang."),
        timeout:"OpenWrt is niet bereikbaar.",
        http_error:"OpenWrt geeft een HTTP-fout. Zie de app-logboeken.",
        invalid_session:"OpenWrt geeft geen bruikbare sessie terug.",
        interface_down:"De ingestelde WAN-interface is niet actief.",
        invalid_counters:"De WAN-interface levert geen bruikbare tellers.",
        method_missing:"De gevraagde OpenWrt RPC-methode is niet beschikbaar.",
        invalid_response:"WAN-tellers konden niet worden gelezen."
      }[value.reason]||""));
      card.append(networkLink("OpenWrt-instellingen","network-settings"));
    }
    if(label==="OpenWrt-router"&&value?.device_diagnostics){
      const d=value.device_diagnostics;
      const descriptions={reported:"Apparaattellers beschikbaar",no_devices:"Geen apparaattellers ontvangen",
        not_configured:"Apparaatmeting niet ingesteld",invalid_configuration:"Configuratie ongeldig"};
      card.append(element("p","Bandwidth Monitor: "+(descriptions[d.status]||"Apparaatmeting niet beschikbaar")));
      if(d.reason)card.append(element("p",({
        access_denied:"Toegang tot de Bandwidth Monitor geweigerd. Controleer het routeraccount en de leesrechten.",
        method_missing:"De Bandwidth Monitor-aanroep ontbreekt. Controleer de LuCI-pakketten.",
        no_period:"Geen boekhoudperiode gevonden. Controleer nlbwmon.",
        invalid_counters:"Ongeldige of onvolledige apparaattellers; nieuwe opslag overgeslagen.",
        history_write:"Apparaatverkeer kon niet worden opgeslagen.",
        timeout:"Bandwidth Monitor reageert niet.",
        invalid_response:"Ongeldig antwoord van Bandwidth Monitor."
      }[d.reason]||"Bandwidth Monitor-fout")+(d.access_stage?" ("+d.access_stage+")":"")));
      const last=Date.parse(d.last_recorded);
      card.append(element("p",Number.isFinite(last)?"Laatste opgeslagen apparaatsample "+new Date(last).toLocaleString():"Nog geen apparaatsample opgeslagen in deze monitorsessie"));
      if(d.period)card.append(element("p","Boekhoudperiode: "+d.period));
    }
    if(label==="OpenWrt-router"&&value?.status==="reported"){
      card.append(element("p","Cumulatieve WAN-tellers"),element("p","Download "+trafficBytes(value.rx)+" · Upload "+trafficBytes(value.tx)));
    }
    if(label==="Modem"&&value?.sensors){
      for(const [direction,label] of [["rx","Download"],["tx","Upload"]]){
        const sensor=value.sensors[direction];
        if(!sensor)continue;
        card.append(element("p",label+" · "+sensor.entity));
        if(sensor.reason)card.append(element("p",sensor.reason));
        const last=Date.parse(sensor.last_success);
        card.append(element("p",Number.isFinite(last)?"Laatste succesvolle meting "+new Date(last).toLocaleString():"Nog geen succesvolle meting"));
      }
    }
    if(label==="Modem"&&Object.keys(value?.sensor_errors||{}).length){
      const errors=value.sensor_errors;
      card.append(element("p",errors.rx&&errors.tx?"Beide tellers zijn niet beschikbaar.":
        errors.rx?"Downloadteller niet beschikbaar.":"Uploadteller niet beschikbaar."),
        networkLink("Modeminstellingen openen","network-settings"));
    }
    if(label==="Modem"&&value?.reason){
      card.append(element("p",value.reason),networkLink("Modeminstellingen openen","network-settings"));
    }
    if(label==="Modem"&&value?.interfaces?.length){
      card.append(element("p","Cumulatieve tellers per interface"));
      const table=makeTable(["Interface","Download","Upload"]);
      for(const row of value.interfaces)addRow(table.rows,[row.name,trafficBytes(row.rx),trafficBytes(row.tx)]);
      card.append(table.wrapper);
    }
  }
  const periods=element("select");
  periods.setAttribute("aria-label","Periode WAN-verkeer");
  for(const [key,label] of trafficPeriods){
    const option=element("option",label);option.value=key;periods.append(option);
  }
  const totals=element("div");
  const date=element("input");
  const today=trafficDate();
  date.type="date";date.value=today;date.setAttribute("aria-label","Datum WAN-verkeer");
  const controls=element("div");
  controls.className="network-controls";
  controls.append(periods,date);
  traffic.append(controls,totals);
  let generation=0;
  async function showTraffic(){
    const token=++generation;
    const period=periods.value, day=date.value;
    if(!day){totals.replaceChildren(element("p","Kies een datum."));return;}
    totals.replaceChildren(element("p","WAN-metingen laden…"));
    const live=day===today?(data?.traffic||[]).filter(row=>row.period===period&&(Number.isFinite(row.rx)||Number.isFinite(row.tx))):[];
    const imported=await getJSON("api/bandwidth/report?"+new URLSearchParams({kind:"compare",period,date:day})).catch(()=>null);
    if(!section.isConnected||token!==generation)return;
    const rows=[];
    for(const [key,label,series] of [["openwrt","OpenWrt",imported?.router_buckets],["modem","Upstreammodem",imported?.modem_buckets]]){
      const native=key==="openwrt"&&imported?.native_router_buckets?.length?imported.native_router_buckets:null;
      const sensor=live.find(row=>row.source===key);
      if(sensor)rows.push({...sensor,label,origin:"HA Bandwidth-sensoren"});
      if(native||(!sensor&&series?.length)){
        const buckets=native||series;
        const total=direction=>buckets.every(row=>Number.isFinite(row[direction]))?
          buckets.reduce((sum,row)=>sum+row[direction],0):null;
        if(!sensor&&series?.length)rows.push({label,rx:series.reduce((sum,row)=>sum+row.rx,0),tx:series.reduce((sum,row)=>sum+row.tx,0),origin:imported?.combined?"Historie en nieuwe metingen":"Geïmporteerde historie"});
        if(native)rows.push({label:"OpenWrt · Control Center",rx:total("rx"),tx:total("tx"),origin:"Direct gemeten verkeer"});
      }
    }
    totals.replaceChildren();
    if(rows.length){
      const table=makeTable(["Meetbron","Gegevensbron","Download","Upload"]);
      for(const row of rows)addRow(table.rows,[row.label,row.origin,trafficBytes(row.rx),trafficBytes(row.tx)]);
      totals.append(measurementChart("Download en upload per meetbron",rows,[{key:"rx",label:"Download"},{key:"tx",label:"Upload"}],trafficBytes,"bar",true),table.wrapper);
    }else{
      totals.append(element("p","Geen WAN-periodetotalen voor deze datum."));
      if(router?.status==="reported"||modem?.status==="reported")
        totals.append(element("p","De kaarten bovenaan tonen cumulatieve tellers. Control Center heeft twee geldige OpenWrt-metingen nodig voor een verkeerstoename."));
    }
    const last=imported?.last?.slice(0,10);
    if(/^\d{4}-\d{2}-\d{2}$/.test(last||"")&&last!==day){
      const button=element("button","Laatste importdatum ("+last+")");
      button.type="button";
      button.addEventListener("click",()=>{date.value=last;showTraffic();});
      totals.append(button);
    }
  }
  periods.addEventListener("change",showTraffic);
  date.addEventListener("change",showTraffic);
  showTraffic();
  const results=dns?.results||[];
  if(!results.length){diagnostics.append(element("p","Geen DNS-metingen beschikbaar."));return;}
  const table=makeTable(["Methode","Antwoorden","Gemiddelde","Jitter"]);
  const milliseconds=value=>Number.isFinite(value)?trafficNumber.format(value)+" ms":"—";
  for(const row of results)addRow(table.rows,[row.method,String(row.received??"—")+" / "+String(row.sent??"—"),milliseconds(row.avg_ms),milliseconds(row.jitter_ms)]);
  diagnostics.append(measurementChart("NextDNS-latentie en jitter",results.map(row=>({...row,label:row.method})),
    [{key:"avg_ms",label:"Latentie"},{key:"jitter_ms",label:"Jitter"}],milliseconds,"bar",true),table.wrapper);
}

async function loadHealth(section){
  const checks=await Promise.allSettled(["api/network/dns","api/network/router","api/network/zyxel"].map(path=>getJSON(path)));
  if(!section.isConnected)return;
  const [dns,router,modem]=checks.map(r=>r.status==="fulfilled"?r.value:null);
  const table=makeTable(["Check","Result","Checked at"]);
  for(const [name,value] of [["NextDNS",dns],["OpenWrt",router],["Zyxel",modem]])addRow(table.rows,[name,statusText(value?.status),value?.checked_at||"Unavailable"]);
  moduleMetrics(section,[["Collectors reporting",checks.filter(item=>item.value?.status==="reported").length+" / "+checks.length],
    ["NextDNS responses",(dns?.results||[]).length?dns.results.length+" methods":"Unavailable"]]);
  section.append(element("h2","Network health"),table.wrapper);
  const rows=(dns?.results||[]).map(r=>({...r,label:r.method,loss:Number.isFinite(r.sent)&&Number.isFinite(r.received)&&r.sent>0&&r.received>=0&&r.received<=r.sent?100*(r.sent-r.received)/r.sent:null}));
  section.append(measurementChart("NextDNS latency and jitter",rows,[{key:"avg_ms",label:"Latency"},{key:"jitter_ms",label:"Jitter"}],v=>v.toFixed(1)+" ms","bar",true),measurementChart("DNS unanswered queries",rows,[{key:"loss",label:"Unanswered"}],v=>v.toFixed(0)+"%","bar",true));
  const detail=makeTable(["Method","Replies","Latency","Jitter"]);
  for(const r of rows)addRow(detail.rows,[r.method,String(r.received??"—")+" / "+String(r.sent??"—"),r.avg_ms==null?"Unavailable":r.avg_ms+" ms",r.jitter_ms==null?"Unavailable":r.jitter_ms+" ms"]);
  section.append(detail.wrapper,element("p","DNS unanswered queries are separate from ICMP packet loss."));
  const history=await getJSON("api/network/health-history").catch(()=>null);
  if(!section.isConnected)return;
  if(history?.status!=="reported"){
    section.append(element("p","Saved network health history is unavailable."));
  }else{
    const latest=history.samples.filter(row=>row.source==="NextDNS"&&row.results.some(result=>result.method==="doh")).reverse();
    const points=latest.map(row=>{
      const doh=row.results.find(result=>result.method==="doh");
      return {label:new Date(row.checked_at).toLocaleTimeString(),avg_ms:doh.avg_ms,jitter_ms:doh.jitter_ms};
    });
    section.append(measurementChart("NextDNS HTTPS history",points,[{key:"avg_ms",label:"Latency"},{key:"jitter_ms",label:"Jitter"}],v=>v.toFixed(1)+" ms","line",true));
  }
  section.append(networkLink("NextDNS instellen","network-settings"));
}
async function loadIncidents(section){
  const data=await getJSON("api/incidents").catch(()=>null);
  if(!section.isConnected)return;
  section.append(element("h2","Current collector diagnostics"),element("p","Collector status and observed changes."));
  if(!data){section.append(element("p","Diagnostics unavailable."));return;}
  const traffic=await getJSON("api/bandwidth/diagnostics.json").catch(()=>null);
  if(!section.isConnected)return;
  section.append(element("h3","Verkeershistorie en opslag"));
  if(traffic){
    const history=makeTable(["Meetpunt","Opslagstatus","Laatste opgeslagen uur","Rijen vandaag","Uren vandaag"]);
    const labels={recent:"Recent",archived:"Historie",stale:"Verouderd",empty:"Nog geen metingen",
      missing:"Ontbreekt",read_error:"Leesfout",invalid_format:"Onbekend formaat",invalid_time:"Ongeldige tijd"};
    for(const row of traffic.entries||[])addRow(history.rows,[row.source,labels[row.status]||statusText(row.status),
      row.last_hour||"—",String(row.rows_today??"—"),String(row.hours_today??"—")]);
    if(traffic.wan_persistence==="storage_error")section.append(element("p","OpenWrt is bereikbaar, maar verkeer opslaan is mislukt."));
    if(traffic.modem_persistence==="storage_error")section.append(element("p","Modem is bereikbaar, maar verkeer opslaan is mislukt."));
    if(traffic.modem_persistence==="incomplete_sample")section.append(element("p","Modemmeting is onvolledig; geen verkeer opgeslagen."));
    const download=element("a","Diagnostiek downloaden (JSON)");
    download.href="api/bandwidth/diagnostics.json";
    section.append(history.wrapper,download);
  }else section.append(element("p","Verkeersdiagnostiek niet beschikbaar."));

  const refresh=element("button","OpenWrt en modem opnieuw meten");
  const refreshResult=element("p");
  refreshResult.setAttribute("role","status");
  refresh.addEventListener("click",async()=>{
    refresh.disabled=true;
    try{
      const response=await fetch("api/network/collector-action",{method:"POST",
        headers:{"X-CC-Network":"refresh"},signal:AbortSignal.timeout(10000)});
      refreshResult.textContent=response.status===202?"Nieuwe meting aangevraagd. Open deze pagina opnieuw voor het resultaat.":
        response.status===429?"Wacht een minuut voordat je opnieuw meet.":"Meting aanvragen mislukt.";
    }catch{refreshResult.textContent="Meting aanvragen mislukt.";}
    finally{refresh.disabled=false;}
  });
  section.append(refresh,refreshResult);
  if(data.bandwidth_import_active&&data.entries.some(row=>
    ["Bandwidth","Network"].includes(row.source)&&row.status==="unavailable")){
    section.append(element("p","De geïmporteerde verkeershistorie is actief. Live HA Bandwidth-sensoren leveren momenteel geen metingen."),
      networkLink("Verkeershistorie bekijken","bandwidth"));
  }
  moduleMetrics(section,[["Collectors",data.entries.length],
    ["Need attention",data.entries.filter(row=>row.status!=="reported").length],
    ["Saved changes",data.history?.samples?.length??"Unavailable"]]);
  const filter=element("select");filter.setAttribute("aria-label","Filter diagnostic status");
  for(const [key,label] of [["all","All"],["attention","Needs attention"]]){const o=element("option",label);o.value=key;filter.append(o);}
  const source=element("select");
  source.setAttribute("aria-label","Filter diagnostic source");
  const samples=data.history?.samples||[];
  const names=[...new Set([...data.entries,...samples].map(row=>row.source))].sort();
  for(const name of ["",...names]){
    const option=element("option",name||"All collectors");
    option.value=name;
    source.append(option);
  }
  const panel=element("div");
  const timeline=element("div");
  function render(){
    const matches=row=>(!source.value||source.value===row.source)&&
      (filter.value!=="attention"||row.status!=="reported");
    const details=row=>[row.reason,row.access_stage,row.protocol,row.code].filter(x=>x!==null&&x!==undefined&&x!=="").join(" · ")||"—";
    const current=makeTable(["Source","Status","Diagnostic","Checked at"]);
    for(const row of data.entries.filter(matches))addRow(current.rows,[row.source,statusText(row.status),details(row),Number.isFinite(Date.parse(row.checked_at))?new Date(row.checked_at).toLocaleString():"—"]);
    panel.replaceChildren(current.rows.children.length?current.wrapper:element("p","No collectors match the filters."));
    const history=makeTable(["Source","New status","Diagnostic","Time"]);
    for(const row of samples.filter(matches))addRow(history.rows,[row.source,statusText(row.status),details(row),new Date(row.checked_at).toLocaleString()]);
    timeline.replaceChildren(history.rows.children.length?history.wrapper:element("p",samples.length?
      "No saved changes match the filters.":data.history?.status==="reported"?"No observed changes yet.":"Saved status history is unavailable."));
  }
  filter.addEventListener("change",render);
  source.addEventListener("change",render);
  section.append(filter,source,panel,element("h3","Recent collector status changes"),timeline);
  render();
}

const icons = {dashboard:"▦",network:"◎","network-settings":"⚙",bandwidth:"⇅",security:"◇",performance:"↗",storage:"▤",backups:"◫",health:"♡",incidents:"≡",migration:"⚙"};
const networkSettingsPage={key:"network-settings",label:"Instellingen"};
const moduleLinks={
  bandwidth:[["Network & devices","network"]],
  security:[["Logs & incidents","incidents"]],
  performance:[["Storage & SMART","storage"]],
  storage:[["Performance","performance"],["Backups","backups"]],
  backups:[["Storage & SMART","storage"]],
  health:[["Network & devices","network"],["Logs & incidents","incidents"]],
  incidents:[["Health center","health"],["Security checks","security"]],
  migration:[["Instellingen","network-settings"],["Backups","backups"]]
};
const loaders = {health:loadHealth,incidents:loadIncidents,network:loadNetwork,"network-settings":loadNetworkSettings,migration:loadMigration,performance:loadPerformance,security:loadSecurity,bandwidth:loadBandwidth,backups:loadBackups,storage:section=>{loadStorage(section);loadSmart(section);}};
let inventory = [], active = "", routeGeneration = 0;
const sidebar = document.getElementById("sidebar");
const toggle = document.getElementById("menu-toggle");
const compactMenu=matchMedia("(max-width:760px)");
const backdrop=document.getElementById("menu-backdrop");
function setMenu(open){
  sidebar.classList.toggle("open",compactMenu.matches&&open);
  document.body.classList.toggle("sidebar-collapsed",!compactMenu.matches&&!open);
  toggle.setAttribute("aria-expanded",String(open));
  backdrop.hidden=!compactMenu.matches||!open;
}
function closeMenu(){if(compactMenu.matches)setMenu(false);}
setMenu(!compactMenu.matches);
compactMenu.addEventListener("change",()=>setMenu(!compactMenu.matches));
toggle.addEventListener("click",()=>setMenu(toggle.getAttribute("aria-expanded")!=="true"));
backdrop.addEventListener("click",()=>{closeMenu();toggle.focus();});
document.addEventListener("keydown",event=>{
  if(event.key==="Escape"&&compactMenu.matches&&sidebar.classList.contains("open")){
    closeMenu();toggle.focus();
  }
});
function icon(key){const node=element("span",icons[key]||"•");node.className="nav-icon";node.setAttribute("aria-hidden","true");return node;}
function status(module){const node=element("span",statusText(module.status));node.className="status";node.dataset.state=module.status;return node;}
function moduleLink(module){const link=element("a");link.href="#"+module.key;link.append(icon(module.key),element("span",module.label));return link;}
function dashboardPerformance(body, current, samples) {
  const metrics=[["cpu","CPU",current?.cpu],["ram","RAM",current?.ram?.percent],["swap","Swap",current?.swap?.percent]];
  const meters=element("div");
  meters.className="dashboard-meters";
  for(const [,label,value] of metrics){
    const row=element("div");
    const header=element("div");
    header.append(element("span",label),element("strong",Number.isFinite(value)?formatPercent(value):"—"));
    row.append(header);
    if(Number.isFinite(value)){
      const meter=element("meter");
      meter.min=0;
      meter.max=100;
      meter.value=value;
      meter.setAttribute("aria-label",label+"-belasting");
      row.append(meter);
    }
    meters.append(row);
  }
  const timed=samples.map(row=>({...row,stamp:Date.parse(row.checked_at)}))
    .filter(row=>Number.isFinite(row.stamp)).sort((a,b)=>a.stamp-b.stamp);
  body.replaceChildren(meters);
  if(!timed.length){
    body.append(element("p","Nog geen prestatiehistorie."));
    return;
  }
  const controls=element("div");
  controls.className="dashboard-chart-controls";
  const metric=element("select");
  metric.setAttribute("aria-label","Prestatiemeting");
  const period=element("select");
  period.setAttribute("aria-label","Prestatieperiode");
  for(const [select,options] of [[metric,metrics],[period,[[1,"Laatste uur"],[24,"Laatste 24 uur"],[168,"Laatste 7 dagen"]]]]){
    for(const [key,label] of options){
      const option=element("option",label);
      option.value=key;
      select.append(option);
    }
  }
  const plot=element("div");
  function draw(){
    const hours=Number(period.value);
    const step=(hours===1?5:hours===24?60:360)*60000;
    const count=hours*3600000/step;
    const end=Math.floor(timed.at(-1).stamp/step)*step;
    const bins=new Map(timed.map(row=>[Math.floor(row.stamp/step)*step,row]));
    const clock=new Intl.DateTimeFormat("nl-NL",hours===168?{weekday:"short",hour:"2-digit"}:{hour:"2-digit",minute:"2-digit"});
    const rows=Array.from({length:count},(_,index)=>{
      const stamp=end-(count-1-index)*step;
      return {...bins.get(stamp),label:clock.format(stamp)};
    });
    const [key,label]=metrics.find(([name])=>name===metric.value);
    plot.replaceChildren(measurementChart(label+"-historie",rows,[{key,label}],formatPercent,"line",true,100));
  }
  controls.append(metric,period);
  metric.addEventListener("change",draw);
  period.addEventListener("change",draw);
  body.append(controls,plot);
  draw();
}

function dashboardOverview(target) {
  const overview=element("div");
  overview.className="dashboard-overview";
  const blocks={};
  const cards={};
  const toolbar=element("div");
  toolbar.className="dashboard-toolbar";
  const views=element("div");
  views.className="dashboard-views";
  views.setAttribute("role","group");
  views.setAttribute("aria-label","Dashboardweergave");
  const groups=[["Alles",null],["Netwerk",["bandwidth","network"]],
    ["Systeem",["performance","storage"]],["Beheer",["security","backups","incidents"]]];
  const buttons=groups.map(([label,keys])=>{
    const button=element("button",label);
    button.type="button";
    button.setAttribute("aria-pressed",String(keys===null));
    button.addEventListener("click",()=>{
      for(const peer of buttons)peer.setAttribute("aria-pressed",String(peer===button));
      for(const [key,card] of Object.entries(cards))card.hidden=Boolean(keys&&!keys.includes(key));
    });
    return button;
  });
  const date=element("time");
  const now=new Date();
  date.dateTime=now.toISOString();
  date.textContent=new Intl.DateTimeFormat("nl-NL",{weekday:"long",day:"numeric",month:"long"}).format(now);
  views.append(...buttons);
  toolbar.append(views,date);
  const highlights=element("div");
  highlights.className="dashboard-highlights";
  const indicators={};
  for(const [key,label] of [["security","Kritiek en hoog"],["network","Actieve meetbronnen"],
    ["performance","CPU-belasting"],["backups","Laatste back-up"]]){
    const link=element("a");
    link.href="#"+key;
    link.className="dashboard-highlight";
    link.dataset.metric=key;
    const value=element("strong","—");
    const detail=element("small","Laden…");
    const title=element("span",label);
    const badge=element("span");
    badge.className="dashboard-highlight-icon";
    badge.append(icon(key));
    link.append(badge,title,value,detail);
    highlights.append(link);
    indicators[key]=[value,detail];
  }
  target.append(toolbar,highlights);
  function indicator(key,value,detail){
    if(!indicators[key])return;
    indicators[key][0].textContent=value;
    indicators[key][1].textContent=detail;
  }
  for(const [key,title,linkLabel] of [["security","Beveiliging","Bevindingen bekijken"],
    ["network","Netwerkgezondheid","Netwerk openen"],["performance","Systeemprestaties","Prestaties openen"],
    ["storage","Opslag","Opslag openen"],["backups","Back-ups","Back-ups openen"],
    ["incidents","Meetbronnen","Logboek openen"]]){
    const card=element("article");
    card.className="dashboard-overview-card";
    const heading=element("h2",title);
    const link=element("a",linkLabel);
    link.href="#"+key;
    link.className="dashboard-chart-link";
    const header=element("div");
    header.className="dashboard-overview-heading";
    header.append(heading,link);
    const body=element("div");
    body.append(element("p","Metingen laden…"));
    card.append(header,body);
    overview.append(card);
    blocks[key]=body;
    cards[key]=card;
    card.dataset.module=key;
  }
  target.append(overview);
  function evidence(key,collect){
    collect().catch(()=>{
      if(!overview.isConnected)return;
      blocks[key].replaceChildren(element("p","Metingen niet beschikbaar."));
      indicator(key,"—","Geen metingen");
    });
  }
  const whole=new Intl.NumberFormat("nl-NL");
  function headline(body,value,label){
    const number=element("strong",value);
    number.className="dashboard-number";
    body.replaceChildren(number,element("p",label));
  }
  evidence("security",async()=>{
    const report=await getJSON("api/security/cves");
    if(!overview.isConnected)return;
    const verified=report.apps.filter(app=>app.running_identity==="matched"&&app.counts);
    const levels=[["critical","Kritiek"],["high","Hoog"],["medium","Middel"],["low","Laag"],["unknown","Onbekend"]];
    const totals=levels.map(([key,label])=>({label,count:verified.reduce((sum,app)=>sum+(app.counts[key]||0),0)}));
    headline(blocks.security,verified.length?whole.format(totals.reduce((sum,row)=>sum+row.count,0)):"—",
      verified.length+" van "+report.apps.length+" apps met gekoppelde scan");
    indicator("security",verified.length?whole.format(totals[0].count+totals[1].count):"—",
      verified.length?verified.length+" gekoppelde apps":"Geen gekoppelde scan");
    if(verified.length)blocks.security.append(measurementChart("Bevindingen per ernst",totals,[{key:"count",label:"Bevindingen"}],value=>whole.format(value),"bar",true));
  });
  evidence("network",async()=>{
    const paths=[["NextDNS","api/network/dns"],["OpenWrt","api/network/router"],["Zyxel","api/network/zyxel"]];
    const checks=await Promise.all(paths.map(async ([name,path])=>[name,await getJSON(path).catch(()=>null)]));
    if(!overview.isConnected)return;
    const healthy=checks.filter(([,row])=>row?.status==="reported").length;
    indicator("network",checks.some(([,row])=>row) ? healthy+" / "+checks.length : "—","NextDNS · OpenWrt · modem");
    headline(blocks.network,healthy+" / "+checks.length,"Meetbronnen met volledige metingen");
    const states=element("ul");
    states.className="dashboard-sources";
    const labels={reported:"Actief",partial:"Gedeeltelijk",not_configured:"Niet ingesteld",unavailable:"Onbereikbaar",dependency_missing:"Afhankelijkheid ontbreekt"};
    for(const [name,row] of checks){
      const item=element("li",name);
      const state=row?.status||"unavailable";
      const label=element("span",labels[state]||"Onbekend");
      label.dataset.state=state;
      item.append(label);
      states.append(item);
    }
    blocks.network.append(states);
    const history=await getJSON("api/network/health-history").catch(()=>null);
    if(!overview.isConnected)return;
    const samples=(history?.samples||[]).filter(row=>row.source==="NextDNS").slice().reverse().flatMap(row=>{
      const sample=row.results?.find(item=>item.method==="doh");
      return sample?[{...sample,label:new Date(row.checked_at).toLocaleTimeString("nl-NL",{hour:"2-digit",minute:"2-digit"})}]:[];
    });
    if(samples.length)blocks.network.append(measurementChart("NextDNS-latentie",samples,[{key:"avg_ms",label:"Latentie"},{key:"jitter_ms",label:"Jitter"}],value=>value.toFixed(1)+" ms","line",true));
  });
  const bandwidth=element("article");
  bandwidth.className="dashboard-traffic";
  cards.bandwidth=bandwidth;
  const header=element("div");
  header.className="dashboard-overview-heading";
  const trafficLink=element("a","Bandbreedte openen");
  trafficLink.href="#bandwidth";
  trafficLink.className="dashboard-chart-link";
  header.append(element("h2","Dataverkeer"),trafficLink);
  const trafficBody=element("div");
  bandwidth.append(header,trafficBody);
  overview.before(bandwidth);
  loadBandwidth(trafficBody, {summary:true});
  evidence("performance",async()=>{
    const [current,history]=await Promise.all([
      getJSON("api/performance").catch(()=>null),getJSON("api/performance/history").catch(()=>null),
    ]);
    if(!overview.isConnected)return;
    indicator("performance",Number.isFinite(current?.cpu)?formatPercent(current.cpu):"—",
      Number.isFinite(current?.ram?.percent)?"RAM "+formatPercent(current.ram.percent):"Geen RAM-meting");
    dashboardPerformance(blocks.performance,current,history?.samples||[]);
  });
  evidence("storage",async()=>{
    const [data,smart]=await Promise.all([getJSON("api/storage"),getJSON("api/storage/smart").catch(()=>null)]);
    if(!overview.isConnected)return;
    const measured=data.apps.filter(app=>Number.isFinite(app.reported_bytes)).sort((a,b)=>b.reported_bytes-a.reported_bytes);
    const total=measured.reduce((sum,app)=>sum+app.reported_bytes,0);
    headline(blocks.storage,measured.length?formatBytes(total):"—",measured.length+" van "+data.apps.length+" apps met opslagmetingen");
    if(measured.some(app=>app.coverage==="partial")||measured.length<data.apps.length)
      blocks.storage.append(element("p","Niet alle opslagbronnen leveren metingen."));
    if(Number.isFinite(smart?.device_count)){
      blocks.storage.append(element("p","SMART · "+whole.format(smart.device_count)+" schijven gevonden"+
        (smart.failed_devices?" · "+whole.format(smart.failed_devices)+" zonder meetwaarden":"")));
    }
    if(measured.length)blocks.storage.append(measurementChart("Grootste appopslag",measured.slice(0,5).map(app=>({
      label:app.name,bytes:app.reported_bytes,
    })),[{key:"bytes",label:"Gerapporteerd"}],formatBytes,"bar",true));
  });
  evidence("backups",async()=>{
    const data=await getJSON("api/backups");
    if(!overview.isConnected)return;
    const rows=data.backups.filter(row=>Number.isFinite(Date.parse(row.date)))
      .sort((a,b)=>Date.parse(a.date)-Date.parse(b.date));
    const latest=rows.at(-1);
    headline(blocks.backups,data.status==="unavailable"?"—":whole.format(rows.length),"Gerapporteerde back-ups");
    const lastDate=Date.parse(latest?.date);
    indicator("backups",Number.isFinite(lastDate)?new Intl.DateTimeFormat("nl-NL",{day:"numeric",month:"short"}).format(lastDate):"—",
      data.status==="unavailable"?"Back-ups niet bereikbaar":rows.length+" in Home Assistant");
    if(rows.length){
      const list=element("ul");
      list.className="dashboard-sources dashboard-collector-list";
      for(const row of rows.slice(-4).reverse()){
        const item=element("li");
        const time=element("time",new Date(row.date).toLocaleString("nl-NL",{dateStyle:"medium",timeStyle:"short"}));
        time.dateTime=new Date(row.date).toISOString();
        const kind={full:"Volledig",partial:"Gedeeltelijk"}[row.type]||"Onbekend type";
        const detail=element("span",kind+(Number.isFinite(row.size_mb)?" · "+formatBytes(row.size_mb*1024**2):""));
        item.append(time,detail);
        list.append(item);
      }
      blocks.backups.append(list);
    }
  });
  evidence("incidents",async()=>{
    const data=await getJSON("api/incidents");
    if(!overview.isConnected)return;
    const routes={Bandwidth:"bandwidth",Network:"network",NextDNS:"network",OpenWrt:"network",Zyxel:"network",
      Performance:"performance",Storage:"storage",Backups:"backups"};
    const rows=data.entries.map(row=>({
      ...row,
      historyOnly:data.bandwidth_import_active&&["Bandwidth","Network"].includes(row.source)&&row.status==="unavailable",
    }));
    const attention=rows.filter(row=>!row.historyOnly&&!["reported","not_configured","not_connected"].includes(row.status));
    const select=element("select");
    select.setAttribute("aria-label","Meetbronnen filteren");
    for(const [key,label] of [["attention","Vraagt aandacht ("+attention.length+")"],["all","Alle meetbronnen ("+rows.length+")"]]){
      const option=element("option",label);
      option.value=key;
      select.append(option);
    }
    const list=element("ul");
    list.className="dashboard-sources dashboard-collector-list";
    const empty=element("p");
    function show(){
      const entries=select.value==="all"?rows:attention;
      empty.hidden=entries.length>0;
      empty.textContent=rows.length?"Geen afwijkende statussen gemeld.":"Geen meetbronnen gerapporteerd.";
      list.replaceChildren(...entries.map(row=>{
        const item=element("li");
        const label=element("span",row.historyOnly?"Geïmporteerde historie":statusText(row.status));
        label.dataset.state=row.historyOnly?"history":row.status;
        item.append(networkLink(row.source,routes[row.source]||"incidents"),label);
        return item;
      }));
    }
    select.addEventListener("change",show);
    blocks.incidents.replaceChildren(select,list,empty);
    show();
  });
}
function renderPage(force=false){
  const key=location.hash.slice(1).replace(/^module-/,"");
  const selected=key===networkSettingsPage.key?networkSettingsPage:inventory.find(item=>item.key===key);
  const navigationKey=key==="migration"?networkSettingsPage.key:selected?.key||"dashboard";
  const next=selected?.key||"dashboard";
  if(!force&&active===next)return;
  active=next;++routeGeneration;
  const target=document.getElementById("modules");
  const nav=document.getElementById("navigation");
  for(const link of nav.querySelectorAll("a")){if(link.getAttribute("href")==="#"+navigationKey)link.setAttribute("aria-current","page");else link.removeAttribute("aria-current");}
  document.getElementById("page-title").textContent=next==="migration"?"Migratie":selected?.label||"Dashboard";
  target.replaceChildren();
  if(!selected){
    dashboardOverview(target);

  }else{
    const section=element("section");section.id="module-"+selected.key;
    if(selected.status&&!["security","migration","network","incidents","performance"].includes(next))section.append(status(selected));
    const links=moduleLinks[next];
    if(links){
      const toolbar=element("div");
      toolbar.className="network-controls module-toolbar";
      toolbar.setAttribute("role","group");
      toolbar.setAttribute("aria-label","Related pages");
      for(const [label,route] of links)toolbar.append(networkLink(label,route));
      section.append(toolbar);
    }
    target.append(section);
    if(loaders[next])loaders[next](section);
    else section.append(element("p","This module is not connected yet."));
    if(next==="performance")loadImport(target);
  }
  closeMenu();window.scrollTo(0,0);
}
async function load(){
  const target=document.getElementById("modules");
  try{
    const data=await getJSON("api/overview");inventory=data.modules;
    document.getElementById("version").textContent=data.version;
    const nav=document.getElementById("navigation");nav.replaceChildren(moduleLink({key:"dashboard",label:"Dashboard"}),...inventory.filter(item=>item.key!=="migration").map(moduleLink),moduleLink(networkSettingsPage));
    renderPage(true);
  }catch{target.textContent="Module inventory unavailable";}
}
window.addEventListener("hashchange",()=>renderPage());
document.getElementById("refresh").addEventListener("click",load);
load();
