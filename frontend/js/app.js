const $ = id => document.getElementById(id);
const API = "/api/v1";
const historyData = {cpu:[],ram:[]};
let cpuChart, ramChart;

function makeChart(id,label,data){
  return new Chart($(id),{
    type:"line",
    data:{labels:Array(20).fill(""),datasets:[{
      label,data,borderColor:"#aa70ff",backgroundColor:"rgba(153,91,255,.12)",
      borderWidth:2,fill:true,tension:.4,pointRadius:0
    }]},
    options:{
      responsive:true,maintainAspectRatio:false,animation:false,
      plugins:{legend:{display:false}},
      scales:{
        x:{display:false},
        y:{min:0,max:100,grid:{color:"#30273d"},ticks:{color:"#93899f",callback:v=>v+"%"}}
      }
    }
  });
}

function updateChart(chart,value){
  chart.data.datasets[0].data.push(value);
  if(chart.data.datasets[0].data.length>20)chart.data.datasets[0].data.shift();
  chart.update("none");
}

function percent(id,bar,value){
  $(id).textContent=value.toFixed(1)+"%";
  $(bar).style.width=Math.min(100,Math.max(0,value))+"%";
}

function formatUptime(seconds){
  const d=Math.floor(seconds/86400);
  const h=Math.floor(seconds%86400/3600);
  const m=Math.floor(seconds%3600/60);
  return `${d}d ${h}h ${m}m`;
}

async function refresh(){
  try{
    const response=await fetch(API+"/system",{cache:"no-store"});
    if(!response.ok)throw new Error("API HTTP "+response.status);
    const d=await response.json();

    $("hostName").textContent=d.hostname;
    $("infoHost").textContent=d.hostname;
    $("infoSystem").textContent=d.system;
    $("infoPlatform").textContent=d.platform;
    $("infoCores").textContent=d.cpu.cores;
    $("platformInfo").textContent=d.system+" "+d.platform;

    percent("cpuValue","cpuBar",d.cpu.usage_percent);
    percent("ramValue","ramBar",d.memory.usage_percent);
    percent("diskValue","diskBar",d.disk.usage_percent);

    $("cpuInfo").textContent=d.cpu.cores+" processor cores";
    $("ramInfo").textContent=d.memory.used_gb+" / "+d.memory.total_gb+" GB used";
    $("diskInfo").textContent=d.disk.free_gb+" GB available of "+d.disk.total_gb+" GB";
    $("uptimeValue").textContent=formatUptime(d.uptime_seconds);

    $("chartCpu").textContent=d.cpu.usage_percent.toFixed(1)+"%";
    $("chartRam").textContent=d.memory.usage_percent.toFixed(1)+"%";
    $("downloadValue").textContent=d.network.download_mbps+" Mbps";
    $("uploadValue").textContent=d.network.upload_mbps+" Mbps";
    $("receivedValue").textContent=d.network.received_mb+" MB";
    $("sentValue").textContent=d.network.sent_mb+" MB";
    $("lastUpdate").textContent=new Date().toLocaleTimeString();

    if(cpuChart){
      updateChart(cpuChart,d.cpu.usage_percent);
      updateChart(ramChart,d.memory.usage_percent);
    }
  }catch(error){
    $("hostName").textContent="Connection error";
    console.error("LEXSUS API:",error);
  }
}

const modules={
 servers:["Servers","Manage your server infrastructure","Server inventory","Server inventory API is not connected yet."],
 monitoring:["Monitoring","Live hardware and system performance","Monitoring center","Live system metrics are available on the Dashboard."],
 processes:["Processes","Inspect and manage running processes","Process manager","Process listing and safe process controls will be connected in the next module."],
 storage:["Storage","Disk usage and storage management","Storage manager","Disk capacity is available on Dashboard. File management module is next."],
 network:["Network","Network interfaces, traffic and ports","Network manager","Traffic counters are live. Interface and port controls are being prepared."],
 security:["Security","Security events and protection","Security center","Security audit and access-control module is being prepared."],
 users:["Users","User accounts and access permissions","User management","Authentication and role management module is being prepared."],
 terminal:["Terminal","Server command interface","Web terminal","A protected terminal service will be implemented separately."],
 logs:["System Logs","Server events and diagnostic logs","Log viewer","Log streaming and filtering module is being prepared."],
 api:["API","API endpoints and service health","API management","Use the FastAPI documentation at /docs for existing API endpoints."],
 settings:["Settings","Configure your LEXSUS environment","System settings","Configuration management module is being prepared."]
};

function showPage(page){
  const isDashboard=page==="dashboard";
  $("dashboardPage").classList.toggle("hidden",!isDashboard);
  $("otherPage").classList.toggle("hidden",isDashboard);

  document.querySelectorAll(".nav-item").forEach(btn=>{
    btn.classList.toggle("active",btn.dataset.page===page);
  });

  const name=isDashboard?"Dashboard":(modules[page]?.[0]||"Dashboard");
  $("pageTitle").textContent=name;
  $("breadcrumb").textContent=name;

  if(!isDashboard && modules[page]){
    const m=modules[page];
    $("otherTitle").textContent=m[0];
    $("otherDescription").textContent=m[1];
    $("otherHeading").textContent=m[2];
    $("otherText").textContent=m[3];
    $("moduleContent").innerHTML="";
    if(["servers","processes","storage","network","logs","monitoring"].includes(page)){ renderModule(page); }
    if(["security","users","terminal"].includes(page)){ renderAccessModule(page); }
    if(page==="api"){
      const row=document.createElement("div");
      row.className="module-row";
      row.innerHTML="<b>FastAPI Swagger</b><a href='/docs' target='_blank' style='color:#bd91ff'>Open API Docs ↗</a>";
      $("moduleContent").appendChild(row);
    }
    if(page==="monitoring"){
      const row=document.createElement("div");
      row.className="module-row";
      row.innerHTML="<span>System metrics endpoint</span><a href='/api/v1/system' target='_blank' style='color:#bd91ff'>View JSON ↗</a>";
      $("moduleContent").appendChild(row);
    }
  }
  $("sidebar").classList.remove("open");
}

document.querySelectorAll(".nav-item").forEach(btn=>{
  btn.addEventListener("click",()=>showPage(btn.dataset.page));
});
$("menuBtn").addEventListener("click",()=>$("sidebar").classList.toggle("open"));

cpuChart=makeChart("cpuChart","CPU",[]);
ramChart=makeChart("ramChart","RAM",[]);
showPage("dashboard");
refresh();
setInterval(refresh,2000);
