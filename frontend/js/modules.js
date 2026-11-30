const API_MODULES = "/api/v1";

async function moduleRequest(path, options = {}) {
  const response = await fetch(API_MODULES + path, {
    cache: "no-store",
    headers: {"Content-Type": "application/json"},
    ...options
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || "API error " + response.status);
  }
  return data;
}

function moduleTable(headers, rows) {
  return `
    <div class="module-table-wrap">
      <table class="module-table">
        <thead><tr>${headers.map(x => `<th>${x}</th>`).join("")}</tr></thead>
        <tbody>${rows.length ? rows.join("") : `<tr><td colspan="${headers.length}">No data</td></tr>`}</tbody>
      </table>
    </div>`;
}

function moduleMessage(message, error = false) {
  return `<div class="module-message ${error ? "error" : ""}">${message}</div>`;
}

async function renderModule(page) {
  const root = document.getElementById("moduleContent");
  root.innerHTML = moduleMessage("Loading...");

  try {
    if (page === "servers") {
      const servers = await moduleRequest("/servers");
      root.innerHTML = `
        <form id="serverForm" class="module-form">
          <input name="name" placeholder="Server name" required maxlength="80">
          <input name="host" placeholder="IP address or hostname" required maxlength="255">
          <input name="port" type="number" value="22" min="1" max="65535" required>
          <button type="submit">Add server</button>
        </form>
        ${moduleTable(["Name","Host","Port","Action"], servers.map(s => `
          <tr><td>${escapeModule(s.name)}</td><td>${escapeModule(s.host)}</td>
          <td>${s.port}</td><td><button class="module-delete" data-delete-server="${s.id}">Delete</button></td></tr>
        `))}`;
      document.getElementById("serverForm").onsubmit = async event => {
        event.preventDefault();
        const form = new FormData(event.currentTarget);
        try {
          await moduleRequest("/servers", {
            method: "POST",
            body: JSON.stringify({
              name: form.get("name"),
              host: form.get("host"),
              port: Number(form.get("port"))
            })
          });
          renderModule("servers");
        } catch (e) {
          root.insertAdjacentHTML("afterbegin", moduleMessage(e.message, true));
        }
      };
      root.querySelectorAll("[data-delete-server]").forEach(button => {
        button.onclick = async () => {
          if (!confirm("Delete this server?")) return;
          try {
            await moduleRequest("/servers/" + button.dataset.deleteServer, {method:"DELETE"});
            renderModule("servers");
          } catch(e) {
            root.insertAdjacentHTML("afterbegin", moduleMessage(e.message, true));
          }
        };
      });
    }

    if (page === "processes") {
      const data = await moduleRequest("/processes?limit=100");
      root.innerHTML = `<p>Total running processes: <b>${data.total}</b></p>` +
        moduleTable(["PID","Process","User","Status","Memory MB"], data.processes.map(p => `
          <tr><td>${p.pid}</td><td>${escapeModule(p.name)}</td>
          <td>${escapeModule(p.username || "-")}</td><td>${escapeModule(p.status || "-")}</td>
          <td>${p.memory_mb}</td></tr>
        `));
    }

    if (page === "storage") {
      const data = await moduleRequest("/storage");
      root.innerHTML = moduleTable(
        ["Device","Mount","Filesystem","Total GB","Used GB","Free GB","Usage"],
        data.disks.map(d => `<tr><td>${escapeModule(d.device)}</td>
          <td>${escapeModule(d.mountpoint)}</td><td>${escapeModule(d.filesystem)}</td>
          <td>${d.total_gb}</td><td>${d.used_gb}</td><td>${d.free_gb}</td>
          <td>${d.usage_percent}%</td></tr>`)
      );
    }

    if (page === "network") {
      const data = await moduleRequest("/network");
      root.innerHTML = moduleTable(
        ["Interface","IP addresses","State","Speed Mbps","Received MB","Sent MB"],
        data.interfaces.map(n => `<tr><td>${escapeModule(n.name)}</td>
          <td>${n.addresses.map(escapeModule).join("<br>") || "-"}</td>
          <td>${n.is_up ? "UP" : "DOWN"}</td><td>${n.speed_mbps}</td>
          <td>${n.received_mb}</td><td>${n.sent_mb}</td></tr>`)
      );
    }

    if (page === "logs") {
      const data = await moduleRequest("/logs?filename=lexsus-2.log&lines=100");
      root.innerHTML = `
        <div class="module-toolbar">
          <span>${escapeModule(data.filename)} — ${data.lines} lines</span>
          <button id="refreshLogs">Refresh</button>
        </div>
        <pre class="module-log">${escapeModule(data.content)}</pre>`;
      document.getElementById("refreshLogs").onclick = () => renderModule("logs");
    }

    if (page === "monitoring") {
      const d = await moduleRequest("/system");
      root.innerHTML = `
        <div class="module-stats">
          <div class="module-stat"><span>CPU</span><b>${d.cpu.usage_percent}%</b></div>
          <div class="module-stat"><span>RAM</span><b>${d.memory.usage_percent}%</b></div>
          <div class="module-stat"><span>Disk</span><b>${d.disk.usage_percent}%</b></div>
          <div class="module-stat"><span>Uptime</span><b>${Math.floor(d.uptime_seconds/3600)} hours</b></div>
        </div>
        <p>Last updated: ${new Date(d.timestamp).toLocaleString()}</p>
        <button id="refreshMonitoring">Refresh metrics</button>`;
      document.getElementById("refreshMonitoring").onclick = () => renderModule("monitoring");
    }
  } catch (error) {
    root.innerHTML = moduleMessage("Could not load module: " + escapeModule(error.message), true);
  }
}

function escapeModule(value) {
  return String(value ?? "").replace(/[&<>"']/g, c => ({
    "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"
  })[c]);
}
