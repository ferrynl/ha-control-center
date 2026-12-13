"use strict";
async function load(){
  const target=document.getElementById("modules"), nav=document.getElementById("navigation");
  try{
    const response=await fetch("api/overview",{cache:"no-store"});
    if(!response.ok)throw Error();
    const data=await response.json();
    document.getElementById("version").textContent=data.version;
    target.replaceChildren();nav.replaceChildren();
    for(const module of data.modules){
      const section=document.createElement("section");section.id="module-"+module.key;
      const title=document.createElement("h2");title.textContent=module.label;
      const status=document.createElement("p");status.textContent=module.status.replaceAll("_"," ");
      section.append(title,status);target.append(section);
      const link=document.createElement("a");link.href="#"+section.id;link.textContent=module.label;nav.append(link);
    }
  }catch{target.textContent="Module inventory unavailable";}
}
load();
