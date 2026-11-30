const ACCESS_API = "/api/v1";

async function accessRequest(path, options = {}) {
  const r = await fetch(ACCESS_API + path, {
    cache: "no-store",
    headers: {"Content-Type": "application/json"},
    ...options
  });
  const d = await r.json();
  if (!r.ok) throw new Error(d.detail || "API error " + r.status);
  return d;
}

async function renderAccessModule(page) {
  const root = document.getElementById("moduleContent");
  root.innerHTML = "<p>Loading...</p>";

  if (page === "terminal") {
    renderWebTerminal(root);
    return;
  }

  try {
    const me = await accessRequest("/auth/me");
    root.innerHTML = `
      <div class="module-toolbar">
        <span>Signed in: <b>${escapeModule(me.username)}</b> (${escapeModule(me.role)})</span>
        <button id="accessLogout">Logout</button>
      </div>`;
    document.getElementById("accessLogout").onclick = async () => {
      await accessRequest("/auth/logout", {method:"POST"});
      renderAccessModule(page);
    };

    if (page === "users") {
      const users = await accessRequest("/users");
      root.insertAdjacentHTML("beforeend", `
        <h3>Create user</h3>
        <form id="accessUserForm" class="module-form">
          <input name="username" placeholder="Username" minlength="3" required>
          <input name="password" type="password" placeholder="Password (12+ characters)" minlength="12" required>
          <select name="role">
            <option value="operator">Operator</option>
            <option value="viewer">Viewer</option>
            <option value="admin">Admin</option>
          </select>
          <button type="submit">Create user</button>
        </form>
        <h3>User accounts</h3>
        ${moduleTable(["ID","Username","Role","Created"], users.map(u =>
          `<tr><td>${u.id}</td><td>${escapeModule(u.username)}</td>
          <td>${escapeModule(u.role)}</td><td>${escapeModule(u.created_at)}</td></tr>`
        ))}`);
      document.getElementById("accessUserForm").onsubmit = async e => {
        e.preventDefault();
        const f = new FormData(e.currentTarget);
        try {
          await accessRequest("/users", {method:"POST", body:JSON.stringify({
            username:f.get("username"), password:f.get("password"), role:f.get("role")
          })});
          renderAccessModule("users");
        } catch(err) {
          root.insertAdjacentHTML("beforeend", moduleMessage(escapeModule(err.message), true));
        }
      };
    }

    if (page === "security") {
      const events = await accessRequest("/security/events");
      root.insertAdjacentHTML("beforeend", `
        <h3>Security audit events</h3>
        <button id="refreshSecurity">Refresh events</button>
        ${moduleTable(["ID","Username","Event","Details","Time"], events.map(e =>
          `<tr><td>${e.id}</td><td>${escapeModule(e.username)}</td>
          <td>${escapeModule(e.event)}</td><td>${escapeModule(e.detail || "")}</td>
          <td>${escapeModule(e.created_at)}</td></tr>`
        ))}`);
      document.getElementById("refreshSecurity").onclick = () => renderAccessModule("security");
    }

    if (page === "terminal") {
      const data = await accessRequest("/terminal/commands");
      root.insertAdjacentHTML("beforeend", `
        <h3>Protected server terminal</h3>
        <p>Only approved read-only commands are available.</p>
        <div class="module-toolbar">
          <select id="terminalCommand">
            ${data.allowed.map(c => `<option value="${escapeModule(c)}">${escapeModule(c)}</option>`).join("")}
          </select>
          <button id="runTerminal">Run command</button>
        </div>
        <pre id="terminalOutput" class="module-log">Select a command.</pre>`);
      document.getElementById("runTerminal").onclick = async () => {
        const command = document.getElementById("terminalCommand").value;
        const output = document.getElementById("terminalOutput");
        output.textContent = "Running...";
        try {
          const result = await accessRequest("/terminal/run", {
            method:"POST", body:JSON.stringify({command})
          });
          output.textContent = "$ " + result.command + "\n" + result.output +
            "\nExit code: " + result.returncode;
        } catch(err) {
          output.textContent = err.message;
        }
      };
    }
  } catch (err) {
    root.innerHTML = `
      <h3>Administrator login</h3>
      <p>${escapeModule(err.message)}</p>
      <form id="accessLoginForm" class="module-form">
        <input name="username" placeholder="Username" required>
        <input name="password" type="password" placeholder="Password" required>
        <button type="submit">Login</button>
      </form>`;
    document.getElementById("accessLoginForm").onsubmit = async e => {
      e.preventDefault();
      const f = new FormData(e.currentTarget);
      try {
        await accessRequest("/auth/login", {method:"POST", body:JSON.stringify({
          username:f.get("username"), password:f.get("password")
        })});
        renderAccessModule(page);
      } catch(error) {
        root.insertAdjacentHTML("beforeend", moduleMessage(escapeModule(error.message), true));
      }
    };
  }
}
